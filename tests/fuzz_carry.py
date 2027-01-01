# Random loops that read what the round before has stored: release builds keep that in a register, dev builds do not. Both must print the same and stop
# at the same place.
import random, subprocess, sys, tempfile, os
from concurrent.futures import ThreadPoolExecutor
fang, count, seed = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1
T = ["i64", "i64", "i32", "u8", "f64"]
def program(r):
    t = r.choice(T); n = r.randint(1, 40); off = r.choice([0, 0, 0, 1, 2, -1]); grid = r.random() < .3
    row = "g[i]" if grid else r.choice(["a", "a", "s.a"])
    def at(o): return f"j + {o}" if o > 0 else f"j - {-o}" if o < 0 else "j"
    lit = lambda: f"{r.randint(0, 9)}.5" if t == "f64" else str(r.randint(0, 9))
    def ex(d):
        k = r.random()
        if d == 0 or k < .3: return r.choice([f"{row}[{at(off - 1)}]"] * 4 + [f"b[j]", f"b[{at(r.choice([-1, 0, 1]))}]", lit(), "v", f"{row}[{at(off)}]", f"{row}[{at(off - 2)}]", f"a[{at(off - 1)}]"])
        if k < .5: return f"{r.choice(['min', 'max'])}({ex(d - 1)}, {ex(d - 1)})"
        if k < .65: return f"(if {ex(d - 1)} {r.choice(['<', '>=', '=='])} {ex(d - 1)} {{ {ex(d - 1)} }} else {{ {ex(d - 1)} }})"
        if t == "f64": return f"({ex(d - 1)} {r.choice('+-*')} {ex(d - 1)} * 0.25)"
        return f"(({ex(d - 1)} {r.choice(['+', '+', '-', '*', '/', '%'])} {ex(d - 1)}){r.choice([' % 100'] * 7 + [''])})"
    def store(): return f"{row}[{at(off)}] {r.choice(['=', '=', '=', '+='])} {ex(2)}"
    body = []
    for _ in range(r.randint(0, 2)): body.append(r.choice([f"v = {ex(1)}", store(), f"if {ex(1)} > {lit()} {{ v = {ex(1)} }}", f"if {ex(0)} > {lit()} {{ {store()} }}"]))
    body.append(r.choice([store(), store(), f"if {ex(1)} > {lit()} {{ {store()} }} else {{ {store()} }}", f"if {ex(1)} > {lit()} {{ {store()} }}"]))
    if r.random() < .2: body.append(f"v = {ex(1)}")
    if r.random() < .1: body.append(f"if v > {lit()} {{ break }}")
    lo = r.choice([0, 1, 1, 1, 2, 3, n]); hi = r.choice([n, n, n, n - 1, n - 2, n - 3, n - 2, n - 1, n - 2, n + 1])
    z = "1.5" if t == "f64" else f"3 as {t}"
    loop = f"for j in {lo}..top {{ " + "\n            ".join(body) + " }"
    return f"""struct S {{ a: List<{t}> }}
fn work(mut a: List<{t}>, b: List<{t}>, mut s: S, mut g: List<List<{t}>>, top: i64) -> {t} {{
    var v = {z}
    for i in 0..{r.choice([2, 2, 3])} {{
        {loop}
    }}
    return v
}}
fn main() {{
    var a = [{z}; {n}]
    var b = [{z}; {n}]
    for i in 0..{n} {{ b[i] = ((i * 7 + 2) % 11) as {t} }}
    var s = S{{a: b}}
    var g = [a, b]
    let v = work(mut a, b, mut s, mut g, {hi})
    print("{{v}} {{a}} {{s.a}} {{g}}")
}}
"""
def one(i):
    r = random.Random(seed * 1000003 + i); p = program(r); f = f"{tmp}/c{i}.fang"; open(f, "w").write(p); out = []
    for m in ("--dev", "--release"):
        b = subprocess.run([fang, "build", m, f, "-o", f"{tmp}/c{i}.x"], capture_output=True, text=True, timeout=300)
        if b.returncode: return ("refused", b.stderr + b.stdout, p)
        q = subprocess.run([f"{tmp}/c{i}.x"], capture_output=True, text=True, timeout=60); out.append((q.returncode, q.stdout, q.stderr))
        os.unlink(f"{tmp}/c{i}.x")
    return ("same" if out[0] == out[1] else "BAD", str(out), p)
with tempfile.TemporaryDirectory(prefix="fang-carry-") as tmp:
    with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as pool: got = list(pool.map(one, range(count)))
bad = [g for g in got if g[0] == "BAD"]; refused = [g for g in got if g[0] == "refused"]; stops = sum("(101" in g[1] for g in got)
for g in bad[:3]: print(g[2], g[1], sep="\n")
if len(refused) > count // 4: print(refused[0][2], refused[0][1])
print(f"carry: {count - len(bad) - len(refused)} of {count} loops do the same in both builds ({stops} stop), {len(refused)} refused, {len(bad)} differ")
sys.exit(1 if bad or len(refused) > count // 4 else 0)
