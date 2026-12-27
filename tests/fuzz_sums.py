#!/usr/bin/env python3
"""Loops that add and multiply numbers close to the limits of their types. In release builds such loops run without a stop
and look back at the end (src/quick.fang); the plain backend checks every step. Both must stop, or both give the same.
usage: fuzz_sums.py FANG COUNT [SEED]"""
import random, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-fuzzq-")
TYPES = ["i64", "i64", "i64", "i32", "i32", "u8", "u16", "i16", "u32", "i8", "u64"]
class G:
    def __init__(g, r): g.r = r
    def e(g, t, d, xs):
        r = g.r
        if d == 0 or r.random() < .25: return r.choice(xs + xs + [str(r.choice([1, 2, 3, 7, 100]))])
        k = r.random()
        if k < .06: return f"({r.choice(xs)} as {r.choice(['i8', 'i16', 'i32', 'u8', 'u16'])}) as {t}"          # -1 as u32 is large
        if k < .09: return f"({g.e(t, d-1, xs)} {r.choice('/%')} {r.choice(['2', '3', '(' + r.choice(xs) + ' & 3)', '(' + g.e(t, d-1, xs) + ' & 63)', r.choice(xs)])})"
        if k < .12: return f"a[(({g.e(t, d-1, xs)}) as i64) & {r.choice([1, 15, 63])}]"
        if k < .14 and t[0] == "i": return f"(-{r.choice(xs)})"
        if k < .8: return f"({g.e(t, d-1, xs)} {r.choice(['+', '+', '-', '*', '+%', '*%'])} {g.e(t, d-1, xs)})"
        if k < .9: return f"(if {g.c(t, xs)} {{ {g.e(t, d-1, xs)} }} else {{ {g.e(t, d-1, xs)} }})"
        return f"({g.e(t, d-1, xs)} & 7)"
    def c(g, t, xs): return f"{g.r.choice(xs)} {g.r.choice(['<', '>', '==', '>='])} {g.r.choice(xs + ['3', '10'])}"
    def kernel(g, i):
        r = g.r; t = r.choice(TYPES); tt = r.choice([t, t, "i64"]) if t not in ("u64",) else t
        xs = ["a[i]", "b[i]"] + (["w"] if r.random() < .4 else []); body = []; pre = ""
        if r.random() < .3: body.append(f"let x = a[i] {r.choice('+-*')} b[i]"); xs.append("x")
        if r.random() < .2: xs.append("last"); pre += f"var last: {t} = 1\n"
        for _ in range(r.choice([1, 1, 2, 3])):
            k = r.random(); s = ""
            if k < .45: s = f"t {r.choice(['+=', '+=', '-='])} {g.e(t, r.choice([0, 1, 1, 2]), xs)}"
            elif k < .55: s = f"c += {r.choice([1, 1, 2, 9])}"
            elif k < .7: s = f"o[i] = {g.e(t, 2, xs)}"
            elif k < .8: s = f"o[i] {r.choice(['+=', '-=', '*='])} {g.e(t, 1, xs)}"
            elif k < .82: s = f"o[i + 1] = {g.e(t, 1, xs)}"
            elif k < .85: s = f"o[i / 2] {r.choice(['+=', '-='])} {g.e(t, 1, xs)}"
            elif k < .9 and "last" in xs: s = f"last = {g.e(t, 1, xs)}"
            elif k < .95: s = f"t = t + {g.e(t, 1, xs)}"
            else: s = f"t *= {r.choice(['2', 'a[i]'])}"
            if r.random() < .3: s = f"if {g.c(t, xs)} {{ {s} }}"
            body.append(s)
        if r.random() < .15:
            # only sums that grow: the order in which the parts of a `par for` are added is not that of the plain backend
            t = tt = r.choice(["i64", "i64", "u32", "u8"]); m = " & 1152921504606846975" if t == "i64" else ""; pre = ""
            body = [x for x in (f"t += {r.choice(['a[i]', '(a[i] ^ b[i])', '(if a[i] > b[i] { a[i] } else { b[i] })'])}{m}", "c += 1", f"if a[i] > 3 {{ c += {r.choice([1, 9])} }}", f"o[i] = {g.e(t, 2, ['a[i]', 'b[i]', 'w'])}") if r.random() < .5] or [f"t += b[i]{m}"]
            if sum("c +=" in x for x in body) == 2: body.pop(0) if "c +=" in body[0] else body.pop(1)
            par = "par "
        else: par = ""
        n = r.choice(["o.len", "min(o.len, m)", "o.len - 1"]); lo = r.choice(["0", "0", "1"])
        B = "\n".join("        " + b for b in body)
        if par: loop = f"    par for i in {lo}..{n} {{\n{B}\n    }}"
        elif r.random() < .3: loop = f"    let e = {n}\n    var i = {lo}\n    while i < e {{\n{B}\n        i += {r.choice([1, 1, 2, 3])}\n    }}"
        elif r.random() < .15: loop = f"    for y in 0..3 {{\n    for i in {lo}..{n} {{\n{B}\n    }}\n    }}"
        else: loop = f"    for i in {lo}..{n} {{\n{B}\n    }}"
        def cast(v, a, b): return v
        return f"fn k{i}(a: []{t}, b: []{t}, mut o: [mut]{t}, w: {t}, m: i64, t0: {tt}, c0: i64) {{\n    var t: {tt} = t0\n    var c = c0\n    {pre}{loop}\n    print(\"{{t}} {{c}}\")\n}}\n", t, tt
LIM = lambda t: (0, 2**int(t[1:]) - 1) if t[0] == "u" else (-2**(int(t[1:]) - 1), 2**(int(t[1:]) - 1) - 1)
def one(seed):
    r = random.Random(seed); g = G(r); ks = []; src = ""
    while len(ks) < 5:
        s, t, tt = g.kernel(len(ks)); ks.append((t, tt, "par for" in s)); src += s
    src += "fn main() {\n    let which = args()[1].parse_int()!\n    let n = args()[2].parse_int()!\n    let size = args()[3].parse_int()!\n    var s = args()[4].parse_int()! as u64\n    let edge = args()[5].parse_int()!\n"
    for i, (t, tt, _) in enumerate(ks):
        lo, hi = LIM(t); L, H = LIM(tt); u = "u64"; low = "(0 - (1 << 62)) * 2" if tt == "i64" else str(L); top = str(H) if tt != "u64" else "(0 as u64 -% 1)"
        val = lambda: f"((s >> 11) % (size as u64 + 1)) as {t}" if t[0] == "u" else f"(((s >> 11) % (size as u64 * 2 + 1)) as i64 - size) as {t}"
        src += f"    if which == {i} {{\n        let a = [0 as {t}; n]\n        let b = [0 as {t}; n]\n        var o = [0 as {t}; n]\n        for i in 0..n {{\n            s = s *% 6364136223846793005 +% 1442695040888963407\n            a[i] = {val()}\n            s = s *% 6364136223846793005 +% 1442695040888963407\n            b[i] = {val()}\n            o[i] = a[i]\n        }}\n        var t0: {tt} = 5\n        if edge == 1 {{ t0 = {top} -% 1000 }}\n        if edge == 2 {{ t0 = {low} }}\n        if edge == 3 {{ t0 = {top} }}\n        k{i}(a, b, mut o, 3, n - 1, t0, if edge == 3 {{ 9223372036854775807 - 20 }} else {{ 0 }})\n        var h = 0\n        for x in o {{ h = h *% 31 +% x as i64 }}\n        print(h)\n    }}\n"
    src += "}\n"; src = src.replace(" -% 1000", " - 100")
    p = f"{tmp}/q{seed}.fang"; open(p, "w").write(src); exe = {}
    for m in ("dev", "release"):
        exe[m] = f"{tmp}/{seed}{m}"; q = subprocess.run([fang, "build", f"--{m}", p, "-o", exe[m]], capture_output=True, text=True)
        if q.returncode: return ("reject" if m == "dev" and "error" in q.stderr else "crash"), p, q.stderr[-600:]
    res = [0, 0]
    for i, (t, _, par) in enumerate(ks):
        hi = LIM(t)[1]
        for _ in range(14):
            n = r.choice([0, 1, 5, 15, 16, 17, 18, 40, 100, 333]); size = r.choice([1, 3, 50, 1000, 2**15, 2**31, 2**40, 2**57, 2**62, hi // 2, hi // n if n else 1, int(hi ** .5), int((hi / (n + 1)) ** .5)]); size = max(1, min(size, hi, 2**62))
            a = [str(v) for v in (i, n, size, r.getrandbits(40), r.choice([0, 0, 0, 1, 2, 3]))]
            out = [subprocess.run([exe[m], *a], capture_output=True, text=True, timeout=20) for m in ("dev", "release")]
            key = [(q.returncode, q.stdout if q.returncode == 0 else "trap at" in q.stderr if par else "integer overflow" in q.stderr or q.stderr.split("\n")[0]) for q in out]
            res[key[0][0] != 0] += 1
            if key[0] != key[1]: return "diff", p, f"{' '.join(a)}\n{out[0]}\n{out[1]}"
    for f in (p, *exe.values()): os.unlink(f)
    return "ok", res, ""
stat = {}; runs = [0, 0]; shown = 0
with cf.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as ex:
    for kind, p, msg in ex.map(one, range(seed0, seed0 + count)):
        stat[kind] = stat.get(kind, 0) + 1
        if kind == "ok": runs = [runs[0] + p[0], runs[1] + p[1]]
        elif shown < 5: shown += 1; print(kind, p, msg)
print(f"{stat.get('ok', 0)} of {count} programs with sums agree; {runs[0]} runs gave a result, {runs[1]} stopped"); sys.exit(stat.get("ok", 0) != count)
