#!/usr/bin/env python3
"""Times variants side by side, interleaved, best of ROUNDS, to find a reason. Not part of the result.
usage: why.py ROUNDS SPEC...   SPEC is file[@label][:extra compiler options, separated by spaces]; the language is told by the ending."""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here); out = root + "/out"
fang = os.environ.get("FANG", root + "/tool/fang"); env = dict(os.environ, TMPDIR=root + "/tmp")
for d in (out, root + "/tmp"): os.makedirs(d, exist_ok=True)
specs = []
for n, s in enumerate(sys.argv[2:]):
    f, _, extra = s.partition(":"); f, _, label = f.partition("@"); x = f"{out}/v{os.getpid()}-{n}"; f = f"{root}/{f}"; e = dict(env)
    if f.endswith(".fang"):
        c = [fang, "build", "--release", f, "-o", x]
        if extra: e["FANG_CC"] = root + "/tool/cc.sh"; e["EXTRA"] = extra
    elif f.endswith(".rs"): c = ["rustc", "--edition", "2024", "-C", "opt-level=3", "-C", "target-cpu=native", "-C", "lto=fat", "-C", "codegen-units=1", "-C", "panic=abort", "-C", "strip=symbols", *extra.split(), f, "-o", x]
    else: c = ["clang", "-O3", "-march=native", "-ffp-contract=off", "-w", *extra.split(), f, "-lpthread", "-lm", "-o", x]
    r = subprocess.run(c, env=e, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout + r.stderr)
    specs.append((label or os.path.basename(f) + (" " + extra if extra else ""), x))
if not os.path.exists(out + "/launch-why"): subprocess.run(["clang", "-O2", root + "/launch.c", "-o", out + "/launch-why"], check=True)
best = {}; outs = set()
for n in range(int(sys.argv[1])):
    k = n % len(specs)
    for l, x in specs[k:] + specs[:k]:
        r = subprocess.run([out + "/launch-why", x + ".txt", x], capture_output=True, text=True)
        if r.returncode: sys.exit(f"{l}: {r.returncode} {r.stderr}")
        outs.add(open(x + ".txt").read()); v = [float(a) for a in r.stdout.split()]; best[l] = [min(a, b) for a, b in zip(best.get(l, v), v)]
for l, x in specs:
    print(f"{l:40} {best[l][0]:.3f} s  {best[l][1]:.3f} s cpu  {best[l][2]:.1f} MB"); os.remove(x); os.remove(x + ".txt")
if len(outs) != 1: print("outputs differ")
