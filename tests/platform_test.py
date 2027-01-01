#!/usr/bin/env python3
"""Runs Fang's tests on another platform: everything is built here with `--target`, then run by RUNNER.
usage: platform_test.py FANG TARGET WORKDIR [RUNNER...]     RUNNER gets a program and its arguments; none = run directly
WORKDIR must be visible to the runner under the same path."""
import subprocess, sys, os, concurrent.futures as cf
os.environ["FANG_INSIDE"] = "1"        # tls.fang, net.fang and regex_probe.fang look inside the library
fang, target, work, runner = os.path.abspath(sys.argv[1]), sys.argv[2], os.path.abspath(sys.argv[3]), sys.argv[4:]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(work, exist_ok=True); bad = []; n = 0
end = ".exe" if "windows" in target else ".wasm" if target == "wasm" else ""
skip = {"wasm": {"power_files.fang", "extern.fang", "constants_c.fang"}}.get(target, set())
def run(p, *a, **k):
    try: return run_(p, *a, **k)
    except subprocess.TimeoutExpired as e: return subprocess.CompletedProcess(e.cmd, -1, (e.stdout or b"").decode(errors="replace"), "TOO SLOW")
def run_(p, *a, **k): return subprocess.run([*runner, p, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **k)
def build(cmd, src, out, *a):
    if os.path.exists(out): os.remove(out)
    return subprocess.run([fang, cmd, *a, "--generic", "--target", target, src, "-o", out], capture_output=True, text=True, encoding="utf-8")
def one_file(f):
    out = f"{work}/{f[:-5]}{end}"; b = build("test", f"{here}/{f}", out)
    if b.returncode: bad.append(f"{f}: {b.stderr[-600:]}"); return 0
    r = run(out)
    if r.returncode: bad.append(f"{f}: exit {r.returncode}\n{r.stdout[-300:]}{r.stderr[-600:]}")
    return r.stdout.count("ok\033")
def one_trap(a):
    i, part = a; head, body = part.split("\n", 1); src = f"{work}/t{i}.fang"; out = f"{work}/t{i}{end}"; open(src, "w", encoding="utf-8").write(body)
    b = build("build", src, out)
    if b.returncode: bad.append(f"trap {i}: {b.stderr[-600:]}"); return 0
    r = run(out)
    if r.returncode != 101 or head.strip() not in r.stderr: bad.append(f"trap {i}: wanted {head}, got {r.returncode} {r.stdout[-200:]}{r.stderr[-300:]}")
    return 1
with cf.ThreadPoolExecutor(6) as ex:
    n += sum(ex.map(one_file, [f for f in sorted(os.listdir(here)) if f.endswith(".fang") and "\ntest \"" in open(f"{here}/{f}", encoding="utf-8").read() and f not in skip]))
    n += sum(ex.map(one_trap, [(i, c) for i, c in enumerate(open(f"{here}/traps.txt", encoding="utf-8").read().split("### ")[1:]) if target != "wasm" or 'extern "' not in c]))
# parallel totals must be the same digits everywhere
n += 1; out = f"{work}/sums{end}"; build("build", f"{here}/sums.fang", out, "--strict-fp"); want = subprocess.run([fang, "run", "--release", "--strict-fp", f"{here}/sums.fang"], capture_output=True, text=True, encoding="utf-8").stdout
got = run(out).stdout.replace("\r", "")
if got != want: bad.append("sums differ:\n" + "\n".join(f"{a}  |  {b}" for a, b in zip(want.split("\n"), got.split("\n")) if a != b)[:600])
for b in bad: print(b)
print(f"{target}: {n - len(bad)} passed, {len(bad)} failed"); sys.exit(bool(bad))
