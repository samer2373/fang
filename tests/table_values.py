#!/usr/bin/env python3
"""A list is a value: who has a copy never sees it change. Every way to take one, while a writable slice of the original is kept in every kind of thing, and written through later.
Both orders: the slice first, or the copy first. The copy must show what was in the list when it was taken.
usage: table_values.py FANG"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); tmp = tempfile.mkdtemp(prefix="fang-values-")
PRE = '''struct Win { w: [mut]i64 }
struct In { n: i64, xs: List<i64> }
struct Box { x: In, more: List<List<i64>> }
struct Deep { a: Win, all: List<Win> }
enum E { No, Has(xs: List<i64>), Sl(w: [mut]i64) }
fn id(xs: List<i64>) -> List<i64> { return xs }
fn opt(xs: List<i64>) -> ?List<i64> { return xs }
fn poke(w: [mut]i64) { w[0] = 77 }
fn pokes(ws: List<[mut]i64>) { ws[0][0] = 77 }
fn window(k: [mut]i64) -> Win { return Win{w: k} }
'''
# the original: made, the list in it
SRC = [("var a = [1, 1, 1]", "a"), ("var h = In{n: 1, xs: [1, 1, 1]}", "h.xs"), ("var g = [[1, 1, 1], [2]]", "g[0]"), ("var b = Box{x: In{n: 1, xs: [1, 1, 1]}, more: []}", "b.x.xs"), ("let r = new In{n: 1, xs: [1, 1, 1]}", "r.xs")]
# the slice: how it is kept, how it is written through
KEEP = [("let w = V", "w[0] = 77"), ("let w = [V]", "w[0][0] = 77"), ("var w: List<[mut]i64> = []\nw.push(V)", "w[0][0] = 77"), ("let w = Win{w: V}", "w.w[0] = 77"), ("let w = [Win{w: V}]", "w[0].w[0] = 77"), ("let w: ?[mut]i64 = V", "if let q = w { q[0] = 77 }"),
 ("var w = Map<i64, [mut]i64>{}\nw[0] = V", "if let q = w.get(0) { q[0] = 77 }"), ("let w = E.Sl(V)", "match w {\n    .Sl(q) => { q[0] = 77 }\n    else => {}\n}"), ("let w = new Win{w: V}", "w.w[0] = 77"), ("let w = [new Win{w: V}]", "w[0].w[0] = 77"), ("let w = window(V)", "w.w[0] = 77"),
 ("let w = Deep{a: Win{w: V}, all: []}", "w.a.w[0] = 77"), ("let w = Deep{a: Win{w: V}, all: [Win{w: V}]}", "w.all[0].w[0] = 77"), ("let w = [[V]]", "w[0][0][0] = 77"), ("let w = [V]", "poke(w[0])"), ("let w = [V]", "pokes(w)"), ("let w = [V]", "for q in w { q[0] = 77 }"), ("let w0 = [V]\nlet w = w0[0]", "w[0] = 77"), ("let w0 = Win{w: V}\nlet w = w0", "w.w[0] = 77")]
# the copy: how it is taken, how it is read
TAKE = [("let m = A", "m[0]"), ("var m = A", "m[0]"), ("let m: ?List<i64> = A", "(m ?? [0])[0]"), ("var m: ?List<i64> = A", "(m ?? [0])[0]"), ("let m = In{n: 0, xs: A}", "m.xs[0]"), ("let m = [A]", "m[0][0]"), ("var m: List<List<i64>> = []\nm.push(A)", "m[0][0]"),
 ("var m = Map<i64, List<i64>>{}\nm[0] = A", "(m.get(0) ?? [0])[0]"), ("let m = E.Has(A)", "(match m { .Has(q) => q[0], else => 0 })"), ("let m = id(A)", "m[0]"), ("let m = opt(A)", "(m ?? [0])[0]"), ("let m = new In{n: 0, xs: A}", "m.xs[0]"), ("let m0 = A\nlet m = m0", "m[0]"), ("let m0 = In{n: 0, xs: A}\nlet m = m0.xs", "m[0]"),
 ("let m = if A.len > 0 { A } else { [0] }", "m[0]"), ("var m = [0]\nm = A", "m[0]"), ("var m = In{n: 0, xs: []}\nm.xs = A", "m.xs[0]"), ("let m = Box{x: In{n: 0, xs: A}, more: [A]}", "m.more[0][0]"), ("let m = opt(A) ?? [0]", "m[0]")]
def program(s, k, t, slice_first):
    keep = k[0].replace("V", s[1] + ".view_mut()"); take = t[0].replace("A", s[1])
    lines = "\n".join([s[0], *((keep, take) if slice_first else (take, keep)), k[1], f"print({t[1]})", f"print({s[1]}[0])"])
    return PRE + "fn main() {\n    " + lines.replace("\n", "\n    ") + "\n}\n"
# inside one block, where the value has a name for a while; and as an argument
BLOCK = [("if let m = opt(A) {\n    W\n    print(m[0])\n}"), ("for m in [A] {\n    W\n    print(m[0])\n}"), ("for m in opt(A) ?? [] {\n    W\n    print(m)\n    break\n}"), ("match E.Has(A) {\n    .Has(m) => {\n        W\n        print(m[0])\n    }\n    else => {}\n}"), "ARG"]
def block(s, k, b):
    keep = k[0].replace("V", s[1] + ".view_mut()"); pre = PRE
    if b == "ARG":
        if "\n" in k[0] and "w0" in k[0] or k[1].startswith("poke"): return None
        ty = {"let w = V": "[mut]i64", "let w = [V]": "List<[mut]i64>", "var w: L": "List<[mut]i64>", "let w = Win": "Win", "let w = [Win": "List<Win>", "let w: ?": "?[mut]i64", "var w = Map": "Map<i64, [mut]i64>", "let w = E": "E", "let w = new": "&mut Win", "let w = [new": "List<&mut Win>", "let w = window": "Win", "let w = Deep": "Deep", "let w = [[V]]": "List<List<[mut]i64>>"}
        t = max((x for x in ty if k[0].startswith(x)), key=len)
        pre += f"fn late(m: List<i64>, w: {ty[t]}) {{\n    " + k[1].replace("\n", "\n    ") + "\n    print(m[0])\n}\n"; body = f"late({s[1]}, w)"
    else: body = b.replace("A", s[1]).replace("W", k[1])
    return pre + "fn main() {\n    " + "\n".join([s[0], keep, body, f"print({s[1]}[0])"]).replace("\n", "\n    ") + "\n}\n"
jobs = [program(s, k, t, o) for s in SRC for k in KEEP for t in TAKE for o in (True, False)] + [p for s in SRC for k in KEEP for b in BLOCK if (p := block(s, k, b))]
def one(job):
    i, src = job; f = f"{tmp}/{i}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "run", "--dev", f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    if c.stdout == "1\n77\n": return "right", ""
    if c.stdout.count("\n") == 2: return "WRONG", src + c.stdout
    return ("refused", "") if re.findall(r"error\[(stale-view|aliased-mut)\]", said) else ("broken", src + said)
n = {}; show = int(os.environ.get("SHOW", 2))
with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, enumerate(jobs)):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= show: print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} programs:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k in n for k in ("WRONG", "broken")) else 0)
