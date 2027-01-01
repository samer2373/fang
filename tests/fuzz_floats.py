#!/usr/bin/env python3
"""Floats as text and back, against Python's `repr`, `float` and `%f`. usage: fuzz_floats.py FANG COUNT [SEED] [--dev or --release]
COUNT: how many numbers each backend prints and reads; they are random bits, subnormal, short, powers of two, and halves between two neighbours."""
import array, os, random, re, struct, subprocess, sys, tempfile
from fractions import Fraction
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]); r = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
modes = [a for a in sys.argv[4:]] or ["--dev", "--release"]
t = tempfile.mkdtemp(prefix="fang-floats-")
open(t + "/f.fang", "w").write('''use "std/json"
fn main() {
    let how = args()[1]
    if how == "read" { for line in read_stdin().lines() { print(f64_bits(line.parse_float()!)) } }
    if how == "json" { for line in read_stdin().lines() { print(f64_bits(must(read_json<f64>(line)))) } }
    if how == "json32" { for line in read_stdin().lines() { print(f32_bits(must(read_json<f32>(line)))) } }
    if how == "read" or how.starts_with("json") { return }
    while let s = read_bytes(8) {
        if s.len < 8 { break }
        var b: u64 = 0
        for i in 0..8 { b = b | s[i] as u64 << (i * 8) }
        let x = bits_f64(b)
        if how == "show" { print(x) } else if how == "show32" { print(bits_f32(b as u32)) } else { print("{x:.0} {x:.1} {x:.2} {x:.3} {x:.6} {x:.17} {x:.18} {x:.19} {x:.40}") }
    }
}
''')
def f64(b): return struct.unpack("<d", struct.pack("<Q", b))[0]
def f32(b): return struct.unpack("<f", struct.pack("<I", b))[0]
def bits(xs): return array.array("Q", array.array("d", xs).tobytes())
def plain(text):
    """`repr` writes 1e+16 and 1e-05 where Fang has 1e16 and 0.00001"""
    text = text.replace("e+", "e").replace("e-0", "e-")
    return re.sub(r"(-?)(\d)(?:\.(\d+))?e-5\b", lambda m: m[1] + "0.0000" + m[2] + (m[3] or ""), text) if "e-5" in text else text
def check(how, given, want, data):
    out = subprocess.run([t + "/f", how], input=data, capture_output=True)
    got = out.stdout.decode()
    if got == want: return
    a, b = got.split("\n"), want.split("\n")
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)) - 1)
    sys.exit(f"{mode} {how}: seed {sys.argv[3:]}, number {i}, {given[i] if i < len(given) else '?'}: got {a[i]}, wanted {b[i]}\n{out.stderr.decode()[:300]}")
def middle(b):
    """the number between those with the bits `b` and `b + 1`, as a fraction's digits and a power of ten"""
    e = b >> 52 & 2047; m = (b & (1 << 52) - 1 | (1 << 52 if e else 0)) * 2 + 1; e = max(e, 1) - 1076
    return (m << e, 0) if e >= 0 else (m * 5**-e, e)
def round32(text):
    """the bits of the f32 nearest to it, decided exactly where a double lies between two"""
    x = float(text)
    try: b = struct.unpack("<I", struct.pack("<f", abs(x)))[0]
    except OverflowError: return 0x7f800000 | (1 << 31 if x < 0 else 0)
    f = f32(b)
    for lo in (b - 1, b):
        if lo >= 0 and lo + 1 < 0x7f800000 and f32(lo) / 2 + f32(lo + 1) / 2 == abs(x):
            d = abs(Fraction(text)) - Fraction(abs(x))
            b = lo if d < 0 or d == 0 and lo % 2 == 0 else lo + 1
            break
    return b | (1 << 31 if text.startswith("-") else 0)
def short32(b):
    x = f32(b)
    if x == int(x) and x < 1e15: return f"{int(x)}.0"
    for n in range(9):
        near = "%.*e" % (n, x); digits, e = near.split("e"); m = int(digits.replace(".", "")); e = int(e) - n
        ok = [(abs(Fraction(k) * Fraction(10)**e - Fraction(x)), k & 1, k) for k in (m - 1, m, m + 1) if round32(f"{k}e{e}") == b]
        if ok: return plain(repr(float(f"{min(ok)[2]}e{e}")))
def one(n):
    # bits at random; then special ones
    a = array.array("Q", r.randbytes(n // 2 * 8))
    for i in range(n // 2):
        k = i % 5; s = r.getrandbits(64)
        if k == 0: b = s >> r.randint(12, 63) | (s & 1) << 63
        elif k == 1: b = (max(0, ((s % 2047) << 52) + r.choice((-2, -1, 0, 0, 1))))
        elif k == 2: b = bits([(s >> 24) % 10**r.randint(1, 12) / 10.0**r.randint(0, 9)])[0]
        elif k == 3: b = bits([float(f"{s % 10**r.randint(1, 17)}e{r.randint(-340, 300)}")])[0]
        else: b = bits([r.uniform(-1, 1) * 10.0**r.randint(-6, 20)])[0]
        a.append(b)
    xs = array.array("d", a.tobytes()); data = a.tobytes()
    text = "\n".join(map(repr, xs)) + "\n"
    check("show", xs, plain(text), data)
    nums = [x for x in xs if x - x == 0]; text = "\n".join(map(repr, nums)) + "\n"; want = "\n".join(map(str, bits(nums))) + "\n"
    check("read", nums, want, text.encode()); check("json", nums, want, text.encode())
    some = nums[-(n // 40):]
    check("fixed", some, "".join(" ".join("%.*f" % (p, x) for p in (0, 1, 2, 3, 6, 17, 18, 19, 40)) + "\n" for x in some), array.array("d", some).tobytes())
    # halves between two numbers, and a little beside them
    lines = []
    for x in r.sample(nums, n // 20):
        b = bits([abs(x)])[0]
        if b >= 0x7fefffffffffffff: continue
        m, e = middle(b); k = r.randint(0, 5)
        if k == 0: m = m * 10**30 + r.choice((1, -1)); e -= 30
        elif k == 1: m += r.choice((1, -1))
        elif k > 3 and len(str(m)) > 25: cut = len(str(m)) - r.randint(17, 22); m //= 10**cut; e += cut
        s = str(m); p = r.randint(1, len(s))
        lines.append(r.choice(("-", "")) + (s[:p] + "." + s[p:] + "0" + f"e{e + len(s) - p}" if r.random() < .6 else s + (f"E{e}" if e else "")))
    lines += [f"{r.choice(('-', ''))}{r.getrandbits(r.randint(1, 90))}e{r.randint(-345, 310)}" for _ in range(n // 20)]
    lines = [s for s in lines if abs(float(s)) != float("inf")]
    want = "\n".join(map(str, bits(map(float, lines)))) + "\n"
    check("read", lines, want, ("\n".join(lines) + "\n").encode())
    check("json", lines, want, ("\n".join(lines) + "\n").encode())
    # the same for an f32, which must not be rounded to an f64 on the way
    small = [r.choice((r.randrange(1, 0x7f7fffff), r.randrange(1, 0x1000000), r.randrange(0, 254) * 0x800000 + r.randint(1, 3))) for _ in range(n // 50)]
    check("show32", small, "".join(short32(b) + "\n" for b in small), array.array("Q", small).tobytes())
    lines = []
    for b in small:
        x = Fraction(f32(b)) / 2 + Fraction(f32(b + 1)) / 2; e = -(x.denominator.bit_length() - 1); m = x.numerator * 5**-e; k = r.randint(0, 3)
        if k == 0: m = m * 10**30 + r.choice((1, -1)); e -= 30
        elif k > 1 and len(str(m)) > 25: cut = len(str(m)) - r.randint(8, 22); m //= 10**cut; e += cut
        lines.append(f"{m}e{e}")
    check("json32", lines, "".join(f"{round32(s)}\n" for s in lines), ("\n".join(lines) + "\n").encode())
try:
    for mode in modes:
        subprocess.run([fang, "build", mode, t + "/f.fang", "-o", t + "/f"], check=True)
        done = 0
        while done < count:
            n = min(100000, max(count - done, 1000)); one(n); done += n
    print(f"{count} numbers, {' '.join(modes)}: the same as Python")
finally:
    for f in os.listdir(t): os.remove(f"{t}/{f}")
    os.rmdir(t)
