#!/usr/bin/env python3
"""Small loops with computed indices, built with several compilers: run.py ROUNDS LABEL=COMPILER...
The best time of each loop in microseconds, and how many times faster the last compiler is than the first."""
import os, subprocess, sys, tempfile, math
here = os.path.dirname(os.path.abspath(__file__)); rounds = int(sys.argv[1]); comp = dict(a.split("=") for a in sys.argv[2:])
with tempfile.TemporaryDirectory(prefix="fang-index-") as d:
    best = {}; said = {}
    for l, c in comp.items():
        q = subprocess.run([c, "build", "--release", f"{here}/loops.fang", "-o", f"{d}/{l}"], capture_output=True, text=True)
        if q.returncode: sys.exit(q.stdout + q.stderr)
    for i in range(rounds):
        for l in list(comp)[::1 if i % 2 else -1]:
            q = subprocess.run([f"{d}/{l}"], capture_output=True, text=True); said[l] = q.stderr
            for line in q.stdout.splitlines(): k, t = line.split(); best.setdefault(k, {}); best[k][l] = min(best[k].get(l, 1e18), float(t))
    if len(set(said.values())) != 1: print("DIFFERENT RESULTS", said)
    ls = list(comp); print(f"{'':14}" + "".join(f"{l:>10}" for l in ls) + "    faster"); f = []
    for k, b in best.items(): f.append(b[ls[0]] / max(b[ls[-1]], .01)); print(f"{k:14}" + "".join(f"{b[l]:10.2f}" for l in ls) + f"{f[-1]:9.2f}x")
    print(f"{'mean':14}" + " " * 10 * len(ls) + f"{math.exp(sum(map(math.log, f)) / len(f)):9.2f}x")
