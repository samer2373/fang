#!/usr/bin/env python3
"""A `mut` place, and next to it something that can write to the same place: every way to hold a reference or a writable slice, with every kind of place.
Nobody may see a `mut` parameter change by itself: the prover removes checks because of that. Such a call must be refused; whether it was missed shows when it runs.
usage: table_reach.py FANG"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); tmp = tempfile.mkdtemp(prefix="fang-reach-")
PRE = '''struct Cell { n: i64, xs: List<i64>, two: [2]i64 }
struct P { n: i64, two: [2]i64, xs: List<i64> }
struct K { c: CAP }
struct Hid { __c: CAP }
struct Deep { k: K, more: List<K> }
enum E { No, Has(c: CAP), Both(n: i64, k: K) }
struct Mine { __all: List<i64> }
fn Mine.window(mut self) -> [mut]i64 { return self.__all.view_mut() }
fn same<T>(x: T) -> T { return x }
'''
# target: how it is made, the place, a view and/or a reference that leads there
TARGETS = [
 ("var base = [1, 1]", "base[0]", "base.view_mut()", ""), ("var base = [1, 1]", "base[0]", "base[0..]", ""), ("var base: List<i64> = []\nbase.push(1)", "base[0]", "base.view_mut()", ""),
 ("var base = [[1, 1], [2, 2]]", "base[0][0]", "base[0].view_mut()", ""),
 ("var p = P{n: 1, two: [1, 1], xs: [1, 1]}", "p.xs[0]", "p.xs.view_mut()", ""), ("var ps = [P{n: 1, two: [1, 1], xs: [1, 1]}]", "ps[0].xs[0]", "ps[0].xs.view_mut()", ""),
 ("let r = new Cell{n: 1, xs: [1, 1], two: [1, 1]}", "r.n", "", "r"), ("let r = new Cell{n: 1, xs: [1, 1], two: [1, 1]}", "r.xs[0]", "r.xs.view_mut()", "r"), ("let r = new Cell{n: 1, xs: [1, 1], two: [1, 1]}", "r.two[0]", "", "r"),
 ("let r = new Cell{n: 1, xs: [1, 1], two: [1, 1]}\nlet q = [r, r]", "q[1].n", "", "q[0]"), ("var base = [1, 1]\nvar vs = [base.view_mut(), base.view_mut()]", "vs[0][0]", "vs[1]", ""), ("var base = [1, 1]\nvar vs = [base.view_mut(), base.view_mut()]", "vs[0][0]", "base.view_mut()", ""),
 ("var m = Mine{__all: [1, 1]}", "m.__all[0]", "m.window()", ""), ("let base: [mut]i64 = [1, 1]", "base[0]", "base", ""), ("var base: [mut]i64 = [1, 1]", "base[0]", "base[0..1]", ""),
 ("let r = new Cell{n: 1, xs: [1, 1], two: [1, 1]}\nlet s = r.xs.view_mut()", "s[0]", "s", "r"), ("var base = [1, 1]\nlet s = base.view_mut()", "base[0]", "s", ""), ("var base = [1, 1]\nlet s = base.view_mut()", "s[0]", "base.view_mut()", ""),
]
# writer: how the variable is made from CAP, the argument, its type, how the function gets at the thing
WRITERS = [
 ("", "SRC", "CAP", "h"), ("let h = SRC", "h", "CAP", "h"), ("var h = SRC", "h", "CAP", "h"), ("", "K{c: SRC}", "K", "h.c"), ("let h = K{c: SRC}", "h", "K", "h.c"), ("var h = K{c: SRC}", "mut h", "mut K", "h.c"),
 ("let h = Hid{__c: SRC}", "h", "Hid", "h.__c"), ("var h = Hid{__c: SRC}", "mut h", "mut Hid", "h.__c"), ("var h = [Hid{__c: SRC}]", "mut h[0]", "mut Hid", "h.__c"),
 ("", "[SRC]", "List<CAP>", "h[0]"), ("let h = [SRC]", "h", "List<CAP>", "h[0]"), ("var h = [SRC]", "mut h", "mut List<CAP>", "h[0]"), ("var h: List<CAP> = []\nh.push(SRC)", "h", "List<CAP>", "h[0]"), ("let h = [SRC]", "h", "[]CAP", "h[0]"),
 ("let h = [SRC]", "h[0]", "CAP", "h"), ("var h = [SRC, SRC]", "mut h[1]", "mut CAP", "h"), ("let h = [K{c: SRC}]", "h", "List<K>", "h[0].c"), ("let h = [K{c: SRC}]", "h[0]", "K", "h.c"), ("var h = [K{c: SRC}]", "mut h[0]", "mut K", "h.c"), ("var h = [K{c: SRC}]", "mut h[0].c", "mut CAP", "h"),
 ("let h = [[SRC]]", "h", "List<List<CAP>>", "h[0][0]"), ("let h = [[SRC]]", "h[0]", "List<CAP>", "h[0]"), ("let h: [1]CAP = [SRC]", "h", "[1]CAP", "h[0]"),
 ("var h = Map<i64, CAP>{}\nh[0] = SRC", "h", "Map<i64, CAP>", "h.get(0)!"), ("var h = Map<i64, K>{}\nh[0] = K{c: SRC}", "mut h", "mut Map<i64, K>", "h.get(0)!.c"),
 ("let h: ?CAP = SRC", "h", "?CAP", "h!"), ("let h: ?K = K{c: SRC}", "h", "?K", "h!.c"), ("let h = E.Has(SRC)", "h", "E", "E"), ("let h = [E.Has(SRC)]", "h", "List<E>", "E[0]"),
 ("let h = Deep{k: K{c: SRC}, more: []}", "h", "Deep", "h.k.c"), ("let h = Deep{k: K{c: SRC}, more: [K{c: SRC}]}", "h", "Deep", "h.more[0].c"), ("let h = Deep{k: K{c: SRC}, more: [K{c: SRC}]}", "h.more", "List<K>", "h[0].c"),
 ("let h = new K{c: SRC}", "h", "&mut K", "h.c"), ("let h = [new K{c: SRC}]", "h", "List<&mut K>", "h[0].c"), ("let h = same(SRC)", "h", "CAP", "h"), ("let h = same([SRC])", "h", "List<CAP>", "h[0]"),
 ("let h0 = [SRC]\nlet h = h0", "h", "List<CAP>", "h[0]"), ("let h0 = [SRC]\nlet h = h0[0]", "h", "CAP", "h"), ("let h0 = K{c: SRC}\nlet h = [h0.c]", "h", "List<CAP>", "h[0]"),
]
def program(t, w, cap, direct, swap):
    make, place, view, ref = t; wmake, warg, wty, at = w
    src = view if cap == "[mut]i64" else ref; inner = "[0]" if cap == "[mut]i64" else {"r.n": ".n", "q[1].n": ".n", "r.xs[0]": ".xs[0]", "s[0]": ".xs[0]", "r.two[0]": ".two[0]"}[place]
    fill = lambda s: s.replace("CAP", cap).replace("SRC", src)
    mut = "mut " if wty.startswith("mut ") else ""; ty = fill(wty.removeprefix("mut "))
    if at.startswith("E"):
        write = f"match h{at[1:]} {{\n        .Has(c) => c{inner} = 100\n        else => {{}}\n    }}"
    elif at.endswith("!") or "!." in at: write = f"let c = {at}\n    c{inner} = 100"
    else: write = f"{at}{inner} = 100"
    params = [f"mut a: i64", f"{mut}h: {ty}"]; args = [f"mut {place}", fill(warg)]
    if swap: params.reverse(); args.reverse()
    out = PRE.replace("CAP", cap) + f'''fn put({", ".join(params)}) {{
    let before = a
    {write}
    print(if a == before {{ "kept" }} else {{ "ALIAS" }})
}}
fn main() {{
    {make.replace(chr(10), chr(10) + "    ")}
    {fill(wmake).replace(chr(10), chr(10) + "    ")}
    put({", ".join(args)})
}}
'''
    return out if direct else out.replace("fn main() {", "fn start() {").replace("\n}\n" * 0 + "$", "") + "fn main() { start() }\n"
jobs = [(t, w, cap, swap) for t in TARGETS for w in WRITERS for cap, src in (("[mut]i64", t[2]), ("&mut Cell", t[3])) if src for swap in (False, True)]
def one(job):
    k, t, w, cap, swap = job; src = program(t, w, cap, True, swap); f = f"{tmp}/{k}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "run", "--dev", "--no-prove", f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    if "ALIAS" in c.stdout: return "WRONG", src
    if "kept" in c.stdout: return "accepted, kept", src
    codes = set(re.findall(r"error\[([a-z-]+)\]", said))
    return ("refused", "") if codes & {"aliased-mut", "stale-view"} else ("broken", src + said)
n = {}; show = int(os.environ.get("SHOW", 2))
with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, [(k, *j) for k, j in enumerate(jobs)]):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= show: print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} programs:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k in n for k in ("WRONG", "broken", "accepted, kept")) else 0)
