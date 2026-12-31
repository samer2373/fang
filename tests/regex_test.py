#!/usr/bin/env python3
"""std/regex against Python's re on random expressions and texts. usage: regex_test.py FANG [COUNT] [SEED] [--release]"""
import os, random, re, signal, subprocess, sys, tempfile, warnings
os.environ["FANG_INSIDE"] = "1"        # tls.fang, net.fang and regex_probe.fang look inside the library
warnings.simplefilter("ignore")
a = [x for x in sys.argv[1:] if not x.startswith("--")]; fang = os.path.abspath(a[0]); count = int(a[1]) if len(a) > 1 else 20000; R = random.Random(int(a[2]) if len(a) > 2 else 1)
here = os.path.dirname(os.path.abspath(__file__)); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LIT = ["a", "b", "c", "ab", "é", "ß", "€", "😀", "_", "1", " ", "\\.", "\\n", "A", "\\x41", "\\u20ac"]
SETS = ["[ab]", "[^a]", "[a-c]", "[^a-cé]", "[\\w]", "[^\\d\\s]", "\\d", "\\w", "\\s", "\\D", "\\W", "\\S", ".", "[é-€]", "[b-]", "[]a]", "[^]]", "[à-ÿ😀]", "[\\]x]", "[A-Ca]"]
ZERO = ["^", "$", "\\b", "\\B"]
def one(d):
    k = R.random()
    if k < .45 or d <= 0: return R.choice(LIT)
    if k < .65: return R.choice(SETS)
    if k < .73: return R.choice(ZERO)
    s = alt(d - 1); return R.choice(["(%s)", "(%s)", "(?:%s)", "(?i:%s)", "(?P<n%d>%%s)" % R.randrange(10**6)]) % s
def rep(d):
    x = one(d); k = R.random()
    if x in ZERO or k < .6: return x
    if len(x) > 1 and x[0] not in "[(\\": x = "(?:%s)" % x
    return x + R.choice(["*", "+", "?", "{2}", "{1,2}", "{0,3}", "{1,}", "{0}"]) + R.choice(["", "", "?"])
def seq(d): return "".join(rep(d) for _ in range(R.choice([0, 1, 1, 2, 2, 3, 4])))
def alt(d): return "|".join(seq(d) for _ in range(R.choice([1, 1, 1, 2, 3])))
CH = "aaaabbbccAB_1 \n.é€😀ßx]"
rows, want = [], []
class Slow(Exception): pass
def slow(*_): raise Slow
# Python needs years for some of these; ours may not, but there is nothing to compare with
if hasattr(signal, "setitimer"): signal.signal(signal.SIGALRM, slow)
def limit(s):
    if hasattr(signal, "setitimer"): signal.setitimer(signal.ITIMER_REAL, s)
def matches(r, t):
    at = [0]
    for c in t: at.append(at[-1] + len(c.encode()))
    # after nothing the search goes on one character further, as in JavaScript, Go and Rust; Python looks at the same place again
    out = "ok"; last = -1; q = 0
    while q <= len(t) and (m := r.search(t, q)):
        if m.end() > m.start() or m.start() != last: out += f" {at[m.start()]},{at[m.end()]}" + "".join(":-" if g is None else f":{len(g.encode())}" for g in m.groups())
        last = m.end(); q = m.end() + (m.end() == m.start())
    return out
while len(rows) < count:
    p = R.choice(["", "", "", "(?i)", "(?s)", "(?m)"]) + alt(3); t = "".join(R.choice(CH) for _ in range(R.choice([0, 1, 3, 6, 12, 40])))
    if not t and "\\B" in p: continue       # before 3.14 Python found no \B in nothing
    try: r = re.compile(p, re.A)
    except re.error: continue
    if sum(int(x) + 1 for x in re.findall(r"\{\d*,?(\d+)", p)) > 40: continue
    # Python's `$` also stands before a last line's end; ours only at the end, as in JavaScript
    if "$" in p:
        q = p.replace("$", "$" if p.startswith("(?m)") else "\\Z"); r = re.compile(q, re.A)
    try: limit(.5); out = matches(r, t); limit(0)
    except Slow: continue
    rows.append((p, t)); want.append(out)
exe = tempfile.mkdtemp(prefix="fang-regex-") + "/probe" + (".exe" if os.name == "nt" else "")
b = subprocess.run([fang, "build", "--release" if "--release" in sys.argv else "--dev", f"{here}/regex_probe.fang", "-o", exe], capture_output=True, text=True)
if b.returncode: print(b.stdout + b.stderr); sys.exit(1)
o = subprocess.run([exe], input="".join(f"{p.encode().hex()} {t.encode().hex()}\n" for p, t in rows).encode(), capture_output=True)
got = o.stdout.decode().replace("\r", "").splitlines(); bad = groups = 0
if o.returncode or len(got) != count: print("FAILED", o.returncode, len(got), rows[min(len(got), count - 1)], o.stderr.decode()[-500:]); sys.exit(1)
strip = lambda s: re.sub(r":[^ ]*", "", s)
for (p, t), g, w in zip(rows, got, want):
    if g == w: continue
    # what a group holds after going round with nothing is a matter of taste; where matches begin and end is not
    if strip(g) == strip(w): groups += 1; continue
    bad += 1
    if bad < 12: print(f"FAILED {p!r} on {t!r}\n   ours   {g[:200]}\n   python {w[:200]}")
print(f"{count - bad} of {count} the same as Python; groups differ in {groups}"); sys.exit(bad > 0 or groups > count * 0.02)
