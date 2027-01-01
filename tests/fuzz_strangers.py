#!/usr/bin/env python3
"""Everything that reads data from strangers (JSON, CSV, expressions, dates, zones, PNG, JPEG, gzip, zlib, zip, options, text search, sorting,
numbers) with changed files from tests/strangers, each against a page nobody may touch: both backends, and the generated C with the address and
undefined-behaviour checks of clang, at the same time.        usage: fuzz_strangers.py FANG [SECONDS] [SEED] [KIND]. Linux."""
import os, shutil, subprocess, sys, tempfile
fang, seconds, seed = os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "20", int(sys.argv[3]) if len(sys.argv) > 3 else 1
here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-strangers-"); env = dict(os.environ, FANG_INSIDE="1", TMPDIR=tmp)
# the compiler turns the second check off; the library reads eight bytes at any address, says so, counts on numbers that wrap around, and compares nothing with nothing
open(f"{tmp}/cc", "w").write('#!/bin/bash\na=(); for x in "$@"; do [ "$x" = -fno-sanitize=undefined ] || a+=("$x"); done\n'
    'exec clang "${a[@]}" -fsanitize=address,undefined -fno-sanitize=signed-integer-overflow,pointer-overflow,function,nonnull-attribute -fno-sanitize-recover=all\n'); os.chmod(f"{tmp}/cc", 0o755)
jobs, bad = [], False
for name, how, more in (("dev", ["--dev"], {}), ("release", ["--release"], {}), ("checks", ["--release"], {"FANG_CC": f"{tmp}/cc", "FANG_TRACE": "0"})):
    if more and not shutil.which("clang"): print("checks: no clang"); continue
    jobs.append((name, subprocess.Popen([fang, "build", "--quiet", *how, f"{here}/strangers/probe.fang", "-o", f"{tmp}/{name}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**env, **more})))
for name, p in jobs:
    said = p.communicate()[0]
    if p.returncode: sys.exit(f"{name} was not built:\n{said}")
runs = [(name, seed * 10 + i, subprocess.Popen([f"{tmp}/{name}", f"{here}/strangers", seconds, str(seed * 10 + i), *sys.argv[4:5]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
         env={**env, "ASAN_OPTIONS": "detect_leaks=0:handle_segv=0"})) for i, (name, _) in enumerate(jobs)]
for name, k, p in runs:
    said = p.communicate()[0]; print(f"{name}: {said[:3000]}")
    if p.returncode or "slow:" in said:
        bad = True; kept = [f for f in os.listdir(tmp) if f.startswith(f"last-{k}.")]; last = max(kept, key=lambda f: os.stat(f"{tmp}/{f}").st_mtime_ns)
        print(f"{name}: exit {p.returncode}, seed {k}, at work: {last}\n{open(f'{tmp}/{last}', 'rb').read()[:2000]!r}")
shutil.rmtree(tmp); print("wrong" if bad else "fine"); sys.exit(bad)
