#!/usr/bin/env python3
"""SHA-256, HMAC and PBKDF2 against Python: every length from 0 to 300 and some longer ones, on both backends and, where there is clang,
in an optimized program that may not use the processor's own instructions.
usage: sha_test.py FANG"""
import hashlib, hmac, os, random, shutil, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); r = random.Random(5); tmp = tempfile.mkdtemp(prefix="fang-sha-"); bad = []
SOURCE = '''use "std/crypto"
fn main() {
    let text = read_stdin()
    var at = 0
    var ends: List<i64> = []
    for n in 0..301 { ends.push(n) }
    for n in [447, 448, 511, 512, 513, 1000, 4096, 65536, 99999] { ends.push(n) }
    for n in ends {
        // (from places that are no multiple of 8 or 16, too)
        let s = text[at..at + n]
        at = (at + 7) % 1000
        print("{hex(sha256(s))} {hex(hmac_sha256(s, text[..n / 2]))}")
    }
    for n in [0, 1, 63, 64, 65, 200] { print(hex(pbkdf2(text[..n], text[n..n + 9], n + 1))) }
}
'''
data = bytes(r.randrange(1, 128) for _ in range(101000)); want = []; at = 0
for n in [*range(301), 447, 448, 511, 512, 513, 1000, 4096, 65536, 99999]:
    s = data[at:at + n]; at = (at + 7) % 1000
    want.append(hashlib.sha256(s).hexdigest() + " " + hmac.new(s, data[:n // 2], "sha256").hexdigest())
for n in (0, 1, 63, 64, 65, 200): want.append(hashlib.pbkdf2_hmac("sha256", data[:n], data[n:n + 9], n + 1).hex())
open(f"{tmp}/p.fang", "w").write(SOURCE)
def see(how):
    q = subprocess.run([f"{tmp}/p"], input=data, capture_output=True, timeout=120); got = q.stdout.decode().split("\n")[:-1]
    if q.returncode or got != want: bad.append(f"{how}: exit {q.returncode}, first difference in line {next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), len(got))} {q.stderr.decode()[-300:]}")
for m in ("--dev", "--release"):
    b = subprocess.run([fang, "build", "--quiet", m, f"{tmp}/p.fang", "-o", f"{tmp}/p"], capture_output=True, text=True)
    if b.returncode: bad.append(f"{m}: {b.stdout}{b.stderr}")
    else: see(m)
if sys.platform == "linux" and shutil.which("clang"):
    c = subprocess.run([fang, "emit-c", "--generic", f"{tmp}/p.fang"], capture_output=True, text=True).stdout
    ask = "k = rt_sha_asked() + 1;"
    if ask not in c: bad.append("the C text does not ask what the processor can do")
    open(f"{tmp}/p.c", "w").write(c.replace(ask, "k = 1;"))
    b = subprocess.run(["clang", "-O2", "-std=gnu11", "-w", "-fwrapv", "-fno-strict-aliasing", "-fno-stack-protector", "-nostdlib", "-static", f"{tmp}/p.c", "-o", f"{tmp}/p"], capture_output=True, text=True)
    if b.returncode: bad.append("without the processor's instructions: " + b.stderr[-500:])
    else: see("without the processor's instructions")
if bad: print("\n".join(bad)); print("kept:", tmp); sys.exit(1)
shutil.rmtree(tmp); print("SHA-256, HMAC and PBKDF2 do what Python does")
