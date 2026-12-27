#!/usr/bin/env python3
"""Every way to keep a slice, with every way to let its list grow, to write to it, and every place where the list can be.
What the compiler accepts must not depend on how much room the list has. usage: table_views.py FANG [PART PARTS]"""
import os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
FANG = os.path.abspath(sys.argv[1]); PART, PARTS = (int(x) for x in sys.argv[2:4]) if len(sys.argv) > 3 else (0, 1)
HEAD = """struct P { n: i64, xs: List<i64> }
fn P.touch(mut self) { self.n += 100 }
fn P.more(mut self) { self.xs.push(9) }
struct Bag { ps: List<P>, tag: i64 = 0 }
fn Bag.first(mut self) { self.ps[0].n += 100 }
fn Bag.add(mut self) { self.ps.push(p(7)) }
struct Two { bag: Bag }
struct V { v: []P }
struct Far { v: []P }
enum E { View([]P), No }
fn p(n: i64) -> P { return P{n: n, xs: [n]} }
fn mk(room: i64) -> List<P> {
    var ps = [p(1), p(2)]
    if room > 0 { ps = [] }
    for i in ps.len..2 + room { ps.push(p(i + 1)) }
    ps.truncate(2)
    return ps
}
fn see(v: []P) -> i64 { var t = 0; for x in v { t = t * 7 + x.n + x.xs.len }; return t }
fn bump(mut n: i64) { n += 100 }
fn touch(mut x: P) { x.n += 100 }
fn set<T>(mut xs: List<T>, x: T) { xs[0] = x }
fn set_s(xs: [mut]P) { xs[0].n += 100 }
fn add(mut ps: List<P>) { ps.push(p(7)) }
fn add_t<T>(mut ps: List<T>, x: T) { ps.push(x) }
fn first(ps: List<P>) -> []P { return ps[0..1] }
fn id(v: []P) -> []P { return v }
fn far_first(b: &mut Bag) { b.ps[0].n += 100 }
"""
# L is the list
PLACES = {
    "local": ("var l = mk(room)", "l"), "field": ("var b = Bag{ps: mk(room)}", "b.ps"), "deeper": ("var w2 = Two{bag: Bag{ps: mk(room)}}", "w2.bag.ps"),
    "far": ("let r = new Bag{ps: mk(room)}", "r.ps"), "far deeper": ("let r = new Two{bag: Bag{ps: mk(room)}}", "r.bag.ps"),
    "element": ("var bs = [Bag{ps: mk(room)}, Bag{ps: []}]", "bs[0].ps"), "row": ("var rows = [mk(room), mk(room)]", "rows[1]"), "map": ("var m = Map<i64, List<P>>{}\n    m[3] = mk(room)", "m[3]"),
    # in a function that gets it: what makes it, its name there, the parameter, what is given
    "given": ("var l0 = mk(room)", "l", "mut l: List<P>", "mut l0"), "given field": ("var b0 = Bag{ps: mk(room)}", "b.ps", "mut b: Bag", "mut b0"), "given deeper": ("var w0 = Two{bag: Bag{ps: mk(room)}}", "w2.bag.ps", "mut w2: Two", "mut w0"),
    "given far": ("let r0 = new Bag{ps: mk(room)}", "r.ps", "r: &mut Bag", "r0"), "given element": ("var bs0 = [Bag{ps: mk(room)}, Bag{ps: []}]", "b.ps", "mut b: Bag", "mut bs0[0]"),
}
KEEP = {
    "let": ("let v = L[0..1]", "see(v)"), "view": ("let v = L.view()", "see(v[0..1])"), "struct": ("var h = V{v: L[0..1]}", "see(h.v)"), "put": ("var h = V{v: []}\n    h.v = L[0..1]", "see(h.v)"),
    "far": ("let h = new Far{v: L[0..1]}", "see(h.v)"), "far put": ("let h = new Far{v: []}\n    let h2 = h\n    h.v = L[0..1]", "see(h2.v)"), "optional": ("let o: ?[]P = L[0..1]", "see(o!)"),
    "enum": ("let e = E.View(L[0..1])", "match e { .View(z) => { print(see(z)) } .No => {} }"), "list": ("var vs = [L[0..1]]", "see(vs[0])"), "pushed": ("var vs: List<[]P> = []\n    vs.push(L[0..1])", "see(vs[0])"),
    "map": ("var vm = Map<i64, []P>{}\n    vm[1] = L[0..1]", "see(vm[1])"), "lambda": ("let v = L[0..1]\n    let f: fn() -> i64 = || see(v)", "f()"), "returned": ("let v = first(L)", "see(v)"), "through": ("let v = id(L[0..1])", "see(v)"),
    "again": ("let v0 = L[0..2]\n    let v = v0[0..1]", "see(v)"), "for": ("var v: []P = []\n    for i in 0..2 { v = L[0..1] }", "see(v)"), "if": ("let v = if t { L[0..1] } else { L[1..2] }", "see(v)"),
    "found": ("let vs = [1].map(|x| [p(3)][..])\n    let v = if t { id(L[0..1]) } else { vs[0] }", "see(v)"),
}
GROW = {
    "push": "L.push(p(7))", "add": "add(mut L)", "generic": "add_t(mut L, p(7))", "insert": "L.insert(1, p(7))", "loop": "for i in 0..1 { L.push(p(7)) }", "if": "if t { L.push(p(7)) }", "append": "L.append([p(7)][..])",
}
WRITE = {
    "field": "L[0].n += 100", "whole": "L[0] = p(50)", "method": "L[0].touch()", "inner": "L[0].more()", "inner push": "L[0].xs.push(4)", "inner mut": "add_t(mut L[0].xs, 4)", "mut n": "bump(mut L[0].n)", "mut": "touch(mut L[0])",
    "generic": "set(mut L, p(50))", "slice": "let w = L.view_mut()\n    w[0].n += 100", "slice fn": "set_s(L.view_mut())", "swap": "L.swap(0, 1)", "reverse": "L.reverse()",
    "sort": "L.sort_by(|a, b| a.n > b.n)", "par": "par for i in 0..L.len { L[i].n += 100 }", "par method": "par for i in 0..L.len { L[i].touch() }", "loop": "for i in 0..L.len { L[i].n += 100 }", "deep loop": "var i = 0\n    while i < L.len {\n        if i == 0 { L[i].touch() }\n        i += 1\n    }",
    "remove": "let _ = L.remove(0)", "pop": "L[0] = L.pop()!", "inner index": "L[0].xs[0] = 5\n    L[0].n = 5", "slice inc": "bump(mut L.view_mut()[0].n)", "insert": "L.insert(0, p(70))", "retain": "L = L.filter(|x| x.n > 1)", "nothing": "",
}
# taking the slice again (not in a map or a list: which entry is replaced there is not known, so that is refused)
AGAIN = {"let": None, "struct": "h.v = L[0..1]", "put": "h.v = L[0..1]", "far": "h.v = L[0..1]", "far put": "h.v = L[0..1]", "for": "v = L[0..1]"}
def program(place, keep, grow, write, order="grow first"):
    make, l, *given = PLACES[place]; k, read = KEEP[keep]; f = lambda s: s.replace("L", "\0").replace("\0ist", "List").replace("\0", l)
    show = read if read.startswith("match") else f"print({read})"
    first, then = (GROW[grow], WRITE[write]) if order != "write first" else (WRITE[write], GROW[grow])
    if order == "again": then += "\n    " + AGAIN[keep]
    if given: make = f"{make}\n    inside({given[1]}, t)\n}}\nfn inside({given[0]}, t: bool) {{"
    return HEAD + f"fn go(room: i64, t: bool) {{\n    {make}\n    {f(k)}\n    {f(first)}\n    {f(then)}\n    {show}\n    print(see({l}[..]))\n}}\nfn main() {{\n    for room in [0, 1, 40] {{\n        print(\"room\")\n        go(room, true)\n    }}\n}}\n"
def one(c):
    f = os.path.join(TMP, "-".join(c).replace(" ", "_") + ".fang"); open(f, "w").write(program(*c))
    r = subprocess.run([FANG, "run", "--dev", f], capture_output=True, text=True, timeout=60); os.unlink(f)
    if r.returncode != 0:
        errs = set(re.findall(r"error\[([a-z-]+)\]", re.sub(r"\x1b\[[0-9;]*m", "", r.stderr)))
        return c, "refused" if errs and errs <= {"stale-view", "aliased-mut", "data-race"} else "broken", re.sub(r"\x1b\[[0-9;]*m", "", r.stderr)[:400]
    return c, "fine" if len(set(r.stdout.split("room\n")[1:])) == 1 else "wrong", r.stdout.replace("\n", " ")
with tempfile.TemporaryDirectory() as TMP:
    # a list that grows in one of the many ways is written to in all; the other ways to grow go with a few
    todo = [(p, k, g, w) for p in PLACES for k in KEEP for g in GROW for w in WRITE if g == "push" or w in ("field", "nothing") or w == "method" and k == "let"]
    todo += [(p, k, "push", w, o) for p in PLACES for k in KEEP for w in WRITE for o in ("write first", "again") if (o != "write first" or w != "insert" and (p, w) != ("map", "retain")) and (o != "again" or AGAIN.get(k))]
    todo = todo[PART::PARTS]
    n = {"fine": 0, "refused": 0, "wrong": 0, "broken": 0}; bad = {}
    with ThreadPoolExecutor(8) as ex:
        for c, what, msg in ex.map(one, todo):
            n[what] += 1
            if what in ("wrong", "broken"): bad.setdefault((what, msg.split("\n")[0][:90] if what == "broken" else ""), []).append((c, msg))
            # without a write there is nothing to refuse
            if what == "refused" and (c[3] == "nothing" and c[2] != "insert" or len(c) > 4 and "data-race" not in msg): bad.setdefault(("needless", ""), []).append((c, msg))
    for (what, first), cs in bad.items(): print(f"{what} {len(cs)}: {first}\n   " + "\n   ".join(" / ".join(c) for c, _ in cs[:int(os.environ.get('SHOW', '6'))]) + f"\n{cs[0][1]}")
    print(f"table: {n['fine']} of {len(todo)} programs do the same whatever room the list has, {n['refused']} refused, {n['wrong']} depend on it, {n['broken']} broken")
    sys.exit(1 if bad else 0)
