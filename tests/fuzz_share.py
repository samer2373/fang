#!/usr/bin/env python3
"""Random functions that hand lists around: parameters that change, slices that come in and go out, ways out in the middle, maps, loops.
The answers come from the same compiler built with `can_take` (src/last.fang) switched off, which copies whenever it is in doubt.
usage: fuzz_share.py FANG COUNT [SEED]"""
import random, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); tmp = tempfile.mkdtemp(prefix="fang-fuzzs-")
PRE = """struct H { x: List<i64>, y: List<i64>, r: List<List<i64>>, m: Map<i64, List<i64>> }
struct K { s: []i64 }
fn head(xs: []i64) -> []i64 { return xs[0..xs.len / 2 + xs.len % 2] }
fn tryit(xs: List<i64>, n: i64) -> ?List<i64> { return if n % 5 == 4 { none } else { xs } }
fn may(xs: List<i64>, n: i64) -> Result<List<i64>, str> {
    if n % 4 == 3 { return .Err("no") }
    return .Ok(xs)
}
fn id(xs: List<i64>) -> List<i64> { return xs }
fn at(rs: List<List<i64>>, i: i64) -> List<i64> { return if rs.len > 0 { rs[i % rs.len] } else { [] } }
fn set(mut xs: List<i64>, v: i64) { if xs.len > 0 { xs[v % xs.len] = v * 10 } else { xs.push(v) } }
fn sets(mut rs: List<List<i64>>, i: i64, v: i64) { if rs.len > 0 { set(mut rs[i % rs.len], v) } }
fn look(mut o: []i64, s: []i64) { o = s }
fn keep(k: &mut K, s: []i64) { k.s = s }
"""
def alias(r, k):
    out = []; n = [0]; L = ["a", "b", "h.x", "h.y", "p"]; R = ["rows", "h.r", "q"]; ro = []; sl = ["s", "o", "k.s"]
    def lst():
        z = r.random()
        if z < .12: return f"[{r.randint(1, 9)}, {r.randint(1, 9)}]"
        if z < .2: return f"id({r.choice(L + ro)})"
        if z < .27: return f"(if n % 2 == 0 {{ {r.choice(L + ro)} }} else {{ {r.choice(L + ro)} }})"
        if z < .32: return f"at({r.choice(R)}, n)"
        if z < .36: return f"(try may({r.choice(L + ro)}, n))"
        if z < .39: return f"(h.m.get({r.randint(0, 3)}) ?? [])"
        return r.choice(L + L + ro)
    def rl(): return r.choice(R + R + [f"[{lst()}, {lst()}]", f"[{lst()}]"])
    def st(d, ind, q, loop):
        for _ in range(q):
            p = " " * ind; z = r.random(); n[0] += 1; i = n[0]
            if z < .18: out.append(p + f"{r.choice(R)}.push({lst()})")
            elif z < .24:
                # given away, and a new value, maybe with a way out in between
                l = r.choice(L); out.append(p + f"{r.choice(R)}.push({l})")
                if r.random() < .4: out.append(p + f"if n % 3 == {r.choice([0, 1, 2])} {{ return .Ok({i}) }}")
                out.append(p + f"{l} = {r.choice(['[]', '[8, 9]', lst(), 'try may([5, 6], n)'])}")
            elif z < .30: out.append(p + f"h.m[{r.choice(['n', '1', '2'])}{r.choice(['', ', []', ', [4]', ', ' + r.choice(L)])}]{r.choice(['.push(6)', '.append(' + r.choice(L) + ')'])}" if r.random() < .5 else p + f"h.m[{r.choice(['n', '1', '2'])}] = {lst()}")
            elif z < .42: out.append(p + f"{r.choice(L)} = {r.choice([lst(), lst(), '[]', '[8, 9]'])}")
            elif z < .55: out.append(p + f"set(mut {r.choice(L)}, n + {i})")
            elif z < .60: out.append(p + f"sets(mut {r.choice(R)}, n, {i})")
            elif z < .64: out.append(p + f"{r.choice(R)} = {r.choice([rl(), '[]'])}")
            elif z < .70 and ind == 4: m = r.random() < .33; out.append(p + f"{'var' if m else 'let'} v{i}: List<i64> = {lst()}"); (L if m else ro).append(f"v{i}")
            elif z < .72: out.append(p + f"h = H{{x: {lst()}, y: {lst()}, r: {rl()}}}")
            elif z < .74: out.append(p + "hs.push(h)")
            elif z < .75: out.append(p + "n += 1")
            elif z < .78: out.append(p + r.choice(["o = L[..]", "o = head(L)", "look(mut o, L[..])", "keep(k, L[..])", "k.s = head(L)"]).replace("L", r.choice(L)))
            elif z < .80: out.append(p + f"let z{i} = {r.choice(['L[..]', 'head(L)', 'K{s: L[..]}', '[head(L)]']).replace('L', r.choice(L))}"); sl.append(f"z{i}") if ind == 4 else None
            elif z < .81: out.append(p + f"let u{i} = tryit({r.choice(L)}, n) else {{ return .Ok({i}) }}"); ro.append(f"u{i}") if ind == 4 else None
            elif z < .85 and d:
                w = f"w{i}"; out.append(p + f"for {w} in {r.choice(R)} {{"); ro.append(w); st(d - 1, ind + 4, 2, 1); out.append(p + f"    n = n + {w}.len"); out.append(p + f"    if n > 40 {{ {r.choice(['break', 'break', 'return .Ok(1)'])} }}"); ro.remove(w); out.append(p + "}")
            elif z < .87 and d:
                l = r.choice(L); out.append(p + f"for e{i} in {r.choice(['head(' + l + ')', l, l + '[..]'])} {{"); st(d - 1, ind + 4, 2, 1); out.append(p + f"    n = (n + e{i}) % 50"); out.append(p + "}")
            elif z < .91 and d: out.append(p + f"for t{i} in 0..{r.choice([2, 3])} {{"); st(d - 1, ind + 4, 3, 1); out.append(p + "}")
            elif z < .96 and d: out.append(p + f"if n % {r.choice([2, 3])} == {r.choice([0, 1])} {{"); st(d - 1, ind + 4, 2, loop); out.append(p + (f"    return .Ok({i})\n" + p + "}" if r.random() < .3 else "}"))
            elif loop and z < .98: out.append(p + f"if n % 3 == {r.choice([0, 1, 2])} {{ {r.choice(['break', 'continue'])} }}")
            else: out.append(p + f"print(\"{{{r.choice(L + ro + R + sl)}}}\")")
    st(2, 4, r.randint(6, 14), 0)
    f = f"fn k{k}(mut p: List<i64>, mut q: List<List<i64>>, s: []i64, mut o: []i64, k: &mut K, n0: i64) -> Result<i64, str> {{\n    var n = n0\n    var a: List<i64> = [1, 2]\n    var b: List<i64> = [3]\n    var rows: List<List<i64>> = [[4], [5, 6]]\n    var h = H{{x: [1], y: [2, 3], r: [[7]]}}\n    var hs: List<H> = []\n" + "\n".join(out)
    f += "\n    print(\"{a} {b} {rows} {h} {hs} " + " ".join("{%s}" % v for v in ro + sl) + "\")\n    set(mut p, 1)\n    sets(mut q, 0, 5)\n    print(\"{p} {q} {a} {b} {rows} {h} {hs}\")\n    return .Ok(0)\n}\n"
    return f + f"fn go{k}(n: i64) {{\n    var p: List<i64> = [1, 1]\n    var q: List<List<i64>> = [[2], [3, 3]]\n    let first: List<i64> = [31, 32, 33]\n    var o = first[..]\n    let k = new K{{s: first[..]}}\n    k{k}(mut p, mut q, p[..], mut o, k, n)\n    print(\"{{p}} {{q}} {{o}} {{k.s}}\")\n    set(mut p, 3)\n    sets(mut q, 1, 3)\n    print(\"{{p}} {{q}} {{o}} {{k.s}}\")\n}}\n"
def run(a, t=60): return subprocess.run(a, capture_output=True, text=True, timeout=t)
def one(s):
    r = random.Random(s); src = PRE; good = 0
    # one function a program, so that one the compiler refuses does not hide others
    src += alias(r, 0) + "fn main() { for i in 0..4 { go0(i) } }\n"; p = f"{tmp}/{s}.fang"; open(p, "w").write(src); res = []
    for w, c, m in (("safe", safe, "--dev"), ("dev", fang, "--dev")) + ((("release", fang, "--release"),) if s % 10 == 0 else ()):
        x = f"{tmp}/{s}{w}"; q = run([c, "build", "--quiet", m, p, "-o", x])
        if q.returncode:
            if w == "safe": os.unlink(p); return "refused"
            return f"{p}: {w} does not compile\n{q.stderr[:600]}"
        q = run(["prlimit", "--as=2000000000", x], 20); os.unlink(x); res.append((q.returncode, q.stdout, q.stderr.split("\n")[0]))
    for x in res[1:]:
        if x != res[0]:
            a, b = x[1].split("\n") + [str(x)[-200:]], res[0][1].split("\n") + [str(res[0])[-200:]]; i = next(i for i in range(min(len(a), len(b))) if a[i] != b[i])
            return f"{p}, line {i} of the output\n   got {a[i][:400]}\n  want {b[i][:400]}"
    os.unlink(p)
# the compiler that copies when in doubt
src = f"{tmp}/safe-src"; subprocess.run(["cp", "-r", f"{root}/src", f"{root}/std", f"{root}/docs", f"{root}/examples", src + "/"], check=True) if os.makedirs(src) is None else None
text = open(f"{src}/src/last.fang").read(); mark = "fn Comp.can_take(mut self, n: i64) -> bool {\n"; assert mark in text
open(f"{src}/src/last.fang", "w").write(text.replace(mark, mark + "    if self.guess >= 0 { return false }\n"))
safe = f"{tmp}/safe"; q = run([fang, "build", "--quiet", "--dev", f"{src}/src/main.fang", "-o", safe]); assert q.returncode == 0, q.stderr
bad = refused = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for m in ex.map(one, range(seed0, seed0 + count)):
        if m == "refused": refused += 1
        elif m:
            bad += 1
            if bad <= 4: print("--- " + m)
print(f"{count - bad - refused} of {count - refused} programs share nothing they should not, {refused} refused"); sys.exit(bad > 0)
