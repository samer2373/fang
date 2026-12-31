#!/usr/bin/env python3
"""Does everything that an older compiler accepts still compile, and do its tests still pass?
Takes the programs in tests, examples and bench of an older version from git.
usage: compat.py NEW_FANG OLD_FANG TAG_OR_COMMIT"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
new, old, tag = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); tmp = tempfile.mkdtemp(prefix="fang-compat-")
tar = subprocess.run(["git", "-C", root, "archive", tag, "tests", "examples", "bench"], capture_output=True, check=True).stdout
subprocess.run(["tar", "x", "-C", tmp], input=tar, check=True)
files = sorted(os.path.relpath(os.path.join(d, f), tmp) for d, _, fs in os.walk(tmp) for f in fs if f.endswith(".fang"))
env = {**os.environ, "DISPLAY": "", "FANG_THREADS": "2"}
def run(*a):
    try: q = subprocess.run(a, cwd=tmp, env=env, capture_output=True, text=True, errors="replace", timeout=300)
    except subprocess.TimeoutExpired: return 124, "too long"
    return q.returncode, q.stdout + q.stderr
def one(f):
    if run(old, "check", f)[0]: return "part"                      # a part of a program, or a test that must not compile
    c, out = run(new, "check", f)
    if c: return f"REFUSED {f}\n{out[:600]}"
    if "\ntest " in "\n" + open(os.path.join(tmp, f), errors="replace").read():
        c, out = run(new, "test", f)
        if c and not run(old, "test", f)[0]: return f"FAILS {f}\n{out[-600:]}"
        return "tested"
    return "checked"
with cf.ThreadPoolExecutor(4) as ex: got = list(ex.map(one, files))
bad = [g for g in got if " " in g]
print(*bad, sep="\n") if bad else shutil.rmtree(tmp)
print(f"compat: of {len(files)} files of {tag}, {len(files) - got.count('part')} compiled before; {len(bad)} do not any more or fail; {got.count('tested')} with tests")
sys.exit(bool(bad))
