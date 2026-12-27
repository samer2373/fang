#!/usr/bin/env python3
"""Two places of one variable, both given as `mut`: every pair of 30 and of 60 paths through lists, arrays, structs, references and slices that all look at the same things.
Places that are the same, or of which one holds the other, must be refused; places in what the variable itself owns must be accepted when they differ.
usage: table_apart.py FANG"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); tmp = tempfile.mkdtemp(prefix="fang-apart-")
PRE = '''struct Box { n: i64, xs: List<i64> }
struct V { box: &mut Box, own: Box, view: [mut]i64, xs: List<i64>, arr: [2]Box }
struct H { v: V, r: &mut V }
fn grow(mut l: List<i64>) {
    l.push(1)
    l[0] += 1
}
'''
MAKE = '''    let box = new Box{n: 1, xs: [1, 2]}
    var all = [5, 6]
    let one = V{box: box, own: Box{n: 3, xs: [3, 4]}, view: all.view_mut(), xs: [7, 8], arr: [Box{n: 1, xs: [1, 2]}, Box{n: 1, xs: [1, 2]}]}
    let far = new V{box: box, own: Box{n: 3, xs: [3, 4]}, view: all.view_mut(), xs: [7, 8], arr: [Box{n: 1, xs: [1, 2]}, Box{n: 1, xs: [1, 2]}]}
    var vs = [one, one]
    var hs = [H{v: one, r: far}, H{v: one, r: far}]
'''
# (text, type, where it really is, owned by the variable)
def inside(at, key, own):
    out = []
    for k in "01":
        out += [(f"{at}.view[{k}]", "i64", ("all", k), False), (f"{at}.xs[{k}]", "i64", (*key, "xs", k), own), (f"{at}.arr[{k}].n", "i64", (*key, "arr", k, "n"), own), (f"{at}.arr[{k}].xs", "L", (*key, "arr", k, "xs"), own)]
    return out + [(f"{at}.box.n", "i64", ("box", "n"), False), (f"{at}.box.xs", "L", ("box", "xs"), False), (f"{at}.box.xs[0]", "i64", ("box", "xs", "0"), False),
        (f"{at}.own.n", "i64", (*key, "own", "n"), own), (f"{at}.own.xs", "L", (*key, "own", "xs"), own), (f"{at}.own.xs[1]", "i64", (*key, "own", "xs", "1"), own), (f"{at}.xs", "L", (*key, "xs"), own)]
VS = [p for i in "01" for p in inside(f"vs[{i}]", ("vs", i), True)]
HS = [p for i in "01" for p in inside(f"hs[{i}].v", ("hs", i), True) + inside(f"hs[{i}].r", ("far",), False)]
def one(job):
    k, a, b = job
    src = PRE + f'''fn both(mut a: {"List<i64>" if a[1] == "L" else "i64"}, mut b: {"List<i64>" if b[1] == "L" else "i64"}) {{ {"grow(mut a)" if a[1] == "L" else "a += 10"}; {"grow(mut b)" if b[1] == "L" else "b += 10"} }}
fn main() {{
{MAKE}    both(mut {a[0]}, mut {b[0]})
}}
'''
    src = re.sub(r"\{ (.*?); (.*) \}", lambda m: "{\n    " + m[1] + "\n    " + m[2] + "\n}", src)
    f = f"{tmp}/{k}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "check", f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    n = min(len(a[2]), len(b[2])); same = a[2][:n] == b[2][:n]
    if c.returncode and "[aliased-mut]" not in said: return "broken", src + said
    if same: return ("refused", "") if c.returncode else ("WRONG", src)
    if c.returncode and a[3] and b[3]: return "needless", src + said
    return ("refused", "") if c.returncode else ("accepted", "")
jobs = [(a, b) for P in (VS, HS) for a in P for b in P]; n = {}
with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, [(k, *j) for k, j in enumerate(jobs)]):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= 2: print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} pairs:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k in n for k in ("WRONG", "broken", "needless")) else 0)
