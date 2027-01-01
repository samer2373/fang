#!/usr/bin/env python3
"""Sixteen programs that look like work, in Fang, Rust, C and (eleven of them) Blood: time, processor time, peak memory, lines, build time.
Runs are interleaved, the order of the languages changes each round, and the best of ROUNDS counts. Outputs are compared with expect/.
usage: run.py run|build|lines|table [ROUNDS] [name,name...]       results go to results.json, next to what is there already
toolchains: $FANG, $BLOOD (paths), rustc, clang; $BENCH_OUT for the builds. Linux. Give it a limit for memory: systemd-run --user --scope -p MemoryMax=3G ./run.py ...
"fang" asks for huge pages (the default), "fang-4k" is the same program with FANG_HUGE=0. Nobody else asks."""
import json, os, re, shutil, subprocess, sys, tempfile, time
here = os.path.dirname(os.path.abspath(__file__))
fang, blood = os.environ.get("FANG", os.path.join(here, "..", "..", "fang")), os.environ.get("BLOOD", "blood")
out = os.environ.get("BENCH_OUT", os.path.join(tempfile.gettempdir(), "fang-work")); os.makedirs(out, exist_ok=True)
names = "json vm bignum text grid btree lz sha256 blur fft herd nn search strsort lu uneven".split()
ends = {"fang": "fang", "rust": "rs", "c": "c", "blood": "blood"}
cols = ["fang", "fang-4k", "rust", "c", "blood"]
env = dict(os.environ, BLOOD_CC="clang", BLOOD_OBJ_CACHE="0", TMPDIR=out)
env.pop("FANG_HUGE", None)
def source(l, b): return f"{here}/{l}/{b}.{ends[l]}"
def has(l, b): return os.path.exists(source(l, b))
def build(l, b):
    x = f"{out}/{l}-{b}"; src = source(l, b); d = out
    if l == "fang": c = [fang, "build", "--release", src, "-o", x]
    if l == "rust": c = ["rustc", "--edition", "2024", "-C", "opt-level=3", "-C", "target-cpu=native", "-C", "lto=fat", "-C", "codegen-units=1", "-C", "panic=abort", "-C", "strip=symbols", src, "-o", x]
    if l == "c": c = ["clang", "-O3", "-march=native", "-ffp-contract=off", "-w", src, "-lpthread", "-lm", "-o", x]
    if l == "blood":
        d = x + "-src"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.copy(src, d)
        open(d + "/package.blood", "w").write('Package { name: "bench" }\n')
        c = [blood, "build", "main", "--release", "-o", x]
    t = time.perf_counter(); r = subprocess.run(c, cwd=d, env=env, capture_output=True, text=True); t = time.perf_counter() - t
    if r.returncode: sys.exit(f"{l} {b}: {r.stdout}{r.stderr}")
    if l == "blood": shutil.rmtree(d)
    return t
def run(l, b):
    e = dict(env, FANG_HUGE="0") if l == "fang-4k" else env
    r = subprocess.run([f"{out}/launch", f"{out}/got", f"{out}/{l.split('-')[0]}-{b}"], env=e, capture_output=True, text=True)
    if r.returncode: sys.exit(f"{l} {b}: ended with {r.returncode} {r.stderr}")
    if open(f"{out}/got", "rb").read() != open(f"{here}/expect/{b}.txt", "rb").read(): sys.exit(f"{l} {b}: wrong output")
    return [float(x) for x in r.stdout.split()]
def lines(l, b): return sum(1 for s in open(source(l, b)) if s.strip() and not re.match(r"\s*//", s))
def table(res):
    for what, title, form in [("wall", "wall time, s", "{:.3f}"), ("cpu", "user+system time, s", "{:.3f}"), ("mb", "peak memory, MB", "{:.1f}"), ("build", "optimized build, s", "{:.2f}"), ("lines", "lines without blank ones and comments", "{}")]:
        have = [b for b in names if what in res.get(b, {})]
        if not have: continue
        ls = [l for l in cols if any(l in res[b][what] for b in have)]
        print(f"\n| {title} | " + " | ".join(ls) + " |\n|---|" + "---:|" * len(ls))
        for b in have: print(f"| {b} | " + " | ".join(form.format(res[b][what][l]) if l in res[b][what] else "" for l in ls) + " |")
mode = sys.argv[1]; rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 7
pick = sys.argv[3].split(",") if len(sys.argv) > 3 else names
path = f"{here}/results.json"; res = json.load(open(path)) if os.path.exists(path) else {}
if mode == "run":
    subprocess.run(["clang", "-O2", f"{here}/launch.c", "-o", f"{out}/launch"], check=True)
    for b in pick:
        ls = [l for l in cols if has(l.split("-")[0], b)]; best = {}
        for l in ls:
            if "-" not in l: build(l, b)
        for n in range(rounds):
            for l in ls[n % len(ls):] + ls[:n % len(ls)]:
                r = run(l, b); best[l] = [min(a, c) for a, c in zip(best.get(l, r), r)]
        for i, what in enumerate(["wall", "cpu", "mb"]): res.setdefault(b, {})[what] = {l: best[l][i] for l in ls}
        for l in ls:
            if "-" not in l: os.remove(f"{out}/{l}-{b}")
        print(f"{b:9}" + "".join(f"{l} {best[l][0]:.3f}s {best[l][1]:.3f}s {best[l][2]:.1f}MB   " for l in ls), flush=True)
if mode == "build":
    for b in pick:
        ls = [l for l in ends if has(l, b)]; best = {}
        for n in range(rounds):
            for l in ls[n % len(ls):] + ls[:n % len(ls)]: best[l] = min(best.get(l, 9e9), build(l, b))
        for l in ls: os.remove(f"{out}/{l}-{b}")
        res.setdefault(b, {})["build"] = best; print(f"{b:9}" + "".join(f"{l} {best[l]:.2f}s   " for l in ls), flush=True)
if mode == "lines":
    for b in pick: res.setdefault(b, {})["lines"] = {l: lines(l, b) for l in ends if has(l, b)}
if mode == "table": table(res)
else: json.dump(res, open(path, "w"), indent=1)
