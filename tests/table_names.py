#!/usr/bin/env python3
"""One object under two names: through one of them a list (or map) is taken as a value, through the other one it is changed afterwards. The value must stay what it was.
The names: two references, a `mut` parameter and a reference, `mut self`, references in a list, struct or optional. usage: table_names.py FANG [--release]"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); mode = (sys.argv[2:] or ["--dev"])[0]; tmp = tempfile.mkdtemp(prefix="fang-names-")
PRE = '''struct In { n: i64, xs: List<i64> }
struct Obj { xs: List<i64>, x: In, g: List<List<i64>>, m: Map<str, List<i64>>, c: Map<i64, i64> }
struct Hold { r: &mut Obj }
enum E { No, Has(xs: List<i64>) }
fn set(mut to: List<i64>) { to[0] = 77 }
fn set2(mut to: List<i64>) { set(mut to) }
fn put(mut x: i64) { x = 77 }
fn obj(mut o: Obj) { o.xs[0] = 77; o.x.xs[0] = 77; o.g[0][0] = 77 }
fn far(o: &mut Obj) { obj(mut o) }
fn In.touch(mut self) { self.xs[0] = 77 }
fn id(xs: List<i64>) -> List<i64> { return xs }
fn opt(xs: List<i64>) -> ?List<i64> { return xs }
fn both(mut to: List<i64>, m: List<i64>) -> i64 { to[0] = 77; return m[0] }
fn grown(mut to: List<i64>, m: List<i64>) -> i64 { for i in 0..50 { to.push(9) }; to.insert(0, 77); return m[0] * 1000 + m.len }
fn elem(mut x: i64, m: List<i64>) -> i64 { x = 77; return m[0] }
fn whole(mut o: Obj, m: List<i64>) -> i64 { obj(mut o); return m[0] }
fn part(mut o: In, m: List<i64>) -> i64 { o.xs[0] = 77; return m[0] }
fn part2(mut o: In, m: In) -> i64 { o.xs[0] = 77; return m.xs[0] }
fn rows(mut o: List<List<i64>>, m: List<i64>) -> i64 { o[0][0] = 77; return m[0] }
fn List<i64>.over(mut self, m: List<i64>) -> i64 { self[0] = 77; return m[0] }
'''
# the parameters of the function that does it, what it calls the object when reading and when writing, how it is called with `r`
NAMES = [("a: &mut Obj, b: &Obj", "b", "a", "work(r, r)"), ("mut a: Obj, b: &Obj", "b", "a", "work(mut r, r)"), ("mut b: Obj, a: &mut Obj", "b", "a", "work(mut r, r)"), ("mut a: Obj, b: List<&Obj>", "b[0]", "a", "work(mut r, [r])"), ("a: Hold, b: Hold", "b.r", "a.r", "work(Hold{r: r}, Hold{r: r})"),
 ("a: List<&mut Obj>, b: List<&mut Obj>", "b[0]", "a[0]", "work([r], [r])"), ("mut a: Obj, b: Hold", "b.r", "a", "work(mut r, Hold{r: r})"), ("SELF b: &Obj", "b", "self", "r.work(r)"), ("SELF a: &mut Obj", "self", "a", "r.work(r)"), ("LOCAL", "q", "p", "work(r)")]
# the list in the object
WHERE = ["O.xs", "O.x.xs", "O.g[0]"]
WRITE = ["P[0] = 77", "set(mut P)", "set2(mut P)", "P.push(3)\nP[0] = 77", "P.insert(0, 77)", "put(mut P[0])", "let w = P.view_mut()\nw[0] = 77", "for k in 0..P.len { P[k] = 77 }", "obj(mut O)", "far(OREF)", "P.sort_by(|a, b| a > b)", "P[0] += 76"]
TAKE = [("let m = A", "m[0]"), ("var m = A", "m[0]"), ("let m: ?List<i64> = A", "(m ?? [0])[0]"), ("let m = In{n: 0, xs: A}", "m.xs[0]"), ("let m = [A]", "m[0][0]"), ("let m = E.Has(A)", "(match m { .Has(q) => q[0], else => 0 })"), ("let m = id(A)", "m[0]"), ("let m = opt(A) ?? [0]", "m[0]"), ("let m0 = A\nlet m = m0", "m[0]"),
 ("let m = if A.len > 0 { A } else { [0] }", "m[0]")]
BLOCK = ["if let m = opt(A) {\n    W\n    print(m[0])\n}", "for m in [A] {\n    W\n    print(m[0])\n}", "for m in A {\n    W\n    print(m)\n    break\n}", "match E.Has(A) {\n    .Has(m) => {\n        W\n        print(m[0])\n    }\n    else => {}\n}", "for i, m in A {\n    if i == 0 { W }\n    if i == 1 { print(m) }\n}"]
CALL = ["both(mut P, A)", "grown(mut P, A)", "elem(mut P[0], A)", "whole(mut O, A)", "part(mut O.x, A)", "part2(mut O.x, B.x)", "rows(mut O.g, A)", "P.over(A)"]
def program(names, where, body):
    params, rd, wr, call = names; a = where.replace("O", rd); p = where.replace("O", wr)
    if "OREF" in body and not (wr in ("a", "p") and "mut a: Obj" not in params or wr in ("a.r", "a[0]")): return None
    body = body.replace("OREF", wr).replace("A", a).replace("P", p).replace("O.", wr + ".").replace("mut O", "mut " + wr).replace("B.", rd + ".")
    head = "fn work(r: &mut Obj) {\n    let p = r\n    let q = p" if params == "LOCAL" else f"fn Obj.work(mut self, {params[5:]}) {{" if params.startswith("SELF") else f"fn work({params}) {{"
    return PRE + head + "\n    " + body.replace("\n", "\n    ") + "\n}\nfn main() {\n    let r = new Obj{xs: [1, 1], x: In{n: 0, xs: [1, 1]}, g: [[1, 1]]}\n    " + call + f"\n    print({where.replace('O', 'r')}[0])\n}}\n"
jobs = [(program(n, w, f"{t}\n{x}\nprint({g})"), "1") for n in NAMES for w in WHERE for x in WRITE for t, g in TAKE] + [(program(n, w, b.replace("W", x.replace("\n", "; "))), "1") for n in NAMES for w in WHERE for x in WRITE for b in BLOCK]
jobs += [(program(n, w, f"print({c})"), "1002" if c.startswith("grown") else "1") for n in NAMES for w in WHERE for c in CALL if not (c.startswith("part") and w != "O.x.xs" or c.startswith("rows") and w != "O.g[0]")]
jobs = [j for j in jobs if j[0]]
def one(job):
    i, (src, want) = job; f = f"{tmp}/{i}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "run", mode, f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    if c.stdout.startswith(want + "\n") and c.stdout.count("\n") == 2 and c.returncode == 0: return "right", ""
    if c.stdout.count("\n") == 2: return "WRONG", src + c.stdout
    code = re.findall(r"error\[(stale-view|aliased-mut)\]", said)
    return (f"refused ({code[0]})", src + said) if code else ("broken", src + said)
if len(sys.argv) > 3: jobs = jobs[::int(sys.argv[3])]
n = {}; show = int(os.environ.get("SHOW", 2))
with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, enumerate(jobs)):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= show and not kind.startswith("refused"): print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} programs:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k in n for k in ("WRONG", "broken")) else 0)
