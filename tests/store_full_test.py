#!/usr/bin/env python3
"""The store on a full disk: a real 3 MB file system, made without being root. Then the same with random kills.
usage: store_full_test.py FANG --dev|--release ROUNDS [SEED]"""
import subprocess, sys, os, time, random, tempfile, shutil
if os.environ.get("FANG_SMALL_DISK") is None:
    if subprocess.run(["unshare", "-Urm", "true"], capture_output=True).returncode: print("skipped: this system does not allow it"); sys.exit(0)
    sys.exit(subprocess.run(["unshare", "-Urm", sys.executable, *sys.argv], env={**os.environ, "FANG_SMALL_DISK": "1"}).returncode)
fang, mode, rounds = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3]); r = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 3)
here = os.path.dirname(os.path.abspath(__file__)); t = tempfile.mkdtemp(prefix="fang-full-"); d = f"{t}/disk"; os.mkdir(d)
subprocess.run(["mount", "-t", "tmpfs", "-o", "size=3m", "x", d], check=True)
try:
    subprocess.run([fang, "build", mode, f"{here}/store_full.fang", "-o", f"{t}/w"], check=True)
    c = subprocess.run([f"{t}/w", "basic", f"{d}/a.db"], capture_output=True, text=True, timeout=100)
    if c.returncode: sys.exit(f"basic: {c.stdout} {c.stderr}")
    os.remove(f"{d}/a.db"); last = full = 0
    for i in range(rounds):
        p = subprocess.Popen([f"{t}/w", "run", f"{d}/b.db", str(r.randrange(1 << 30))], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(r.uniform(.01, .4)); p.kill(); out, err = p.communicate()
        if err: sys.exit(f"round {i}: {err}")
        said = [l.split() for l in out.split("\n")[:-1]]
        if said: last = int(said[-1][0]); full += int(said[-1][1])
        c = subprocess.run([f"{t}/w", "check", f"{d}/b.db"], capture_output=True, text=True)
        if c.returncode or int(c.stdout) < last: shutil.copy(f"{d}/b.db", "/tmp/fang-full-bad.db"); sys.exit(f"round {i}: {last} was saved, found {c.stdout} {c.stderr}")
        last = int(c.stdout)
        for f in os.listdir(d):
            if f.endswith(".lost"): os.remove(f"{d}/{f}")
    if rounds > 5 and not full: sys.exit("the disk was never full")
    print(f"ok {rounds} kills, {last} batches, full {full} times")
finally: subprocess.run(["umount", d]); shutil.rmtree(t, ignore_errors=True)
