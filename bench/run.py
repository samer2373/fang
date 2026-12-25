#!/usr/bin/env python3
"""Builds and times every benchmark in every language. Runs are interleaved, so background load hits
all languages alike; the best run counts. Outputs are compared.
usage: run.py run|compile ROUNDS [name,name...]      toolchains: $ODIN, $BLOOD (paths), rustc, clang"""
import subprocess, time, sys, os, json, tempfile, shutil
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
odin, blood = os.environ.get("ODIN", "odin"), os.environ.get("BLOOD", "blood")
out = os.environ.get("BENCH_OUT", os.path.join(tempfile.gettempdir(), "fang-bench")); os.makedirs(out, exist_ok=True)
names = "fib nbody spectral mandel matmul sieve trees hashmap sort dot spectral_par mandel_par matmul_par dot_par".split()
langs = ["fang", "rust", "odin", "blood", "c"]
# "fang-4k" is the same Fang program with its huge-page request turned off; the other languages never ask for them.
cols = ["fang", "fang-4k", "rust", "odin", "blood", "c"]
env = dict(os.environ, BLOOD_CC="clang", TMPDIR=out)
def exe(l, b): return f"{out}/{l}-{b}"
def cmd(l, b, dev=False):
    x = exe(l, b) + ("-dev" if dev else ""); src = f"{here}/{l}/{b}."
    if l == "fang": return [f"{root}/fang", "build", "--dev" if dev else "--release", src + "fang", "-o", x], here
    if l == "rust": return ["rustc", "--edition", "2024"] + ([] if dev else ["-C", "opt-level=3", "-C", "target-cpu=native", "-C", "lto=fat", "-C", "codegen-units=1", "-C", "panic=abort"]) + [src + "rs", "-o", x], here
    if l == "odin": return [odin, "build", src + "odin", "-file"] + (["-o:none"] if dev else ["-o:speed", "-microarch:native"]) + ["-out:" + x], here
    if l == "c": return ["clang"] + (["-O0"] if dev else ["-O3", "-march=native", "-ffp-contract=on"]) + [src + "c", "-lpthread", "-lm", "-o", x], here
    d = x + "-src"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.copy(src + "blood", d)
    open(d + "/package.blood", "w").write('Package { name: "bench" }\n')
    return [blood, "build", "main"] + ([] if dev else ["--release"]) + ["-o", x], d
def build(l, b, dev=False):
    c, d = cmd(l, b, dev); t = time.perf_counter()
    r = subprocess.run(c, cwd=d, env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(f"{l} {b}: {r.stdout}{r.stderr}")
    return time.perf_counter() - t
mode, rounds = sys.argv[1], int(sys.argv[2])
if len(sys.argv) > 3: names = sys.argv[3].split(",")
res = {}
if mode == "compile": cols = langs
print(f"{'':13}" + "".join(f"{l:>9}" for l in cols))
if mode == "run":
    for b in names:
        for l in langs:
            if not os.environ.get("NOBUILD"): build(l, b)
    for b in names:
        best = {}; outs = {}
        for _ in range(rounds):
            for l in cols:
                e = dict(os.environ, FANG_HUGE="0") if l == "fang-4k" else None
                t = time.perf_counter(); r = subprocess.run([exe(l.split("-")[0], b)], capture_output=True, check=True, env=e); t = time.perf_counter() - t
                best[l] = min(best.get(l, 9e9), t); outs[l] = r.stdout
        same = len(set(outs.values())) == 1
        res[b] = best; print(f"{b:13}" + "".join(f"{best[l]:9.3f}" for l in cols) + ("" if same else "   outputs differ: " + repr(outs)), flush=True)
else:
    for b in names:
        best = {}
        for _ in range(rounds):
            for l in langs: best[l] = min(best.get(l, 9e9), build(l, b, dev=True))
        res[b] = best; print(f"{b:13}" + "".join(f"{best[l]*1000:7.1f}ms" for l in langs), flush=True)
json.dump(res, open(f"{here}/results-{mode}{os.environ.get('TAG', '')}.json", "w"), indent=1)
