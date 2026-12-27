#!/usr/bin/env python3
"""Loops on all cores, nested and with totals: what the compiler accepts must give the same on one core, on many, and in the build without threads.
usage: fuzz_par.py FANG [N] [SEED]"""
import os, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
FANG = os.path.abspath(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 600; SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 1
HEAD = """struct Cell { v: i64, list: List<i64>, hits: i64 }
fn bump(mut n: i64) { n += 1 }
fn put(mut xs: List<i64>, i: i64, x: i64) { xs[i] = x }
fn put_s(xs: [mut]i64, i: i64, x: i64) { xs[i] = x }
fn total(xs: []i64) -> i64 { var t = 0; for x in xs { t = (t * 3 + x) % 1000003 }; return t }
fn Cell.hit(mut self) { self.hits += 1 }
fn Cell.see(self) -> i64 { return self.v + self.hits + total(self.list[..]) }
"""
class G:
    def __init__(self, r): self.r = r; self.k = 0
    def expr(self, vs, loops, depth=0):
        r = self.r; c = r.randint(0, 15)
        if c <= 5 and loops: return r.choice(loops)
        if c <= 7: return str(r.randint(0, 9))
        if c == 8 and vs: return r.choice(vs)
        if c == 9: return f"src[{loops[0] if loops else 0} % 64]"
        if c == 10: return f"{r.choice(['out', 'two'])}[{r.choice(loops or ['0'])} % 64]"
        if c == 11 and depth < 2: return f"{self.expr(vs, loops, depth + 1)} * 3 % 101"
        if c == 12 and depth < 2: return f"({self.expr(vs, loops, depth + 1)} + {self.expr(vs, loops, depth + 1)})"
        if c == 13: return r.choice([f"cells[{loops[0] if loops else 0}].v", f"cells[{loops[0] if loops else 0}].see()", "src.len", f"rows[{loops[0] if loops else 0}][1]"])
        return "1"
    def block(self, vs, loops, depth, ind):
        """vs: whole numbers that can be seen here, their own and those from outside"""
        r = self.r; out = []; vs = list(vs); pad = "    " * ind
        for _ in range(r.randint(1, 4)):
            c = r.randint(0, 21); i = loops[0] if loops else "0"; own = loops[-1] if loops else "0"
            e = self.expr(vs if r.random() < .25 else [v for v in vs if v.startswith("own")], loops)
            if c <= 5: out.append(f"{r.choice([v for v in vs if v != 's2'])} += {e}")
            elif c == 6: v = r.choice([v for v in vs if v.startswith("own")] + ["s2"]); out.append(f"{v} = {r.choice(['max', 'min'])}({v}, {e})")
            elif c <= 8: out.append(f"{r.choice(['out', 'two'])}[{r.choice([i, own, i])}] {r.choice(['=', '+='])} {e}")
            elif c == 9: out.append(r.choice([f"rows[{i}][{r.randint(0, 3)}] = {e}", f"rows[{i}].push({e})", f"cells[{i}].v = {e}", f"cells[{i}].list.push({e})", f"cells[{i}].hit()", f"cells[{i}].list = rows[{i}]", f"rows[{i}] = rows[{r.choice([i, '0'])}]"]))
            elif c <= 11: v = f"own{self.k}"; self.k += 1; out.append(f"var {v} = {e}"); vs.append(v)
            elif c <= 15 and depth < 3:
                self.k += 1; l = f"i{self.k}"; par = "par " if r.random() < .75 else ""; hi = r.choice([1, 3, 7])
                out.append(f"{par}for {l} in 0..{hi} {{\n" + self.block(vs, loops + [l], depth + 1, ind + 1) + pad + "}")
            elif c == 16 and depth < 3: out.append("scratch {\n" + self.block(vs, loops, depth + 1, ind + 1) + pad + "}")
            elif c == 17 and depth < 3: out.append(f"if {e} > {r.randint(0, 6)} {{\n" + self.block(vs, loops, depth + 1, ind + 1) + pad + "}")
            elif c == 18: out.append(r.choice([f"bump(mut {r.choice(vs)})", f"put(mut out, {i}, {e})", f"put_s(two.view_mut(), {i}, {e})"]))
            elif c == 19: v = r.choice(vs); self.k += 1; out.append(f"let f{self.k}: fn() -> i64 = || {v} + 1"); out.append(f"out[{i}] = f{self.k}()")
            elif c == 20: out.append(f"{r.choice([v for v in vs if v.startswith('own')] or vs)} = {r.randint(0, 3)}")
        if not out: out.append(f"{r.choice(vs)} += 1")
        return "".join(pad + x + "\n" for x in out)
    def fn(self, k):
        r = self.r; body = ""
        for _ in range(r.randint(1, 2)):
            self.k += 1; l = f"i{self.k}"
            body += f"    par for {l} in 0..64 {{\n" + self.block(["s0", "s1", "s2"], [l], 1, 2) + "    }\n"
            if r.random() < .5: body += f"    {r.choice(['s0', 's1'])} = {r.randint(0, 5)}\n"
        make = """    var src: List<i64> = []
    var out: List<i64> = []
    var two: List<i64> = []
    var rows: List<List<i64>> = []
    var cells: List<Cell> = []
    for i in 0..64 {
        src.push(i * 7 % 64)
        out.push(0)
        two.push(1)
        rows.push([i, 1, 2, 3])
        cells.push(Cell{v: i, list: [i], hits: 0})
    }
"""
        return f"fn go{k}() {{\n    var s0 = 0\n    var s1 = 1\n    var s2 = 2\n" + make + body + f"    var t = s0 * 7 + s1 * 5 + s2 + total(out[..]) + total(two[..])\n    for i in 0..64 {{ t = (t * 5 + cells[i].see() + total(rows[i][..])) % 1000000007 }}\n    print(\"{k} {{t}} {{s0}} {{s1}} {{s2}}\")\n}}\n"
def make(k):
    """a function, or None if the compiler refuses it"""
    p = G(random.Random(SEED * 1000003 + k)).fn(k); f = os.path.join(TMP, f"c{k}.fang"); open(f, "w").write(HEAD + p + f"fn main() {{ go{k}() }}\n")
    r = subprocess.run([FANG, "check", f], capture_output=True, text=True, timeout=60)
    codes = set(re.findall(r"error\[([a-z-]+)\]", re.sub(r"\x1b\[[0-9;]*m", "", r.stderr + r.stdout)))
    return p, r.returncode, codes
def batch(ks):
    f = os.path.join(TMP, f"b{ks[0][0]}.fang"); open(f, "w").write(HEAD + "".join(p for _, p in ks) + "fn main() {\n" + "".join(f"    go{k}()\n" for k, _ in ks) + "}\n")
    res = []
    for mode in ("--dev", "--release"):
        b = subprocess.run([FANG, "build", mode, f, "-o", f + mode], capture_output=True, text=True, timeout=300)
        if b.returncode != 0: return [(ks[0][0], "does not build: " + (b.stderr + b.stdout)[-500:])]
        for threads in ((1,) if mode == "--dev" else (1, 4, 8, 8)):
            r = subprocess.run([f + mode], capture_output=True, text=True, timeout=120, env={**os.environ, "FANG_THREADS": str(threads)})
            res.append((mode, threads, r.stdout.splitlines() + ([r.stderr[-300:]] if r.returncode != 0 else [])))
    bad = []
    for j, (k, p) in enumerate(ks):
        got = [(m, t, o[j] if j < len(o) else "nothing") for m, t, o in res]
        if len({g[2] for g in got}) != 1: bad.append((k, "\n".join(map(str, got)) + "\n" + p))
    return bad
def edge(k):
    """totals close to the limits of their types: both builds stop at the same place, or give the same"""
    r = random.Random(SEED * 7000003 + k); t, lo, hi = r.choice([("i8", -128, 127), ("u8", 0, 255), ("i16", -32768, 32767), ("i32", -2**31, 2**31 - 1), ("u32", 0, 2**32 - 1), ("i64", -2**63 + 1, 2**63 - 1)])
    n = r.choice([1, 2, 3, 200, 256, 257, 600]); few = r.randint(1, 6); big = lambda: r.choice([lo * 2 // 3, hi * 2 // 3, lo * 2 // 3, hi * 2 // 3, hi // 3, lo // 3, 1])
    xs = [big() if r.random() < few / n else r.choice([0, 0, 1]) for _ in range(n)]; op = r.choice(["+=", "+=", "+=", "*="]); start = r.choice([0, big(), big(), 1])
    if op == "*=": xs = [r.choice([1, 1, 1, 1, 2, 3, 0 if r.random() < .1 else 1]) if x else 1 for x in xs]
    at = {i: x for i, x in enumerate(xs) if x != (1 if op == "*=" else 0)}
    body = r.choice([f"t {op} xs[i]", f"par for j in 0..1 {{ t {op} xs[i] }}", f"scratch {{ t {op} xs[i] }}", f"t {op} xs[i]\n        n += 1"])
    return f"fn edge{k}() {{\n    var xs: List<{t}> = []\n    for i in 0..{n} {{ xs.push({1 if op == '*=' else 0}) }}\n" + "".join(f"    xs[{i}] = {x}\n" for i, x in at.items()) + f"    var n = 0\n    var t: {t} = {start}\n    par for i in 0..{n} {{\n        {body}\n    }}\n    print(\"{{t}} {{n}}\")\n}}\n"
def edges(count):
    f = os.path.join(TMP, "edges.fang"); open(f, "w").write("".join(edge(k) for k in range(count)) + "fn main() {\n    let k = args()[1].parse_int()!\n" + "".join(f"    if k == {k} {{ edge{k}() }}\n" for k in range(count)) + "}\n")
    for mode in ("--dev", "--release"):
        b = subprocess.run([FANG, "build", mode, f, "-o", f + mode], capture_output=True, text=True, timeout=300)
        if b.returncode != 0: return [(0, "does not build: " + (b.stderr + b.stdout)[-900:])], 0
    def runs(k):
        got = []
        for mode, threads in (("--dev", 1), ("--release", 1), ("--release", 8)):
            r = subprocess.run([f + mode, str(k)], capture_output=True, text=True, timeout=60, env={**os.environ, "FANG_THREADS": str(threads)}); got.append((r.returncode, r.stdout))
        return got
    with ThreadPoolExecutor(6) as ex: got = list(ex.map(runs, range(count)))
    return [(k, f"{g}\n{edge(k)}") for k, g in enumerate(got) if len(set(g)) != 1], sum(g[0][0] != 0 for g in got)
with tempfile.TemporaryDirectory() as TMP:
    with ThreadPoolExecutor(6) as ex:
        made = list(ex.map(make, range(N)))
        ok = [(k, p) for k, (p, code, _) in enumerate(made) if code == 0]
        why = {}
        for _, code, cs in made:
            if code != 0:
                for c in cs or {"?"}: why[c] = why.get(c, 0) + 1
        bad = [b for bs in ThreadPoolExecutor(3).map(batch, [ok[i:i + 25] for i in range(0, len(ok), 25)]) for b in bs]
    count = min(max(N // 4, 40), 400); more, stopped = edges(count); bad += more
    for k, what in bad[:int(os.environ.get("SHOW", "2"))]: print(f"--- {k}: {what}")
    print(f"par: {len(ok)} of {N} accepted, {len(bad)} of them give different results (with {count} totals near the limits of their types, {stopped} of which stop); refused: {', '.join(f'{c} {n}' for c, n in sorted(why.items(), key=lambda x: -x[1]))}")
    sys.exit(1 if bad or len(ok) < N / 20 else 0)
