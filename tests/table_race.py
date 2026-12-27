#!/usr/bin/env python3
"""A `par for` writes to a list and reads through something that leads there: every way to hold a slice or reference, and every way to read it.
All elements are 1, the loop writes 2: whoever reads a 2 has seen the write of another iteration. Such a loop must be refused or stop. The same with a list of its own must work.
usage: table_race.py FANG"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); tmp = tempfile.mkdtemp(prefix="fang-race-")
PRE = '''const N = 600
struct K { c: []i64 }
struct Cell { xs: List<i64> }
struct Q { r: &mut Cell }
struct G { rows: List<List<i64>>, out: List<i64> }
enum E { No, Has(c: []i64) }
fn at(s: []i64, i: i64) -> i64 { return s[i] }
fn whole<T>(h: T, get: fn(T, i64) -> i64, i: i64) -> i64 { return get(h, i) }
fn ones(n: i64) -> List<i64> {
    var xs: List<i64> = []
    for i in 0..n { xs.push(1) }
    return xs
}
'''
# where the written list lies: made, the list, a slice of it
BASES = [("var b = ones(N)", "b", "b[0..]"), ("var g = G{rows: [ones(N), ones(N)], out: ones(N)}", "g.out", "g.out[0..]"), ("var g = G{rows: [ones(N), ones(N)], out: ones(N)}", "g.rows[0]", "g.rows[0][0..]"),
 ("let r = new Cell{xs: ones(N)}", "r.xs", "r.xs[0..]"), ("var b = ones(N)\nvar w = b.view_mut()", "w", "b[0..]"), ("var b = ones(N)\nvar w = b.view_mut()", "b", "w"), ("var gg = [ones(N), ones(N)]\nlet w = gg[0].view_mut()", "w", "gg[0][0..]"),
 ("var o = ones(N)\nvar own = ones(N)", "o", "OWN")]
# how it is held, its type, element J of it
HOLD = [("let h = V", "[]i64", "h[J]"), ("let h = [V]", "List<[]i64>", "h[0][J]"), ("var h = [V, V]", "List<[]i64>", "h[J % 2][J]"), ("let h = K{c: V}", "K", "h.c[J]"), ("let h = [K{c: V}]", "List<K>", "h[0].c[J]"),
 ("var h = Map<i64, []i64>{}\nh[0] = V", "Map<i64, []i64>", "(h.get(0)!)[J]"), ("let h: ?[]i64 = V", "?[]i64", "(h!)[J]"), ("let h: [1][]i64 = [V]", "[1][]i64", "h[0][J]"), ("let h = [[V]]", "List<List<[]i64>>", "h[0][0][J]"),
 ("let h = E.Has(V)", "E", "(match h { .Has(c) => c[J], else => 0 })"), ("let h = [E.Has(V)]", "List<E>", "(match h[0] { .Has(c) => c[J], else => 0 })"), ("let h0 = [V]\nlet h = h0[0]", "[]i64", "h[J]"), ("let h = new K{c: V}", "&mut K", "h.c[J]"), ("let h: &K = new K{c: V}", "&K", "h.c[J]")]
READ = ["GET", "at(HOLD0, J)", "look(h, J)", "sum(h, J)"]
def program(b, h, how):
    make, lst, view = b; hold, ty, get = h; own = view == "OWN"
    if own: view = "own[0..]"
    e = {"GET": get, "at(HOLD0, J)": f"at({get[:-3]}, J)", "look(h, J)": "look(h, J)", "sum(h, J)": "sum(h, J)"}[how].replace("J", "((i + 7) % N)")
    fns = f"fn look(h: {ty}, j: i64) -> i64 {{ return {get.replace('J', 'j')} }}\nfn sum(h: {ty}, j: i64) -> i64 {{\n    var t = 0\n    for k in j..j + 1 {{ t += {get.replace('J', 'k')} }}\n    return t\n}}\n"
    ind = lambda s: s.replace("\n", "\n    ")
    return PRE + fns + f'''fn main() {{
    let n = N
    {ind(make)}
    {ind(hold.replace("V", view))}
    var zs = ones(N)
    par for i in 0..n {{
        {lst}[i] = 2
        zs[i] = {e}
    }}
    var t = 0
    for z in zs {{ t += z }}
    print(if t == n {{ "RIGHT" }} else {{ "RACE" }})
}}
'''
jobs = [(b, h, how) for b in BASES for h in HOLD for how in READ if not (how.startswith("at") and not h[2].endswith("[J]"))]
def one(job):
    k, b, h, how = job; src = program(b, h, how); f = f"{tmp}/{k}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "run", "--dev", f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    if "RACE" in c.stdout: return "WRONG", src
    if "RIGHT" in c.stdout: return ("right", "") if b[2] == "OWN" else ("WRONG (missed by luck)", src)
    codes = set(re.findall(r"error\[([a-z-]+)\]", said))
    if codes - {"par-alias", "data-race", "par-capture"}: return "broken", src + said
    if b[2] == "OWN": return "own, refused", src + said
    return ("refused", "") if codes else ("stopped", "") if "overlaps another slice" in said else ("broken", src + said)
n = {}; show = int(os.environ.get("SHOW", 2))
with cf.ThreadPoolExecutor(min(4, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, [(k, *j) for k, j in enumerate(jobs)]):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= show: print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} loops:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k.startswith("WRONG") or k == "broken" for k in n) else 0)
