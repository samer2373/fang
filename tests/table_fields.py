#!/usr/bin/env python3
"""A list out of one place of a variable is taken as a value, then another place of the same variable (or the same one) is changed. The value must stay what it was,
whatever was assigned to what before, and however the variable is held. usage: table_fields.py FANG [--release] [EVERY]"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); mode = (sys.argv[2:] or ["--dev"])[0]; tmp = tempfile.mkdtemp(prefix="fang-fields-")
PRE = '''struct In { a: List<i64>, b: List<i64> }
struct Obj { a: List<i64>, b: List<i64>, x: In, y: In, g: List<List<i64>>, r: &mut In, q: &mut In, w: List<[mut]i64> }
fn set(mut to: List<i64>) { to[0] = 77 }
fn swap2(mut p: List<i64>, mut q: List<i64>) { let t = p; p = q; q = t; p[0] = 77; q[0] = 77 }
fn all(mut o: Obj) { o.a[0] = 77; o.b[0] = 77; o.x.a[0] = 77; o.x.b[0] = 77; o.y.a[0] = 77; o.g[0][0] = 77; o.g[1][0] = 77; o.r.a[0] = 77; o.q.a[0] = 77 }
fn In.touch(mut self) { self.a[0] = 77; self.b[0] = 77 }
'''
PLACES = ["O.a", "O.b", "O.x.a", "O.x.b", "O.y.a", "O.g[0]", "O.g[1]", "O.r.a", "O.q.a"]
WRITE = ["P[0] = 77", "set(mut P)", "P.insert(0, 77)", "P = [77]\nP[0] = 78", "all(mut O)", "O.x.touch()", "O.r.touch()", "O.g.swap(0, 1)\nO.g[0][0] = 77\nO.g[1][0] = 77", "let t = O.a\nO.a = O.b\nO.b = t\nO.a[0] = 77\nO.b[0] = 77", "swap2(mut O.a, mut O.b)", "O.w[0][0] = 77", "let s = P.view_mut()\ns[0] = 77", "O.x = O.y\nO.x.a[0] = 77\nO.y.a[0] = 77"]
BEFORE = ["", "O.b = O.a", "O.x = O.y", "O.g[1] = O.g[0]", "O.g = [O.a, O.b]", "O.r.a = O.a", "O.q = O.r", "O.w = [O.a.view_mut()]", "O.a = O.x.a"]
TAKE = ["let v = V\n    W\n    print(v[0])", "var n = 0\n    for v in V {\n        W\n        n = v\n        break\n    }\n    print(n)", "var v = V\n    W\n    print(v[0])", "for k in 0..2 {\n        let v = V\n        if k == 0 { print(v[0]) }\n        W\n        if k == 1 { print(v[0] / 70) }\n    }"]
HOLD = [("var O = mk()", "o", ""), ("", "self", "Obj.go(mut self)"), ("", "o", "go(mut o: Obj)"), ("", "o", "go(o: &mut Obj)")]
def program(v, p, w, b, t, h):
    first, o, fn = h
    sub = lambda s: s.replace("P", p).replace("V", v).replace("O", o)
    pad = "\n        " if "for " in t else "\n    "
    body = (sub(first) + "\n    " if first else "") + (sub(b) + "\n    " if b else "") + sub(t).replace("W", sub(w).replace("\n", pad))
    mk = "fn mk() -> Obj { return Obj{a: [1], b: [1], x: In{a: [1], b: [1]}, y: In{a: [1], b: [1]}, g: [[1], [1]], r: new In{a: [1], b: [1]}, q: new In{a: [1], b: [1]}, w: [[1]]} }\n"
    main = "fn main() {\n    " + (body if not fn else "let o = new mk()\n    o.go()" if "self" in fn else "let o = new mk()\n    go(mut o)" if "mut o:" in fn else "let o = new mk()\n    go(o)") + "\n}\n"
    return PRE + mk + (f"fn {fn} {{\n    {body}\n}}\n" if fn else "") + main
jobs = [(program(v, p, w, b, t, h), "for k" in t, (v, p, w)) for v in PLACES for p in PLACES for w in WRITE for b in BEFORE for t in TAKE for h in HOLD if "P" in w or p == "O.a"]
jobs = jobs[::int(sys.argv[3]) if len(sys.argv) > 3 else 1]
def one(job):
    i, (src, loop, _) = job; f = f"{tmp}/{i}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "run", mode, f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    lines = c.stdout.split()
    if c.returncode == 0 and lines and lines[0] == "1" and (len(lines) == 1 or loop and lines[1] in "01"): return "right", ""
    if lines: return "WRONG", src + said
    code = re.findall(r"error\[(stale-view|aliased-mut)\]", said)
    return (f"refused ({code[0]})", src + said) if code else ("broken", src + said)
n = {}; show = int(os.environ.get("SHOW", 2))
with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, enumerate(jobs)):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= show and not kind.startswith("refused"): print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} programs:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k in n for k in ("WRONG", "broken")) else 0)
