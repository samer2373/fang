#!/usr/bin/env python3
"""Small loops with computed indices, built with several compilers: run.py ROUNDS LABEL=COMPILER...
The best time of each loop in microseconds, and how many times faster the last compiler is than the first. Each loop becomes a program of its own:
all in one `main`, the C compiler runs out of registers and the times say little about the loops."""
import os, re, subprocess, sys, tempfile, math, concurrent.futures as cf
here = os.path.dirname(os.path.abspath(__file__)); rounds = int(sys.argv[1]); comp = dict(a.split("=") for a in sys.argv[2:])
src = open(f"{here}/loops.fang", encoding="utf-8").read(); part = re.compile(r'    if not only or args\(\)\[1\] == "(\w+)" \{\n.*?\n    \}\n', re.S)
names = part.findall(src); ls = list(comp)
with tempfile.TemporaryDirectory(prefix="fang-index-") as d:
    def build(a):
        l, k = a; p = f"{d}/{k}.fang"
        q = subprocess.run([comp[l], "build", "--release", p, "-o", f"{d}/{l}-{k}"], capture_output=True, text=True)
        if q.returncode: sys.exit(q.stdout + q.stderr)
    for k in names: open(f"{d}/{k}.fang", "w", encoding="utf-8").write(part.sub(lambda m: m.group(0) if m.group(1) == k else "", src))
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(build, [(l, k) for l in ls for k in names]))
    print(f"{'':14}" + "".join(f"{l:>10}" for l in ls) + "    faster"); f = []
    for k in names:
        best = {}; said = set()
        for i in range(rounds):
            for l in ls[::1 if i % 2 else -1]:
                q = subprocess.run([f"{d}/{l}-{k}"], capture_output=True, text=True); said.add((q.returncode, q.stderr))
                best[l] = min(best.get(l, 1e18), float(q.stdout.split()[1]))
        f.append(best[ls[0]] / max(best[ls[-1]], .01))
        print(f"{k:14}" + "".join(f"{best[l]:10.2f}" for l in ls) + f"{f[-1]:9.2f}x" + ("   DIFFERENT RESULTS" if len(said) > 1 else ""), flush=True)
    print(f"{'mean':14}" + " " * 10 * len(ls) + f"{math.exp(sum(map(math.log, f)) / len(f)):9.2f}x")
