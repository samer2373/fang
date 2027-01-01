#!/usr/bin/env python3
"""Random structs, enums, tuples, arrays and optionals in one another, with random values: printed, compared, hashed, copied, changed in one place, put in lists and maps,
handed through functions, results and `try`, written as JSON and read back. Python says what must come out; both backends have to agree with it.
What it is for: where values lie in memory (the order of fields, the width of an enum's number, optionals without a flag) must never show.
usage: fuzz_layout.py FANG [PROGRAMS [SEED]] [dev]      `dev` leaves out the release backend, which takes most of the time"""
import concurrent.futures as cf, os, random, shutil, subprocess, sys, tempfile
modes = ("--dev",) if "dev" in sys.argv else ("--dev", "--release"); sys.argv = [x for x in sys.argv if x != "dev"]
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 40; seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-layout-")
HEAD = '''use "std/json"
struct W<T> { a: bool, o: ?T, b: u8, v: T }
fn at<T>(k: i64, x: T) -> T { print("@{k}"); return x }
fn same<T>(x: T) -> T { return x }
fn maybe<T>(yes: bool, x: T) -> ?T { if yes { return x }; return none }
fn on<T>(x: ?T) -> ?W<T> { let y = try x; return W<T>{a: true, o: x, b: 7, v: y} }
fn off<T>(x: ?T, other: T) -> T { let y = x else { return other }; return y }
fn res<T>(ok: bool, x: T) -> Result<T, T> { if ok { return .Ok(x) }; return .Err(x) }
fn far<T>(r: Result<T, T>) -> Result<(bool, T), T> { let x = try r; return .Ok((true, x)) }
fn nine<T>(a: u8, x: T, b: i64, y: T, c: bool, z: ?T, d: f32, e: u16, f: T, g: i8) -> T { if c { return f }; if a as i64 + b + e as i64 + g as i64 == 10 and d == 0.5 { return y }; return x }
fn swap<T>(mut x: T, mut y: T) { let z = x; x = y; y = z }
fn go<T>(a: T, b: T, c: T) {
    print("{a} {same(b)}")
    var xs: List<T> = []
    for i in 0..9 { xs.push(if i % 3 == 0 { a } else if i % 3 == 1 { b } else { c }) }
    xs[4] = c
    print("{xs[1..6]}")
    var m: Map<str, T> = {}
    m["x"] = a
    m["y"] = b
    m["x"] = c
    print("{m}")
    let o = maybe(true, b)
    let n = maybe(false, b)
    print("{o} {n} {o == none} {n == none} {o!}")
    print("{o ?? a} {n ?? a} {off(o, c)} {off(n, c)}")
    if let x = o { print("{x}") } else { print("no") }
    if let x = n { print("{x}") } else { print("no") }
    print("{on(o)} {on(n)}")
    var os: List<?T> = [none; 3]
    os[1] = c
    for i in 0..6 { os.push(if i % 2 == 0 { none } else { a }) }
    print("{os} {os.count(|x| x == none)}")
    print("{far(res(true, a))} {far(res(false, b))}")
    print("{nine(1, a, 2, b, false, o, 0.5, 3, c, 4)} {nine(1, a, 2, b, true, n, 0.5, 3, c, 4)} {nine(2, a, 2, b, false, o, 0.5, 3, c, 4)}")
    var x = a
    var y = b
    swap(mut x, mut y)
    print("{x} {y}")
    let arr = [a, b, c]
    print("{arr[2]} {(a, 1 as u8, b)} {[c; 2]}")
    let r = new W<T>{a: false, o: n, b: 9, v: a}
    r.o = c
    print("{r.v} {r.o} {r.b} {r.a}")
    r.o = none
    print("{r}")
}
fn go_eq<T>(a: T, b: T, c: T) {
    print("{a == b} {b == c} {a == c} {same(a) == a} {[a, b] == [a, c]}")
    print("{maybe(true, a) == maybe(true, b)} {maybe(true, a) == maybe(false, a)} {maybe(false, a) == maybe(false, b)} {maybe(true, a) == maybe(true, a)}")
}
fn go_hash<T>(a: T, b: T, c: T) {
    var m: Map<T, i64> = {}
    m[a] = 1
    m[b] = 2
    m[c] = 3
    print("{m.len} {m[a]} {m[b]} {m[c]} {hash(a) == hash(same(a))}")
}
'''
JSON = '''fn go_json_%d(a: %s) { let t = to_json(a); let b = from_json<%s>(t)!; print("{b} {to_json(b) == t}") }
'''
INTS = {"i8": (-128, 127), "i16": (-2**15, 2**15 - 1), "i32": (-2**31, 2**31 - 1), "i64": (-2**63 + 1, 2**63 - 1), "u8": (0, 255), "u16": (0, 2**16 - 1), "u32": (0, 2**32 - 1), "u64": (0, 2**64 - 1)}
PRIM = list(INTS) + ["bool", "bool", "str", "str", "f32", "f64"]
class G:
    def __init__(g, seed): g.r = random.Random(seed); g.S = []; g.E = []
    def typ(g, d=0, field=False):
        r = g.r; x = r.random()
        if d > 2 or x < .4: return r.choice(PRIM)
        if x < .56:
            t = g.typ(d + 1)
            return ("opt", t) if t[0] != "opt" else t
        if x < .62: return ("list", g.typ(d + 1))
        if x < .65: return ("map", g.typ(d + 1))
        if x < .69: return ("arr", r.choice([1, 2, 3, 5]), g.typ(d + 1))
        if x < .76: return ("tup",) + tuple(g.typ(d + 1) for _ in range(r.choice([2, 2, 3, 4])))
        if x < .79: return ("W", g.typ(d + 1))
        if x < .82 and field and g.S: return r.choice([("ref", ("S", r.randrange(len(g.S)))), ("opt", ("ref", ("S", r.randrange(len(g.S)))))])
        if x < .91 and g.S: return ("S", r.randrange(len(g.S)))
        if g.E: return ("E", r.randrange(len(g.E)))
        return r.choice(PRIM)
    def decls(g):
        r = g.r; out = []
        for i in range(5):
            if r.random() < .5:
                big = r.random()
                if r.random() < .35: v = [[] for _ in range(r.choice([1, 2, 3, 9, 254, 255, 256, 257, 300]))]
                else: v = [[g.typ(1, True) for _ in range(r.choice([0, 1, 1, 2, 3, 5]))] for _ in range(r.choice([1, 2, 3, 4, 6] if big < .95 else [255, 256, 257]))]
                out.append(f"enum E{len(g.E)} {{ " + ", ".join(f"V{j}" + ("(" + ", ".join(map(g.name, p)) + ")" if p else "") for j, p in enumerate(v)) + " }"); g.E.append(v)
            else:
                f = [g.typ(1, True) for _ in range(r.choice([1, 2, 3, 4, 6, 9]))]
                out.append(f"struct S{len(g.S)} {{ " + ", ".join(f"f{j}: {g.name(t)}" for j, t in enumerate(f)) + " }"); g.S.append(f)
        return "\n".join(out) + "\n"
    def name(g, t):
        if isinstance(t, str): return t
        k = t[0]
        if k == "opt": return "?" + g.name(t[1])
        if k == "list": return f"List<{g.name(t[1])}>"
        if k == "map": return f"Map<str, {g.name(t[1])}>"
        if k == "arr": return f"[{t[1]}]{g.name(t[2])}"
        if k == "tup": return "(" + ", ".join(map(g.name, t[1:])) + ")"
        if k == "W": return f"W<{g.name(t[1])}>"
        if k == "ref": return "&" + g.name(t[1])
        return f"{k}{t[1]}"
    # the parts that a type is made of
    def under(g, t):
        if isinstance(t, str): return []
        if t[0] == "tup": return t[1:]
        if t[0] == "S": return g.S[t[1]]
        if t[0] == "E": return [x for v in g.E[t[1]] for x in v]
        if t[0] == "W": return [("opt", t[1]), t[1]]
        return [t[-1]]
    def has(g, t, want): return want(t) or any(g.has(x, want) for x in g.under(t))
    # a missing value is None, one that is there ("some", v)
    def val(g, t, d=0):
        r = g.r
        if isinstance(t, str):
            if t == "bool": return r.random() < .5
            if t == "str": return r.choice(["", "", "a", "bc", "some longer text", "é"])
            if t[0] == "f": return r.choice([0.0, 0.5, -1.25, 1024.75, 3.0])
            lo, hi = INTS[t]; return r.choice([0, 1, lo, hi, r.randint(lo, hi), r.randint(max(lo, -3), 3)])
        k = t[0]
        if k == "opt": return None if r.random() < .4 else ("some", g.val(t[1], d + 1))
        if k == "list": return [g.val(t[1], d + 1) for _ in range(r.choice([0, 0, 1, 2]))]
        if k == "map": return {x: g.val(t[1], d + 1) for x in r.choice([[], ["k"], ["k", "j"]])}
        if k == "arr": return [g.val(t[2], d + 1) for _ in range(t[1])]
        if k == "tup": return tuple(g.val(x, d + 1) for x in t[1:])
        if k == "W": return [r.random() < .5, g.val(("opt", t[1]), d + 1), r.randrange(256), g.val(t[1], d + 1)]
        if k == "ref": return g.val(t[1], d + 1)
        if k == "S": return [g.val(x, d + 1) for x in g.S[t[1]]]
        v = g.E[t[1]]; j = r.choice([0, len(v) - 1, r.randrange(len(v))]); return (j, [g.val(x, d + 1) for x in v[j]])
    def show(g, t, v):
        if isinstance(t, str): return ("true" if v else "false") if t == "bool" else str(v)
        k = t[0]
        if k == "opt": return "none" if v is None else g.show(t[1], v[1])
        if k in ("list", "arr"): return "[" + ", ".join(g.show(t[-1], x) for x in v) + "]"
        if k == "map": return "{" + ", ".join(f"{a}: {g.show(t[1], b)}" for a, b in v.items()) + "}"
        if k == "tup": return "(" + ", ".join(g.show(a, b) for a, b in zip(t[1:], v)) + ")"
        if k == "W": return f"W{{a: {g.show('bool', v[0])}, o: {g.show(('opt', t[1]), v[1])}, b: {v[2]}, v: {g.show(t[1], v[3])}}}"
        if k == "ref": return g.show(t[1], v)
        if k == "S": return f"S{t[1]}{{" + ", ".join(f"f{j}: {g.show(a, b)}" for j, (a, b) in enumerate(zip(g.S[t[1]], v))) + "}"
        p = g.E[t[1]][v[0]]; return f"V{v[0]}" + ("(" + ", ".join(g.show(a, b) for a, b in zip(p, v[1])) + ")" if p else "")
    # the value as a program writes it; `said` gets the order in which the fields of structs are worked out
    def code(g, t, v, said=None):
        if isinstance(t, str): return ("true" if v else "false") if t == "bool" else f'"{v}"' if t == "str" else f"({v} as {t})" if t not in ("i64", "f64") else str(v)
        k = t[0]; c = lambda a, b: g.code(a, b, said)
        if k == "opt": return f"maybe(false, {g.code(t[1], g.val(t[1], 9))})" if v is None else f"maybe(true, {c(t[1], v[1])})"
        if k == "arr": return f"arr_{g.lists(t)}({', '.join(c(t[2], x) for x in v)})"
        if k == "list": return f"list_of_{g.lists(t)}([{', '.join(c(t[1], x) for x in v)}])" if v else f"{g.name(t)}{{}}"
        if k == "map": return f"map_of([{', '.join(chr(34) + x + chr(34) for x in v)}], [{', '.join(c(t[1], x) for x in v.values())}])" if v else f"{g.name(t)}{{}}"
        if k == "tup": return "(" + ", ".join(c(a, b) for a, b in zip(t[1:], v)) + ")"
        if k == "W": return f"{g.name(t)}{{a: {c('bool', v[0])}, o: {c(('opt', t[1]), v[1])}, b: {v[2]}, v: {c(t[1], v[3])}}}"
        if k == "ref": return "new " + c(t[1], v)
        if k == "S":
            f = list(enumerate(zip(g.S[t[1]], v))); g.r.shuffle(f); parts = []
            for j, (a, b) in f:
                e = c(a, b)
                if said is not None and g.r.random() < .3: said.append(g.r.randrange(1000)); e = f"at({said[-1]}, {e})"
                parts.append(f"f{j}: {e}")
            return f"S{t[1]}{{{', '.join(parts)}}}"
        p = g.E[t[1]][v[0]]; return f"E{t[1]}.V{v[0]}" + ("(" + ", ".join(c(a, b) for a, b in zip(p, v[1])) + ")" if p else "")
    def lists(g, t):
        if t not in g.made: g.made.append(t)
        return g.made.index(t)
    # another value in one place inside: (path, new value of the whole)
    def change(g, t, v):
        k = t[0] if not isinstance(t, str) else ""
        if k == "S" : ts = g.S[t[1]]; n = [f".f{j}" for j in range(len(ts))]
        elif k == "W": ts = ["bool", ("opt", t[1]), "u8", t[1]]; n = [".a", ".o", ".b", ".v"]
        elif k == "tup": ts = t[1:]; n = [f".{j}" for j in range(len(ts))]
        elif k in ("list", "arr") and v: ts = [t[-1]] * len(v); n = [f"[{j}]" for j in range(len(v))]
        else: w = g.val(t); return "", t, w, w
        j = g.r.randrange(len(ts)); p, pt, pv, w = g.change(ts[j], v[j])
        return n[j] + p, pt, pv, type(v)(w if i == j else x for i, x in enumerate(v))
def program(seed):
    g = G(seed); g.made = []; decl = g.decls(); main = []; fns = []; out = []
    sh = lambda t, *v: [g.show(t, x) for x in v]; tf = lambda x: "true" if x else "false"; listed = lambda x: "[" + ", ".join(x) + "]"
    types = [("S", i) for i in range(len(g.S))] + [("E", i) for i in range(len(g.E))] + [g.typ() for _ in range(3)]
    for q, t in enumerate(types):
        a, b, c = g.val(t), g.val(t), g.val(t)
        if g.r.random() < .2: b = a
        said = []; n = g.name(t); body = [f"let {x}: {n} = {g.code(t, v, said)}" for x, v in (("a", a), ("b", b), ("c", c))] + ["go(a, b, c)"]
        A, B, C = sh(t, a, b, c); W = lambda x, o, b, v: f"W{{a: {x}, o: {o}, b: {b}, v: {v}}}"
        out += [f"@{k}" for k in said]
        out += [f"{A} {B}", listed([B, C, A, C, C]), f"{{x: {C}, y: {B}}}", f"{B} none false true {B}", f"{B} {A} {B} {C}", B, "no", f"{W('true', B, 7, B)} none",
                listed(["none", C, "none", "none", A, "none", A, "none", A]) + " 5", f"Ok((true, {A})) Err({B})", f"{B} {C} {A}", f"{B} {A}", f"{C} ({A}, 1, {B}) {listed([C, C])}", f"{A} {C} 9 false", W("false", "none", 9, A)]
        refs = g.has(t, lambda x: x[0] == "ref")
        if not refs:
            body.append("go_eq(a, b, c)"); out += [f"{tf(a == b)} {tf(b == c)} {tf(a == c)} true {tf(b == c)}", f"{tf(a == b)} false true true"]
            if not g.has(t, lambda x: x in ("f32", "f64") or x[0] == "map"):
                body.append("go_hash(a, b, c)"); m = []
                for k, v in ((a, 1), (b, 2), (c, 3)): m = [x for x in m if x[0] != k] + [(k, v)]
                out.append(f"{len(m)} " + " ".join(str(next(v for k, v in m if k == w)) for w in (a, b, c)) + " true")
            if not g.has(t, lambda x: x[0] == "W" or x[0] == "arr"):
                fns.append(JSON % (q, n, n)); body += [f"go_json_{q}(a)", f"go_json_{q}(b)"]; out += [f"{A} true", f"{B} true"]
            p, pt, pv, w = g.change(t, a)
            body += ["var z = a", f"z{p} = {g.code(pt, pv)}", 'print("{z} {a}")']; out.append(f"{g.show(t, w)} {A}")
            if t[0] == "E":
                v = g.E[t[1]]; body.append("print(match a { " + ", ".join(f".V{j}" + (f"({', '.join(f'p{i}' for i in range(len(x)))})" if x else "") + ' => "' + str(j) + "".join(f" {{p{i}}}" for i in range(len(x))) + '"' for j, x in enumerate(v)) + " })")
                out.append(str(a[0]) + "".join(" " + g.show(x, y) for x, y in zip(v[a[0]], a[1])))
        fns.append(f"fn t{q}() {{\n    " + "\n    ".join(body) + "\n}\n"); main.append(f"    t{q}()\n")
    for i, t in enumerate(g.made):
        if t[0] == "arr": fns.append(f"fn arr_{i}({', '.join(f'x{j}: {g.name(t[2])}' for j in range(t[1]))}) -> {g.name(t)} {{ return [{', '.join(f'x{j}' for j in range(t[1]))}] }}\n")
        else: fns.append(f"fn list_of_{i}(xs: []{g.name(t[1])}) -> {g.name(t)} {{ var r: {g.name(t)} = []; for x in xs {{ r.push(x) }}; return r }}\n")
    return HEAD + decl + "".join(fns) + "fn main() {\n" + "".join(main) + "}\n", "\n".join(out) + "\n"
def one(seed):
    src, want = program(seed); p = f"{tmp}/{seed}"; open(p + ".fang", "w", encoding="utf-8").write(src)
    env = {**os.environ, "FANG_TIDY": "1"} if seed % 2 else None        # loops move what they keep all the time
    for m in modes:
        r = subprocess.run([fang, "build", m, p + ".fang", "-o", p], capture_output=True, text=True, timeout=300, env=env)
        if r.returncode: return seed, m + " does not build\n" + (r.stdout + r.stderr)[:1500]
        r = subprocess.run([p], capture_output=True, text=True, timeout=60)
        if r.returncode or r.stdout != want:
            x, y = r.stdout.split("\n"), want.split("\n"); k = next((i for i, (u, v) in enumerate(zip(x, y)) if u != v), min(len(x), len(y)))
            return seed, f"{m} line {k + 1}\n  got    {x[k:k + 1]}\n  wanted {y[k:k + 1]}\n{r.stderr[:500]}"
    for x in (p, p + ".fang"): os.remove(x)
    return seed, None
bad = 0
with cf.ThreadPoolExecutor(6) as ex:
    for seed, why in ex.map(one, range(seed0, seed0 + count)):
        if why: bad += 1; print(f"program {seed} ({tmp}/{seed}.fang): {why}", flush=True)
        if bad >= 5: ex.shutdown(cancel_futures=True); break
print(f"{count} programs, {bad} wrong")
if not bad: shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if bad else 0)
