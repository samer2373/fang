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
GRIDS = [("let r = new Cell{xs: ones(N)}\nvar o = ones(N)", "o", "r.xs[0..]")]
# how it is held, its type, element J of it
HOLD = [("let h = V", "[]i64", "h[J]"), ("let h = [V]", "List<[]i64>", "h[0][J]"), ("var h = [V, V]", "List<[]i64>", "h[J % 2][J]"), ("let h = K{c: V}", "K", "h.c[J]"), ("let h = [K{c: V}]", "List<K>", "h[0].c[J]"),
 ("var h = Map<i64, []i64>{}\nh[0] = V", "Map<i64, []i64>", "(h.get(0)!)[J]"), ("let h: ?[]i64 = V", "?[]i64", "(h!)[J]"), ("let h: [1][]i64 = [V]", "[1][]i64", "h[0][J]"), ("let h = [[V]]", "List<List<[]i64>>", "h[0][0][J]"),
 ("let h = E.Has(V)", "E", "(match h { .Has(c) => c[J], else => 0 })"), ("let h = [E.Has(V)]", "List<E>", "(match h[0] { .Has(c) => c[J], else => 0 })"), ("let h0 = [V]\nlet h = h0[0]", "[]i64", "h[J]"), ("let h = new K{c: V}", "&mut K", "h.c[J]"), ("let h: &K = new K{c: V}", "&K", "h.c[J]")]
READ = ["GET", "at(HOLD0, J)", "look(h, J)", "sum(h, J)"]
def program(b, h, how, deep):
    make, lst, view = b; hold, ty, get = h; own = view == "OWN"
    if own: view = "own[0..]"
    e = {"GET": get, "at(HOLD0, J)": f"at({get[:-3]}, J)", "look(h, J)": "look(h, J)", "sum(h, J)": "sum(h, J)"}[how].replace("J", "((i + 7) % N)")
    fns = f"fn look(h: {ty}, j: i64) -> i64 {{ return {get.replace('J', 'j')} }}\nfn sum(h: {ty}, j: i64) -> i64 {{\n    var t = 0\n    for k in j..j + 1 {{ t += {get.replace('J', 'k')} }}\n    return t\n}}\n"
    ind = lambda s: s.replace("\n", "\n    ")
    out = PRE + fns + f'''fn main() {{
    let n = N
    {ind(make)}
    {ind(hold.replace("V", view))}
    var zs = ones(N)
    par for i in 0..n {{
        {lst}[i]{"[0]" if deep else ""} = 2
        zs[i] = {e}
    }}
    var t = 0
    for z in zs {{ t += z }}
    print(if t == n {{ "RIGHT" }} else {{ "RACE" }})
}}
'''
    if not deep: return out
    # the same with rows: a list of lists is written in depth
    out = re.sub(r"\[(j|k|\(\(i \+ 7\) % N\))\]", r"[\1][0]", out).replace("[]i64", "[]List<i64>").replace("List<List<i64>>, out: List<i64>", "List<List<List<i64>>>, out: List<List<i64>>").replace("struct Cell { xs: List<i64> }", "struct Cell { xs: List<List<i64>> }")
    out = out.replace("{ return s[i] }", "{ return s[i][0] }").replace("ones(N)", "rows(N)").replace("var zs = rows(N)", "var zs = ones(N)")
    return out.replace("fn look(", "fn rows(n: i64) -> List<List<i64>> {\n    var xs: List<List<i64>> = []\n    for i in 0..n { xs.push([1, 1]) }\n    return xs\n}\nfn look(", 1)
jobs = [(b, h, how, deep) for deep in (False, True) for b in BASES + ([] if not deep else GRIDS) for h in HOLD for how in READ if not (how.startswith("at") and not h[2].endswith("[J]"))]
# lists of lists, reached without any slice: first made, then written, then read; is it the same thing?
GRID = [("var a = rows(N)", "a", "a", True), ("var a = rows(N)\nlet h = a", "a", "h", False), ("var a = rows(N)\nvar h = a", "a", "h", False), ("var a = rows(N)\nvar h = a", "h", "a", False), ("var a = rows(N)\nlet h = [a]", "a", "h[0]", False),
 ("let r = new Cell{xs: rows(N)}", "r.xs", "r.xs", True), ("let r = new Cell{xs: rows(N)}\nlet q = r", "r.xs", "q.xs", True), ("let r = new Cell{xs: rows(N)}\nvar a = r.xs", "a", "r.xs", False), ("let r = new Cell{xs: rows(N)}\nvar a = rows(N)\nr.xs = a", "a", "r.xs", False),
 ("let r = new Cell{xs: rows(N)}\nlet h = [r, r]", "r.xs", "h[1].xs", True), ("let r = new Cell{xs: rows(N)}\nlet w = r.xs.view_mut()", "w", "r.xs", True), ("let r = new Cell{xs: rows(N)}\nlet w = r.xs.view_mut()\nlet h = r.xs", "w", "h", False),
 ("var s = Cell{xs: rows(N)}\nlet h = s", "s.xs", "h.xs", False), ("var s = [Cell{xs: rows(N)}, Cell{xs: rows(N)}]", "s[0].xs", "s[1].xs", False), ("var s = [Cell{xs: rows(N)}, Cell{xs: rows(N)}]", "s[0].xs", "s[0].xs", True), ("var s = [Cell{xs: rows(N)}, Cell{xs: rows(N)}]\nlet k = 0", "s[0].xs", "s[k].xs", True),
 ("var a = rows(N)\nlet w = a.view_mut()", "a", "w", True), ("var a = rows(N)\nlet w = a.view_mut()", "w", "a", True), ("var a = rows(N)\nlet h = Q{r: new Cell{xs: a}}", "a", "h.r.xs", False)]
def grid(g, how):
    make, to, src, same = g; read = {"GET": f"{src}[(i + 7) % N][0]", "sum": f"sum({src}[(i + 7) % N])", "all": f"all({src}, (i + 7) % N)", "row": f"row[0]", "fn": f"zs[i]"}[how]
    pre = PRE.replace("struct Cell { xs: List<i64> }", "struct Cell { xs: List<List<i64>> }") + '''fn rows(n: i64) -> List<List<i64>> {
    var xs: List<List<i64>> = []
    for i in 0..n { xs.push([1, 1]) }
    return xs
}
fn sum(r: List<i64>) -> i64 { return r[0] }
fn all(r: List<List<i64>>, i: i64) -> i64 { return r[i][0] }
fn both(mut to: List<List<i64>>, src: List<List<i64>>) -> i64 {
    var t = 0
    par for i in 0..N {
        to[i][0] = 2
        t += src[(i + 7) % N][0]
    }
    return t
}
'''
    row = f"        let row = {src}[(i + 7) % N]\n" if how == "row" else ""
    loop = f"    var t = 0\n    par for i in 0..N {{\n{row}        {to}[i][0] = 2\n        t += {read}\n    }}\n" if how != "fn" else f"    let t = both(mut {to}, {src})\n"
    return pre + "fn main() {\n    " + make.replace("\n", "\n    ") + "\n" + loop + '    print(if t == N { "RIGHT" } else { "RACE" })\n}\n'
# in a function: `to` and `src` are parameters, one of them behind a reference or in the object of the method; at the call the same thing or not
FORMS = [("mut to: LL, f: &Cell", "to", "f.xs", "mut r.xs, r"), ("f: &mut Cell, to: LL", "f.xs", "to", "r, r.xs"), ("f: &Cell, mut c: Cell", "c.xs", "f.xs", "r, mut r"), ("mut to: LL, f: List<&Cell>", "to", "f[0].xs", "mut r.xs, [r]"),
 ("mut to: LL, f: Q", "to", "f.r.xs", "mut r.xs, Q{r: r}"), ("mut to: LL, f: &Cell", "to", "h", "mut r.xs, r"), ("mut to: LL, src: LL", "to", "src", "mut r.xs, r.xs"), ("mut to: LL, src: LL", "to", "src", "mut a, r.xs"), ("mut to: LL, src: LL", "to", "src", "mut a, a"), ("mut to: LL, f: &Cell", "to", "f.xs", "mut a, r")]
def form(g, how):
    params, to, src, args = g; deep = how != "flat"
    ty = "List<List<i64>>" if deep else "List<i64>"; j = "[(i + 7) % N]"
    read = {"GET": f"{src}{j}[0]", "flat": f"{src}{j}", "sum": f"sum({src}{j})", "all": f"all({src}, (i + 7) % N)", "row": "row[0]", "put": f"{src}{j}[0]"}[how]
    pre = PRE.replace("struct Cell { xs: List<i64> }", f"struct Cell {{ xs: {ty} }}") + f"fn rows(n: i64) -> {ty} {{\n    var xs: {ty} = []\n    for i in 0..n {{ xs.push({'[1, 1]' if deep else '1'}) }}\n    return xs\n}}\n"
    if deep: pre += "fn sum(r: List<i64>) -> i64 { return r[0] }\nfn all(r: List<List<i64>>, i: i64) -> i64 { return r[i][0] }\n"
    row = f"        let row = {src}{j}\n" if how == "row" else ""
    own = "    let h = f.xs\n" if src == "h" else ""
    body = f"        {to}[i]{'[0]' if deep else ''} = 2\n        t += {read}\n" if how != "put" else f"        {to}[i][0] = {read}\n"
    # (`put`: a row that was written twice over would show as a sum that depends on the order; here only the compiler is asked)
    fn = f"fn both({params.replace('LL', ty)}) -> i64 {{\n{own}    var t = 0\n    par for i in 0..N {{\n{row}{body}    }}\n    return {'N' if how == 'put' else 't'}\n}}\n"
    return pre + fn + f"fn main() {{\n    let r = new Cell{{xs: rows(N)}}\n    var a = rows(N)\n    let t = both({args})\n    print(a.len + r.xs.len - N - N)\n" + '    print(if t == N { "RIGHT" } else { "RACE" })\n}\n'
SHARED = {0, 2, 3, 4}   # at the call it is the very same list; the others are copies or lists of their own
jobs += [(("", "", "" if k in SHARED else "OWN"), g, how, FORMS) for k, g in enumerate(FORMS) for how in ("GET", "flat", "sum", "all", "row", "put") if not (how == "flat" and g[2] == "h")]
jobs += [(("", "", "OWN" if not g[3] or how == "fn" else ""), g, how, None) for g in GRID for how in ("GET", "sum", "all", "row", "fn") if how != "fn" or g[1] != "w"]
def one(job):
    k, b, h, how, deep = job; src = grid(h, how) if deep is None else form(h, how) if deep is FORMS else program(b, h, how, deep); f = f"{tmp}/{k}.fang"; open(f, "w").write(src)
    c = subprocess.run([fang, "run", "--dev", f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr); os.remove(f)
    if "RACE" in c.stdout: return "WRONG", src
    if "RIGHT" in c.stdout: return ("right", "") if (b[2] == "OWN" or b[1] == "o") else ("WRONG (missed by luck)", src)
    codes = set(re.findall(r"error\[([a-z-]+)\]", said))
    if codes - {"par-alias", "data-race", "par-capture", "aliased-mut"}: return "broken", src + said
    if (b[2] == "OWN" or b[1] == "o"): return "own, refused", src + said
    return ("refused", "") if codes else ("stopped", "") if "overlaps another slice" in said else ("broken", src + said)
n = {}; show = int(os.environ.get("SHOW", 2))
with cf.ThreadPoolExecutor(min(4, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, [(k, *j) for k, j in enumerate(jobs)]):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= show: print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} loops:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k.startswith("WRONG") or k == "broken" for k in n) else 0)
