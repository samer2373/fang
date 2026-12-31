#!/usr/bin/env python3
"""Damaged pictures, archives, JSON, expressions, tables, dates, keys, messages, fonts and files of stores, on both backends: nothing may stop
the program or take seconds. usage: storm.py FANG [SECONDS] [SEED]"""
import os, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); seconds = sys.argv[2] if len(sys.argv) > 2 else "5"; seed = sys.argv[3] if len(sys.argv) > 3 else "1"
here = os.path.dirname(os.path.abspath(__file__)); bad = 0
def go(*a):
    global bad
    r = subprocess.run(a, capture_output=True, text=True, errors="replace", timeout=int(seconds) * 20 + 120)
    print(mode, (r.stdout + r.stderr).strip()[-2000:]); bad += r.returncode != 0 or "slow:" in r.stdout
with tempfile.TemporaryDirectory(prefix="fang-storm-") as d:
    for mode in ("--dev", "--release"):
        for x in ("storm", "storm_files"): subprocess.run([fang, "build", mode, f"{here}/{x}.fang", "-o", f"{d}/{x}"], check=True, stdout=subprocess.DEVNULL)
        go(f"{d}/storm", seconds, seed)
        if os.path.exists(f"{d}/s"): os.unlink(f"{d}/s")
        go(f"{d}/storm_files", str(int(seconds) * 60), seed, d, f"{here}/../std/fonts/sans.ttf", f"{here}/../std/fonts/mono.ttf")
sys.exit(bad > 0)
