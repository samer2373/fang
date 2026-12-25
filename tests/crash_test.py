#!/usr/bin/env python3
"""Kills a program that is writing to a store, again and again. Nothing it called safe may be lost."""
import subprocess, sys, os, time, random, tempfile
fang, rounds = os.path.abspath(sys.argv[1]), int(sys.argv[2]); here = os.path.dirname(os.path.abspath(__file__))
t = tempfile.mkdtemp(prefix="fang-crash-"); r = random.Random(5)
subprocess.run([fang, "build", "--dev", f"{here}/store_crash.fang", "-o", f"{t}/w"], check=True)
last = 0; biggest = 0
for i in range(rounds):
    p = subprocess.Popen([f"{t}/w", f"{t}/db", "write"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(r.uniform(.01, .15)); p.kill(); out, err = p.communicate()
    if err: sys.exit(f"round {i}: {err}")
    said = [int(x) for x in out.split("\n")[:-1]]; last = said[-1] if said else last
    biggest = max(biggest, os.path.getsize(f"{t}/db"))
    if i % 3 == 0:                                        # and tear the end off, as a power cut could
        with open(f"{t}/db", "ab") as f: f.write(os.urandom(r.randint(1, 40)))
    c = subprocess.run([f"{t}/w", f"{t}/db"], capture_output=True, text=True)
    if c.returncode or int(c.stdout) < last: sys.exit(f"round {i}: {last} was safe, found {c.stdout} {c.stderr}")
    last = int(c.stdout)
print(f"ok {rounds} crashes, {last} writes, file at most {biggest // 1024} KB")
