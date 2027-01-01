#!/usr/bin/env python3
"""Loops with indices that are worked out: rows of a grid, strides, neighbours, several variables that move, small loops inside, lists that change
on the way. Some go past the end or past the limits of their type. Release builds make such checks once, before the loop (src/ends.fang), and leave out
those of numbers that are known to be small (src/widths.fang); the plain backend makes every one. All builds must print the same, or stop at the same place
with the same words. What was done before is printed as it happens, from around the loops.
usage: fuzz_index.py FANG COUNT [SEED]"""
import random, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
BUILDS = [["--dev"], ["--release"], ["--release", "--no-prove"]]
T = ["i64", "i64", "f64", "u8", "i32", "u32"]; KERNELS = 6
class G:
    def __init__(g, r, i):
        g.r, g.i = r, i; g.t = r.choice(T); g.calm = r.random() < .75; g.small = r.random() < .3       # the numbers that make up indices: i32 or i64
        g.it = "i32" if g.small else "i64"; g.names = []
        g.to = ["o", "o", "s.xs", "g[y]", "fixed", "v"]; g.of = ["a", "a", "a", "o", "s.xs", "g[y]", "g[1]", "fixed", "v"]
        if g.calm: g.of = g.to = [r.choice(["o", "s.xs", "s.xs", "g[y]", "g[1]", "rows[y]", "rows[1]", "v", "a"])]; g.to = ["o"] if g.of == ["a"] else g.to
    def lit(g): return f"{g.r.randint(0, 9)}.5" if g.t == "f64" else str(g.r.randint(0, 9))
    def still(g): return g.r.choice(["y", "w", "off", "3", "2", "1", "0", "m", "q.step"])
    def index(g, d=2):
        r = g.r; v = r.choice(g.names)
        k = r.random()
        if k < .2: return v
        if k < .4: return f"y * w + {v}"
        if k < .44 and d: u = r.choice(g.names); return f"({v} - {r.choice(['2', '3', 'off'])}) * ({u} - {r.choice(['6', '9', '12'])})"
        if k < .6: return f"{v} {r.choice('+-')} {g.still()}"
        if k < .65: return f"{v} * {g.still()}"
        if k < .68: return r.choice([f"{v} * off * 4", f"{v} * off * 8 + {r.choice(g.names)}"])        # may come back to where it began
        if k < .73: return f"{v} {r.choice(['/ 2', '>> 1', '<< 1', '/ 3', '% 7', '& 7'])}"
        if k < .78: return f"{g.still()} - {v}"
        if k < .95 and d: return f"({g.index(d - 1)}) {r.choice('++-')} {r.choice([g.still(), g.index(d - 1)])}"
        return f"b[({v}) & 15]" if not g.small else v
    def at(g, x): return f"{x}[{g.index()}]"
    def place(g): return g.at(g.r.choice(g.to))
    def read(g): return g.at(g.r.choice(g.of))
    def value(g, d=1):
        k = g.r.random()
        if d == 0 or k < .5: return g.read()
        if k < .6: return g.lit()
        op = g.r.choice("+-*") if g.t == "f64" else g.r.choice(["+%", "+%", "-%", "*%", "+", "^"])
        return f"({g.value(d - 1)} {op} {g.value(d - 1)})"
    def cond(g): return g.r.choice([f"{g.read()} > {g.lit()}", f"{g.r.choice(g.names)} > {g.still()}", f"{g.r.choice(g.names)} + 1 < w"])
    def line(g, d=1):
        r = g.r; k = r.random()
        if k < .4: return f"{g.place()} = {g.value()}"
        if g.calm and k > .9: return f"c = c ^ ({g.index()}) as i64"
        if k < .5: return f"{g.place()} {'+=' if g.t == 'f64' else '^='} {g.value()}"
        if k < .68: return f"t {'+=' if g.t == 'f64' else '= t +%'} {g.value()}"
        if k < .74 and d: return f"if {g.cond()} {{ {g.line(0)} }}"
        if k < .77 and d: return f"if {g.cond()} {{ {r.choice(['break', 'continue'])} }}"
        if k < .84 and d:
            g.names.append("k"); s = g.line(0); g.names.remove("k"); return f"for k in {r.choice(['0..3', '1..4', '0..9', '-1..2'])} {{ {s} }}"
        if k < .9: return f"c = c ^ ({g.index()}) as i64"
        return g.trouble()
    # what must not stay as it was before the loop
    def trouble(g):
        x = g.of[0]
        if x[:4] == "rows": return "first_shorter(rows)"
        if x in ("o", "s.xs", "g[y]", "g[1]") and g.r.random() < .7: return g.r.choice([f"{x}.pop()", f"shorter(mut {x})", f"shorter(mut {x})", f"shorter(mut {x})", "swap_rows(mut g)", f"{x}.push(t)", f"{x} = [t, t, t, t, t, t, t, t, t]", "swap_rows(mut g)", f"shorter(mut {x})"])
        return g.r.choice(["o.push(t)", "s.xs = a.to_list()", "g[y] = [t, t, t]", "g[1].push(t)", "off += 1", "w -= 1", "bump(mut off)", "bump(mut m)", "q.step += 1", "q.step = 2", "swap_rows(mut g)", "s.xs.pop()", "t = tell(a[0], t)"])
    def quiet(g): return g.line() if not g.calm else g.r.choice([f"{g.place()} = {g.value(0)}", f"{g.place()} = {g.value(0)}", f"t = {g.read()}", f"c = c ^ ({g.index()}) as i64", g.line()])
    def kernel(g):
        r = g.r; g.names = ["j"]; body = []; pre = ""
        if r.random() < .3: g.names.append("p"); step = r.choice(["1", "1", "3", "2", "w", "off"]); pre += f"        var p = {r.choice(['0', '0', 'off', 'w', 'y'])}\n"
        alone = "p" in g.names and g.calm and r.random() < .5
        if alone: g.names = ["p"]
        if r.random() < .35:
            body.append(f"let at = {g.index()}"); g.names.append("at")
            if r.random() < .3: body.append(f"let far = at {r.choice('+-')} {g.still()}"); g.names.append("far")
        for _ in range(r.choice([1, 1, 2] if g.calm else [1, 2, 2, 3])): body.append(g.quiet())
        if r.random() < .3:
            x = g.trouble(); body.insert(r.randint(0, len(body)), x if r.random() < .3 else f"if j == {r.choice(['1', '5', '9', 'w - 2'])} {{ {x} }}")
        if "p" in g.names:
            s = f"p {r.choice(['+=', '+=', '+=', '-='])} {step}"
            lets = sum(x.startswith('let') for x in body)
            body.insert(r.choice([len(body), len(body), r.randint(lets, len(body))]), s if r.random() < .85 else f"if {g.cond()} {{ {s} }}")
        g.names = ["j", "p"] if "p" in g.names else ["j"]
        odd = "p & 1 == 0" if "p" in g.names and r.random() < .6 else g.cond()
        if "p" in g.names and r.random() < .25: pre = f"        var p = off\n"; body.insert(0, f"{r.choice(g.to)}[p - off] = t")
        lo = r.choice(["0", "0", "0", "1", "off", "y"]); hi = r.choice(["w", "w", "w - 1", "m", "a.len" if not g.small else "m", "w + off", "o.len" if not g.small else "w"])
        k = r.random(); c = r.choice(["1", "1", "1", "2", "3", "m"])
        if c == "m": pre += "        if m <= 0 { return }\n"
        join = lambda b: "".join("            " + x + "\n" for x in b)
        if k < (.3 if g.small else .55) or any("continue" in x for x in body):
            if g.small: body.insert(0, "let j = jj as i32")
            loop = f"for {'jj' if g.small else 'j'} in {lo}..{hi} {{\n{join(body)}        }}"
        elif k < .8:
            body.insert(r.choice([len(body)] * 3 + [r.randint(0, len(body))]), f"j += {c}" if r.random() < (.6 if "p" in g.names else .9) else f"if {odd} {{ j += {c} }}"); pre += f"        var j = {lo}\n"
            if "p" in g.names and r.random() < .35: body.insert(len(body) - 1, "if p & 1 == 0 { continue }"); body = [x for x in body if "break" not in x]
            head = r.choice([f"j < {hi}", f"j < {hi}", f"j <= {hi}", f"j + off < {hi}", f"off + j < {hi}", f"j < {hi} and {g.read()} < {g.lit()}"])
            loop = f"while {head} {{\n{join(body)}        }}"
        else:
            body.append(f"j -= {c}"); pre += f"        var j = {r.choice(['w - 1', 'w', 'm', 'w - 2'])}\n"
            loop = f"while {r.choice(['j >= 0', 'j > 0', 'j >= off', 'j > y'])} {{\n{join(body)}        }}"
        t, it, z = g.t, g.it, "1.5" if g.t == "f64" else f"3 as {g.t}"
        n = g.i
        pre = pre.replace("var p = ", f"var p: {it} = ").replace("var j = ", f"var j: {it} = ")
        return f"""struct S{n} {{ xs: List<{t}> }}
struct Q{n} {{ step: {it} }}
fn bump{n}(mut x: {it}) {{ x += 1 }}
fn tell{n}(x: {t}, y: {t}) -> {t} {{ return if x > y {{ x }} else {{ y }} }}
fn shorter{n}(mut x: List<{t}>) {{ x.truncate(x.len / 2) }}
fn first_shorter{n}(rows: [mut]List<{t}>) {{ rows[1].truncate(rows[1].len / 2) }}
fn swap_rows{n}(mut g: List<List<{t}>>) {{ g.swap(0, 1) }}
fn k{n}(a: []{t}, mut o: List<{t}>, mut s: S{n}, mut g: List<List<{t}>>, b: []i64, v: [mut]{t}, rows: [mut]List<{t}>, w0: {it}, off0: {it}, m0: {it}, h: {it}) {{
    var t: {t} = {z}
    var c = 0
    var w = w0
    var off = off0
    var m = m0
    var q = Q{n}{{step: 2}}
    var fixed = [{z}; 40]
    for yy in 0..h {{
        let y = yy as {it}
{pre}        {loop}
        print("{{y}} {{t}} {{c}} {{w}} {{off}} {{o.len}} {{sum{n}(o)}} {{sum{n}(s.xs)}} {{sum{n}(g[0])}} {{sum{n}(rows[1])}} {{sum{n}(v)}} {{sum{n}(fixed)}}")
    }}
}}
fn sum{n}(xs: []{t}) -> i64 {{
    var h = 0
    for x in xs {{ h = h *% 31 +% {'(x * 4.0) as i64' if t == 'f64' else 'x as i64'} }}
    return h
}}
fn run{n}(w: i64, off: i64, m: i64, h: i64, size: i64, spread: i64) {{
    var a = [{z}; size]
    for i in 0..size {{ a[i] = {'(i * 7 % 11) as f64' if t == 'f64' else f'(i * 7 % 11) as {t}'} }}
    var b = [0; 16]
    for i in 0..16 {{ b[i] = i * 5 % 16 }}
    var o = a
    var s = S{n}{{xs: a}}
    var g = [a, a, a, a, a, a]
    var v = a
    var rows = g
    k{n}(a, mut o, mut s, mut g, b, v.view_mut()[0..size - spread], rows.view_mut(), w as {it}, off as {it}, m as {it}, h as {it})
}}
""".replace("bump(", f"bump{n}(").replace("tell(", f"tell{n}(").replace("first_shorter(", f"first_shorter{n}(").replace(" shorter(", f" shorter{n}(").replace("swap_rows(", f"swap_rows{n}(")
# numbers of known sizes: sums and products that just fit, or just do not
def sizes(r, n):
    U = ["u8", "u16", "u32", "i8", "i16", "i32"]
    wide = r.choice(["u64", "u64", "i64", "i64", "u32", "i32"]); bits = int(wide[1:])
    def atom():
        x = r.choice(["a[i]", "b[i]", "c[i]", "k"]); k = r.random()
        if k < .2: return str(r.choice([1, 2, 3, 255, 256, 65535])) if k < .1 or wide[0] == "u" else f"(-{r.choice([1, 2, 128, 32768])})"
        if x == "k": return "k"
        return f"({x} as {wide})"
    def ex(d):
        k = r.random()
        if d == 0 or k < .2: return atom()
        if k < .75: return f"({ex(d - 1)} {r.choice('++**-')} {ex(d - 1)})"
        if k < .9: return f"({ex(d - 1)} {r.choice(['>>', '%', '/', '&', '<<', '|', '^'])} {r.choice([1, 3, 7, 8, 16, 31])})"
        return f"(if a[i] > 7 {{ {ex(d - 1)} }} else {{ {ex(d - 1)} }})"
    A, B, C = (r.choice(U if bits == 64 else ["u8", "u16", "i8", "i16", "u16"]) for _ in range(3))
    # a product that is just below its limit, or just above
    most, M = 2**(bits - (wide[0] == "i")) - 1, {x: 2**(int(x[1:]) - (x[0] == "i")) - 1 for x in U}
    def edge(times=1):
        x, t = r.choice([("a", A), ("b", B), ("c", C)]); e = f"({x}[i] as {wide})"; b = M[t]; k = r.random(); c = r.choice([1, 2, 4, 7])
        if k < .35 and t[0] == "u": e, b = f"({e} % {2**c})", 2**c - 1
        elif k < .45: e, b = f"({e} & {2**c - 1})", 2**c - 1
        elif k < .55: e, b = f"({e} >> {c})", b >> c
        elif k < .65: e, b = f"({e} / {2**c})", b // 2**c
        elif k < .7 and t[0] == "u": e, b = f"({e} | 1)", b
        K = most // max(b * times, 1) + r.choice([0, 0, 1])
        return f"{e} * ({min(K, most)} as {wide})"
    rounds = r.choice([2, 3, 9, 15])
    near = "".join(f"        t = t ^ ({edge()})\n" for _ in range(r.choice([0, 1, 2])))
    if r.random() < .5: near += f"        var far: {wide} = 0\n        for j in 0..{rounds} {{ far += {edge(rounds)} }}\n        t = t ^ far\n"
    inner = f"        var s: {wide} = {r.choice([0, 1, 128])}\n        for j in 0..{rounds} {{ s {r.choice(['+=', '+=', '-='])} {r.choice(['TABLE%d[j] as %s * ' % (n, wide), '', atom() + ' * '])}{atom()} }}\n        t = t ^ s\n" if r.random() < .6 else ""
    return f"""const TABLE{n}: [16]u32 = [{', '.join(str(r.choice([0, 1, 9, 70, 255, 65535, 4294967295 if r.random() < .2 else 3])) for _ in range(16))}]
fn grow{n}(mut k: {wide}) {{ k = {2**(bits - 1) - 1} }}
fn k{n}(a: []{A}, b: []{B}, c: []{C}) {{
    var t: {wide} = 0
    var k: {wide} = {r.choice([0, 0, 1, 255])}
    for i in 0..a.len {{
        let x: {wide} = {ex(3)}
{near}{inner}        k = {r.choice([f'x >> {r.choice([bits // 2, bits - 8, 3])}', 'x & 255', 'x % 1000', f'{atom()} + 1', ex(1)])}
        {r.choice(['', 'k += 1', 'if x > 3 { k = 2 }', 'if x > 3 { grow%d(mut k) }' % n])}
        t = t ^ x ^ k
        print("{{t}}")
    }}
}}
fn run{n}(w: i64, off: i64, m: i64, h: i64, size: i64, spread: i64) {{
    var a: List<{A}> = []
    var b: List<{B}> = []
    var c: List<{C}> = []
    let ends = [0, 1, -1, 127, 128, 255, 32767, 32768, 65535, 2147483647, 2147483648, 4294967295]
    for i in 0..h {{
        a.push(ends[(w + i * 5) % 12] as {A})
        b.push(ends[(m + i * 7) % 12] as {B})
        c.push(ends[(size + i * i) % 12] as {C})
    }}
    k{n}(a, b, c)
}}
"""
# two variables that move side by side: their steps in any order, some rounds that take only one of them, and a start from where the last step just fits its type, or does not
def steps(r, n):
    t = r.choice(["i32", "i32", "u32", "i64"]); most = 2**(int(t[1:]) - (t[0] == "i")) - 1; c, d = r.choice([1, 1, 2, 3]), r.choice([1, 1, 1, 2])
    # (the last one may leave its type on the way to a place that is there)
    at = lambda: r.choice([f"xs[(p - from) as i64{r.choice(['', ' + 1', ' + 3', ' + j as i64'])}]"] * 2 + [f"xs[(j + from{r.choice(['', ' + 1'])}) as i64 - from as i64]"])
    skip = f"if {r.choice(['p', 'p', 'j', 's'])} & 1 == {r.choice('01')} {{ {r.choice(['continue', 'continue', 'break'])} }}"
    body = [f"s = s +% {at()}", f"p += {c}", f"j += {d}"] + ([skip] if r.random() < .6 else []) + ([f"s = s ^ {at()}"] if r.random() < .3 else [])
    if r.random() < .5: r.shuffle(body)
    lines = "".join(f"        {x}\n" for x in body)
    return f"""fn k{n}(xs: []i64, n: {t}, from: {t}) -> i64 {{
    var s = 0
    var j: {t} = 0
    var p = from
    while j < n {{
{lines}    }}
    print("{{j}} {{p}}")
    return s
}}
fn run{n}(w: i64, off: i64, m: i64, h: i64, size: i64, spread: i64) {{
    var xs: List<i64> = []
    for i in 0..size {{ xs.push(i * 7 % 11) }}
    let from = if m > 9 {{ {most} - (w / {d} * {c} - (off & 3) + h) }} else {{ off & 3 }}
    print("{{k{n}(xs, w as {t}, from as {t})}}")
}}
"""
def one(seed):
    r = random.Random(seed); src = ""; kinds = []
    for i in range(KERNELS):
        k = r.random(); kinds.append(k < .8); src += G(r, i).kernel() if k < .62 else steps(r, i) if k < .8 else sizes(r, i)
    src += "fn main() {\n    let n = args()[1..].map(|x| x.parse_int()!)\n" + "".join(f"    if n[0] == {i} {{ run{i}(n[1], n[2], n[3], n[4], n[5], n[6]) }}\n" for i in range(KERNELS)) + "}\n"
    p = f"{tmp}/i{seed}.fang"; exe = []
    open(p, "w").write(src)
    for j, m in enumerate(BUILDS):
        x = f"{tmp}/{seed}-{j}"; exe.append(x); q = subprocess.run([fang, "build", *m, p, "-o", x], capture_output=True, text=True)
        if q.returncode: return ("refused" if j == 0 and "error" in q.stderr and "C compiler" not in q.stderr else "crash"), p, (q.stdout + q.stderr)[-900:]
    res = [0, 0]
    for i in range(KERNELS):
        for _ in range(7):
            w = r.choice([0, 7, 8, 9, 10, 12, 16, 20, 33]); off = r.choice([0, 0, 1, 1, 2, -1, 5]); m = r.choice([w, 1, 2, 9, 12, 30]); big = r.random()
            if big < .12: off = r.choice([2**63 - 1, 2**63 - 9, -2**63, 2**62, 2**31 - 1, 2**31 - 5, -2**31])
            elif big < .25: off = r.choice([2**31, 2**63]) - 1 - w * r.choice([1, 1, 1, 2, 3]) + r.choice([-2, -1, 0, 1, 2, 3])
            elif big < .3: off = r.choice([2**60, 2**61, 2**62])
            elif big < .36: m = r.choice([2**63 - 1, 2**62 + 1, 2**31 - 1, 2**31 - 2])
            h = r.choice([1, 2, 3, 6]); spread = r.choice([0, 0, 0, 1])
            def run(x, size, most=20):
                q = subprocess.run([x, *map(str, (i, w, off, m, h, size, min(size, spread)))], capture_output=True, text=True, timeout=most)
                return q.returncode, q.stdout, q.stderr
            # (some loops go on for ages)
            try:
                # the smallest lists that are large enough, if there are any, and those around: a check that looks one place too far or not far enough shows there
                lo, hi = 0, 600; fits = run(exe[0], hi, .5)[0] == 0
                while fits and hi - lo > 1:
                    mid = (lo + hi) // 2; lo, hi = (lo, mid) if run(exe[0], mid, .5)[0] == 0 else (mid, hi)
                tries = [hi, hi - 1, hi - 2, hi - 3, hi + 1, hi - w] if fits and kinds[i] else [w * h, 40, 600]
                for size in tries:
                    if size < 0: continue
                    got = [run(exe[0], size, .5)] + [run(x, size) for x in exe[1:]]
                    res[got[0][0] != 0] += 1
                    if got[0] != got[1] or got[0] != got[2] or got[0][0] not in (0, 1, 101): return "diff", p, f"kernel {i}: {w} {off} {m} {h} {size} {min(size, spread)}\n" + "\n".join(str(g)[-400:] for g in got)
            except subprocess.TimeoutExpired: continue
    for f in (p, *exe): os.unlink(f)
    return "ok", res, ""
stat = {}; runs = [0, 0]; shown = 0
tmp = tempfile.mkdtemp(prefix="fang-fuzzi-")
with cf.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as ex:
    for kind, p, msg in ex.map(one, range(seed0, seed0 + count)):
        stat[kind] = stat.get(kind, 0) + 1
        if kind == "ok": runs = [runs[0] + p[0], runs[1] + p[1]]
        elif shown < 3 and kind != "refused" or stat == {"refused": 1}: shown += 1; print(kind, p, msg, flush=True)
bad = stat.get("diff", 0) + stat.get("crash", 0)
if not bad: subprocess.run(["rm", "-rf", tmp])
print(f"{stat.get('ok', 0)} of {count} programs with indices agree in all builds, {stat.get('refused', 0)} refused, {bad} differ; {runs[0]} runs gave a result, {runs[1]} stopped"); sys.exit(bad != 0 or stat.get("refused", 0) > count // 4)
