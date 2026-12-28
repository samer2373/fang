#!/usr/bin/env python3
"""Every way to get a list out of something, with every place to put it, and then either side changes. The other one must stay as it was.
No second compiler and no model is needed: the right answer is always the same.
usage: pairs.py FANG [--release]"""
import subprocess, sys, os, re, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2:] or ["--dev"]; tmp = tempfile.mkdtemp(prefix="fang-pairs-")
PRE = """use "std/collections"
struct S { l: List<i64>, n: i64 }
struct T { s: S, o: ?List<i64>, f: [2]List<i64> }
struct G<A> { a: A }
enum E { Off, On(xs: List<i64>), Two(n: i64, xs: List<i64>) }
fn id(x: List<i64>) -> List<i64> { return x }
fn gen<A>(x: A) -> A { return x }
fn pick(a: List<i64>, b: List<i64>, c: bool) -> List<i64> { return if c { a } else { b } }
fn in_s(s: S) -> List<i64> { return s.l }
fn S.get_l(self) -> List<i64> { return self.l }
fn G<A>.out(self) -> A { return self.a }
fn opt(x: List<i64>) -> ?List<i64> { return x }
fn res(x: List<i64>) -> Result<List<i64>, str> { return .Ok(x) }
fn early(x: List<i64>, n: i64) -> List<i64> {
    if n > 0 { return x }
    return ZERO
}
fn of(xs: []List<i64>) -> List<i64> { return xs[0] }
fn behind(r: &mut S) -> List<i64> { return r.l }
fn put(mut to: List<i64>, x: List<i64>) { to = x }
fn put_s(mut to: S, x: List<i64>) { to.l = x }
fn put_r(r: &mut S, x: List<i64>) { r.l = x }
fn put_all(mut to: List<List<i64>>, x: List<i64>) { to.push(x) }
fn hold(x: List<i64>) -> S { return S{l: x, n: 0} }
"""
# name: (what stands before, the expression, the place that holds the original)
L = "[1, 2]"; ZERO = "[]"
FROM = {
 "variable": (f"var v: List<i64> = {L}", "v", "v"),
 "field": (f"var v = S{{l: {L}, n: 0}}", "v.l", "v.l"),
 "deep field": (f"var v = T{{s: S{{l: {L}, n: 0}}, o: none, f: [ZERO, ZERO]}}", "v.s.l", "v.s.l"),
 "field of array": (f"var v = T{{s: S{{l: ZERO, n: 0}}, o: none, f: [{L}, ZERO]}}", "v.f[0]", "v.f[0]"),
 "element": (f"var v: List<List<i64>> = [{L}, ONLY3]", "v[0]", "v[0]"),
 "element at i": (f"var v: List<List<i64>> = [ONLY3, {L}]\n    var i = 1", "v[i]", "v[1]"),
 "field of element": (f"var v: List<S> = [S{{l: {L}, n: 0}}]", "v[0].l", "v[0].l"),
 "first": (f"var v: List<List<i64>> = [{L}, ONLY3]", "v.first()!", "v[0]"),
 "last": (f"var v: List<List<i64>> = [ONLY3, {L}]", "v.last()!", "v[1]"),
 "last or": (f"var v: List<List<i64>> = [ONLY3, {L}]", "(v.last() ?? ZERO)", "v[1]"),
 "first of struct": (f"var v: List<S> = [S{{l: {L}, n: 0}}]", "v.first()!.l", "v[0].l"),
 "slice element": (f"var v: List<List<i64>> = [{L}, ONLY3]\n    let w = v[..]", "w[0]", "v[0]"),
 "slice first": (f"var v: List<List<i64>> = [{L}, ONLY3]", "v[0..1][0]", "v[0]"),
 "view": (f"var v: List<List<i64>> = [{L}, ONLY3]", "v.view()[0]", "v[0]"),
 "map get": (f"var v = Map<str, List<i64>>{{}}\n    v.set(\"k\", {L})", 'v.get("k")!', 'v["k"]'),
 "map get or": (f"var v = Map<str, List<i64>>{{}}\n    v.set(\"k\", {L})", '(v.get("k") ?? ZERO)', 'v["k"]'),
 "map index": (f"var v = Map<str, List<i64>>{{}}\n    v.set(\"k\", {L})", 'v["k"]', 'v["k"]'),
 "map vals": (f"var v = Map<str, List<i64>>{{}}\n    v.set(\"k\", {L})", "v.vals[0]", 'v["k"]'),
 "queue first": (f"var v = Deque<List<i64>>{{}}\n    v.push({L})", "v.first()!", "v.first()!"),
 "queue get": (f"var v = Deque<List<i64>>{{}}\n    v.push(ZERO)\n    v.push_front({L})", "(v.get(0) ?? ZERO)", "v.first()!"),
 "queue items": (f"var v = Deque<List<i64>>{{}}\n    v.push({L})", "v.items()[0]", "v.first()!"),
 "heap first": (f"var v = heap<List<i64>>(|a, b| false)\n    v.push({L})", "v.first()!", "v.first()!"),
 "heap items": (f"var v = heap<List<i64>>(|a, b| false)\n    v.push({L})", "v.items()[0]", "v.first()!"),
 "sorted get": (f"var v = Sorted<i64, List<i64>>{{}}\n    v.set(1, {L})", "v.get(1)!", "v.get(1)!"),
 "sorted first": (f"var v = Sorted<i64, List<i64>>{{}}\n    v.set(1, {L})", "v.first()!.val", "v.get(1)!"),
 "sorted at least": (f"var v = Sorted<i64, List<i64>>{{}}\n    v.set(1, {L})", "v.at_least(0)!.val", "v.get(1)!"),
 "sorted items": (f"var v = Sorted<i64, List<i64>>{{}}\n    v.set(1, {L})", "v.items()[0].val", "v.get(1)!"),
 "sorted range": (f"var v = Sorted<i64, List<i64>>{{}}\n    v.set(1, {L})", "v.range(0, 5)[0].val", "v.get(1)!"),
 "optional": (f"var v: ?List<i64> = {L}", "v!", "v!"),
 "optional or": (f"var v: ?List<i64> = {L}", "(v ?? ZERO)", "v!"),
 "fallback": (f"var v: List<i64> = {L}\n    let none_: ?List<i64> = none", "(none_ ?? v)", "v"),
 "optional field": (f"var v = T{{s: S{{l: ZERO, n: 0}}, o: {L}, f: [ZERO, ZERO]}}", "v.o!", "v.o!"),
 "if": (f"var v: List<i64> = {L}\n    let w: List<i64> = ONLY3", "(if n == 1 { v } else { w })", "v"),
 "if let value": (f"var v: ?List<i64> = {L}", "(if let q = v { q } else { ZERO })", "v!"),
 "match value": (f"var v: E = .On({L})", "(match v { .On(q) => q, else => ZERO })", "xs_of(v)"),
 "match braces": (f"var v: E = .Two(1, {L})", "(match v {\n        .Two(_, q) => { q }\n        else => ZERO\n    })", "xs_of(v)"),
 "function": (f"var v: List<i64> = {L}", "id(v)", "v"),
 "generic function": (f"var v: List<i64> = {L}", "gen(v)", "v"),
 "choosing function": (f"var v: List<i64> = {L}", "pick(ZERO, v, false)", "v"),
 "early return": (f"var v: List<i64> = {L}", "early(v, 1)", "v"),
 "out of struct": (f"var v = S{{l: {L}, n: 0}}", "in_s(v)", "v.l"),
 "method": (f"var v = S{{l: {L}, n: 0}}", "v.get_l()", "v.l"),
 "generic method": (f"var v = G<List<i64>>{{a: {L}}}", "v.out()", "v.a"),
 "out of slice": (f"var v: List<List<i64>> = [{L}]", "of(v.view())", "v[0]"),
 "optional result": (f"var v: List<i64> = {L}", "opt(v)!", "v"),
 "must": (f"var v: Result<List<i64>, str> = .Ok({L})", "must(v)", "must(v)"),
 "must of call": (f"var v: List<i64> = {L}", "must(res(v))", "v"),
 "reference": (f"var v = new S{{l: {L}, n: 0}}", "v.l", "v.l"),
 "through reference": (f"var v = new S{{l: {L}, n: 0}}", "behind(v)", "v.l"),
 "map function": (f"var v: List<List<i64>> = [{L}]", "v.view().map(|x| x)[0]", "v[0]"),
 "filter": (f"var v: List<List<i64>> = [{L}]", "v.view().filter(|x| 1 > 0)[0]", "v[0]"),
 "copy": (f"var v: List<List<i64>> = [{L}]", "copy(v.view())[0]", "v[0]"),
 "find": (f"var v: List<List<i64>> = [{L}]", "v.find(|x| 1 > 0)!", "v[0]"),
 "fold": (f"var v: List<List<i64>> = [{L}]\n    let empty_: List<i64> = ZERO", "v.fold(empty_, |a, x| x)", "v[0]"),
 "fold start": (f"var v: List<i64> = {L}", "[1].fold(v, |a, x| a)", "v"),
 "map of": (f"var v: List<List<i64>> = [{L}]", "map_of([1], v.view()).get(1)!", "v[0]"),
 "optional pop": (f"var v: List<?List<i64>> = [{L}, {L}, {L}]\n    var kept = v", "(v.pop()!)!", "kept[0]!"),
 "const array": (f"var v: [2]List<i64> = [{L}, ZERO]", "v[0]", "v[0]"),
 "struct made": (f"var v: List<i64> = {L}", "S{l: v, n: 0}.l", "v"),
 "list made": (f"var v: List<i64> = {L}", "[v, v][0]", "v"),
 "tuple part": (f"var v = ({L}, 1)", "v.0", "v.0"),
 "tuple made": (f"var v: List<i64> = {L}", "(v, 1).0", "v"),
 "tuple apart": (f"var v = (1, {L})\n    let (_, part) = v", "part", "v.1"),
 "deep tuple apart": (f"var v = (({L}, 1), 2)\n    let ((part, _), _) = v", "part", "v.0.0"),
 "tuple of two": (f"var v: List<i64> = {L}\n    let (part, other) = (v, v)", "part", "v"),
 "tuple in a list": (f"var v: List<(i64, List<i64>)> = [(1, {L})]", "v[0].1", "v[0].1"),
 "tuple in a pattern": (f"var w0: (List<i64>, i64) = ({L}, 1)\n    let v: ?(List<i64>, i64) = w0", "(if let q = v { q.0 } else { ZERO })", "w0.0"),
}
# name: (before, statement with X for the list, the place where it is now)
TO = {
 "var": ("", "var t: List<i64> = X", "t"),
 "var inferred": ("", "var t = X", "t"),
 "assign": ("var t: List<i64> = ONLY7", "t = X", "t"),
 "struct": ("", "var t = S{l: X, n: 1}", "t.l"),
 "nested struct": ("", "var t = T{s: S{l: X, n: 1}, o: none, f: [ZERO, ZERO]}", "t.s.l"),
 "field": ("var t = S{l: ZERO, n: 0}", "t.l = X", "t.l"),
 "array field": ("var t = T{s: S{l: ZERO, n: 0}, o: none, f: [ZERO, ZERO]}", "t.f[1] = X", "t.f[1]"),
 "optional field": ("var t = T{s: S{l: ZERO, n: 0}, o: none, f: [ZERO, ZERO]}", "t.o = X", "t.o!"),
 "push": ("var t: List<List<i64>> = [ONLY7]", "t.push(X)", "t[1]"),
 "insert": ("var t: List<List<i64>> = [ONLY7]", "t.insert(0, X)", "t[0]"),
 "element": ("var t: List<List<i64>> = [ONLY7]", "t[0] = X", "t[0]"),
 "append": ("var t: List<List<i64>> = []", "t.append([X])", "t[0]"),
 "list literal": ("", "var t: List<List<i64>> = [ONLY7, X]", "t[1]"),
 "map set": ("var t = Map<i64, List<i64>>{}", "t.set(1, X)", "t[1]"),
 "map index": ("var t = Map<i64, List<i64>>{}", "t[1] = X", "t[1]"),
 "map entry": ("var t = Map<i64, List<i64>>{}", "t.entry(1, X)", "t[1]"),
 "queue push": ("var t = Deque<List<i64>>{}", "t.push(X)", "t.first()!"),
 "queue push front": ("var t = Deque<List<i64>>{}", "t.push_front(X)", "t.first()!"),
 "queue set": ("var t = Deque<List<i64>>{}\n    t.push(ZERO)", "t.set(0, X)", "t.first()!"),
 "heap push": ("var t = heap<List<i64>>(|a, b| false)", "t.push(X)", "t.first()!"),
 "sorted set": ("var t = Sorted<i64, List<i64>>{}", "t.set(1, X)", "t.get(1)!"),
 "sorted set again": ("var t = Sorted<i64, List<i64>>{}\n    t.set(1, ZERO)", "t.set(1, X)", "t.get(1)!"),
 "enum": ("", "var t: E = .On(X)", "xs_of(t)"),
 "optional": ("", "var t: ?List<i64> = X", "t!"),
 "result": ("", "var t: Result<List<i64>, str> = .Ok(X)", "must(t)"),
 "generic struct": ("", "var t = G<List<i64>>{a: X}", "t.a"),
 "new": ("", "var t = new S{l: X, n: 0}", "t.l"),
 "reference field": ("var t = new S{l: ZERO, n: 0}", "t.l = X", "t.l"),
 "mut parameter": ("var t: List<i64> = ZERO", "put(mut t, X)", "t"),
 "field of mut parameter": ("var t = S{l: ZERO, n: 0}", "put_s(mut t, X)", "t.l"),
 "by reference": ("var t = new S{l: ZERO, n: 0}", "put_r(t, X)", "t.l"),
 "pushed by function": ("var t: List<List<i64>> = []", "put_all(mut t, X)", "t[0]"),
 "made by function": ("", "var t = hold(X)", "t.l"),
 "through function": ("", "var t = id(X)", "t"),
 "in a loop": ("var t: List<List<i64>> = []", "for j in 0..2 { t.push(X) }", "t[1]"),
 "in a branch": ("var t: List<i64> = ZERO", "if n > 0 { t = X }", "t"),
 "tuple": ("", "var t = (X, 1)", "t.0"),
 "tuple field": ("var t: (i64, List<i64>) = (1, ZERO)", "t.1 = X", "t.1"),
 "taken apart": ("", "var (t, _) = (X, 1)", "t"),
 "assigned together": ("var t: List<i64> = ZERO\n    var u = 0", "(u, t) = (1, X)", "t"),
 "let first": ("var t: List<i64> = ZERO", "let q = X\n    t = q", "t"),
}
# how the list inside of a place is changed without getting new memory
def change(place, how, inner):
    if place == "xs_of(v)": return "v = changed(v)"
    if place == "xs_of(t)": return "t = changed(t)"
    if place.startswith("must("): x = place[5:-1]; return f"if let .Ok(q) = {x} {{\n        var w = q\n        {change("w", 0, inner)}\n        {x} = .Ok(w)\n    }}"
    x = place[:-1]
    if place.endswith((".get(1)!", ".first()!")): # what a container hands out, changed and put back
        c = place[:place.index(".")]; back = f"{c}.set({'1' if 'get' in place else '0'}, w)"
        return f"if let q = {x} {{\n        var w = q\n        {change('w', 0, inner)}\n        put_back(mut {c}, w)\n    }}"
    if place.endswith("!"): return f"if let q = {x} {{\n        var w = q\n        {change("w", 0, inner)}\n        {x} = w\n    }}"
    if inner[:2] == ".o": return f"dig(mut {place})" if how == 0 else None
    l = place + inner
    return [f"{l}[0] = 9", f"set(mut {l}, 9)", f"for i in 0..1 {{ {l}[i] += 8 }}", f"{l}.view_mut()[0] = 9", f"swap(mut {l}, 0, 1)\n    {l}[1] = {l}[0]\n    {l}[0] = 9", f"let had = {l}.pop()!\n    {l}[0] = 9\n    {l}.push(had)"][how]
PRE += """fn xs_of(e: E) -> List<i64> { return match e { .On(q) => q, .Two(_, q) => q, .Off => ZERO } }
fn changed(e: E) -> E {
    match e {
        .On(q) => {
            var w = q
            CHANGE
            return .On(w)
        }
        .Two(n, q) => {
            var w = q
            CHANGE
            return .Two(n, w)
        }
        .Off => { return e }
    }
}
"""
SAY = 'fn put_back<C>(mut c: C, w: List<i64>) {\n    when C is Deque<List<i64>> { c.set(0, w) }\n    when C is Sorted<i64, List<i64>> { c.set(1, w) }\n    when C is Heap<List<i64>> {\n        c.clear()\n        c.push(w)\n    }\n}\nfn set(mut x: List<i64>, v: i64) { x[0] = v }\nfn key() -> str { return "k" }\nfn say(what: str, got: str) { if got != "[9, 2] [1, 2]" { print("{what}: {got}") } }\n'
# what holds the list: nothing, a struct, a list of lists, a map, something optional in a struct
P = "struct P { a: List<i64>, k: i64 }\n"
KINDS = {"list": ("List<i64>", "[1, 2]", "[]", "", ""), "struct": ("P", "P{a: [1, 2], k: 5}", "P{a: [], k: 0}", ".a", P),
         "lists": ("List<List<i64>>", "[[1, 2]]", "[]", "[0]", ""), "map": ("Map<i64, List<i64>>", "one_map()", "Map<i64, List<i64>>{}", "[7]", "fn one_map() -> Map<i64, List<i64>> {\n    var m = Map<i64, List<i64>>{}\n    m.set(7, [1, 2])\n    return m\n}\n"),
         "optional": ("Q", "Q{o: P{a: [1, 2], k: 5}}", "Q{o: none}", ".o!.a", P + "struct Q { o: ?P }\nfn dig(mut x: Q) {\n    if let q = x.o {\n        var w = q\n        w.a[0] = 9\n        x.o = w\n    }\n}\n")}
def as_kind(text, kind):
    ty, one, zero, inner, _ = KINDS[kind]
    text = re.sub("ONLY.", "@0", text.replace("List<i64>", "@@").replace("[1, 2]", "@1").replace("ZERO", "@0").replace("CHANGE", change("w", 0, inner)))
    return text.replace("@@", ty).replace("@1", one).replace("@0", zero)
cases = []
for kind, (_, _, _, inner, _) in KINDS.items():
    for a, (b1, x, orig) in FROM.items():
        for c, (b2, st, now) in TO.items():
            for way in range(12):
                how = way // 2; side = way % 2; here, there = (orig, now) if side == 0 else (now, orig)
                if how and here[-1] in "!)" or change(here, how, inner) is None: continue
                k = len(cases)
                one, two = (f"{{{y}{inner}}}".replace('v["k"]', "v.get(key())!").replace("[7]}", ".get(7)!}") for y in (here, there))
                body = "\n    ".join(as_kind(y, kind) for y in (b1, b2, st.replace("X", x)) if y) + "\n    " + change(here, how, inner) + f'\n    say("{kind}: {a} -> {c}, {["original", "new one"][side]} changed, way {how}", "{one} {two}")'
                cases.append((kind, f"{kind}: {a} -> {c} / {way}", f"fn c{k}(n: i64) {{\n    {body}\n}}\n"))
def run(part):
    i, cs = part; p = f"{tmp}/{i}.fang"; kind = cs[0][0]
    open(p, "w").write(as_kind(PRE, kind) + as_kind(SAY.split("fn set(")[0], kind) + "fn set(" + SAY.split("fn set(")[1] + KINDS[kind][4] + "".join(s for _, _, s in cs) + "fn main() {\n" + "".join(f"    {s.split('(')[0][3:]}(1)\n" for _, _, s in cs) + '    print("done")\n}\n')
    r = subprocess.run([fang, "run", *mode, "--quiet", p], capture_output=True, text=True, timeout=300)
    if r.stdout.endswith("done\n"): return r.stdout[:-5]
    if len(cs) > 1: return "".join(run((f"{i}_{j}", [c])) for j, c in enumerate(cs))
    return f"{cs[0][1]}: {(r.stdout + r.stderr)[:500]}\n--- {p}\n"
parts = [cs[i:i + 100] for kind in KINDS for cs in [[c for c in cases if c[0] == kind]] for i in range(0, len(cs), 100)]
with cf.ThreadPoolExecutor(os.cpu_count()) as ex: out = "".join(ex.map(run, enumerate(parts)))
print(out, end=""); print(f"{len(cases)} cases, {'all right' if not out else 'some wrong'}"); out or __import__("shutil").rmtree(tmp, ignore_errors=True); sys.exit(bool(out))
