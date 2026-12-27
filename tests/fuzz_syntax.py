#!/usr/bin/env python3
"""Damages real programs at random. The compiler must answer with errors, never crash or hang.
usage: fuzz_syntax.py FANG COUNT [SEED]"""
import random, subprocess, sys, os, re, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-fuzzs-")
SRC = [open(f"{d}/{f}").read() for d in (here, f"{here}/../examples") for f in sorted(os.listdir(d)) if f.endswith(".fang")]
SRC += [c for f in ("errors.txt", "traps.txt") for c in re.split(r"(?m)^### .*\n", open(f"{here}/{f}").read()) if c.strip()]
WORDS = sorted(set(re.findall(r"\w+|[^\w\s]+", "\n".join(SRC))))
def one(seed):
    r = random.Random(seed); s = r.choice(SRC)
    if len(s) > 3000:                                    # a few whole top-level pieces
        parts = re.split(r"(?m)^(?=fn |test |struct |enum |const |use )", s); s = "".join(p for p in parts if r.random() < .5 or p.startswith(("use", "struct", "enum")))
    t = re.findall(r"\s+|\w+|[^\w\s]", s)
    if not t: return
    for _ in range(r.choice([1, 1, 1, 2, 3, 6])):
        k = r.randrange(len(t)); c = r.random()
        if c < .25: del t[k:k + r.randint(1, 3)]
        elif c < .5: t[k] = r.choice(WORDS)
        elif c < .65: t.insert(k, r.choice(WORDS))
        elif c < .8: j = r.randrange(len(t)); t[k], t[j] = t[j], t[k]
        elif c < .9: j = r.randrange(len(t)); t[k:k] = t[j:j + r.randint(1, 12)]
        elif c < .95: t = t[:k]
        else: t.insert(k, r.choice(["\0", "\x80", "\t", "\r", '"', "'", "{", "\\", "é", "9" * 30, "1e999", "0x", "0b2", "1_", "(" * 300]))
        if not t: return
    p = f"{tmp}/{seed}.fang"; open(p, "w", encoding="latin1", errors="replace").write("".join(t))
    for cmd in (["check"], ["check", "--json"]) if seed % 9 == 0 else (["check"],):
        try: q = subprocess.run([fang, *cmd, p], capture_output=True, timeout=10)
        except subprocess.TimeoutExpired: return seed, "hangs", p, ""
        if q.returncode not in (0, 1): return seed, f"exit {q.returncode}", p, q.stderr.decode("latin1")[-200:]
        if q.returncode == 1 and not (q.stdout + q.stderr).strip(): return seed, "silent failure", p, ""
    text = "".join(t)
    if q.returncode == 0 and not re.search(r"write_|remove|run_|http|store|clock|random|args\(\)\[|read_stdin|read_line|sleep|embed|1000000|make_dir|rename|open_", text):
        # still valid: both backends must build it and do the same
        kind = "test" if re.search(r"(?m)^test ", text) else "run"; got = {}
        for m in ("--dev", "--release"):
            x = f"{p[:-5]}{m}"
            try: q = subprocess.run(["timeout", "-s", "KILL", "6", fang, kind, m, "--strict-fp", p], capture_output=True, timeout=60, cwd=tmp, env={**os.environ, "DISPLAY": "", "FANG_THREADS": "2", "TMPDIR": tmp})
            except subprocess.TimeoutExpired: return seed, "hangs in the backend", p, m
            e = q.stderr.decode("latin1"); got[m] = (q.returncode, re.sub(rb"    (called from|\.\.\. ).*\n", b"", q.stdout + q.stderr))
            if "C compiler failed" in e and "cannot find -l" not in e or "trap at src/" in e or "Stack dump" in e: return seed, f"backend {m} exit {q.returncode}", p, e[-300:]
        a, b = got["--dev"], got["--release"]
        if a != b and -9 not in (a[0], b[0]) and not {137, 124} & {a[0], b[0]} and b"overflow" not in a[1]: return seed, "backends differ", p, repr(a)[-260:] + "\n" + repr(b)[-260:]
    os.unlink(p)
bad = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for r in ex.map(one, range(seed0, seed0 + count)):
        if r:
            bad += 1
            if bad <= 8: print(*r[:3], "\n   ", r[3].strip().replace("\n", "\n    "))
print(f"{count - bad} of {count} damaged programs handled"); sys.exit(bad > 0)
