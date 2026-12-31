#!/usr/bin/env python3
"""Many connections that send large bodies and never finish them: the server keeps its memory and still answers others.
usage: crowd_test.py FANG"""
import os, socket, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); work = tempfile.mkdtemp(prefix="fang-crowd-"); exe = f"{work}/server{'.exe' if os.name == 'nt' else ''}"
open(f"{work}/server.fang", "w").write('''use "std/http"
fn main() {
    let srv = must(listen(0))
    print("port {srv.port()}")
    flush()
    while true { if let req = srv.wait(1000) { req.text("{req.body.len}") } }
}
''')
r = subprocess.run([fang, "build", "--dev", f"{work}/server.fang", "-o", exe], capture_output=True, text=True)
if r.returncode: sys.exit(r.stdout + r.stderr)
srv = subprocess.Popen([exe], stdout=subprocess.PIPE, text=True); port = int(srv.stdout.readline().split()[1])
def ask(body, whole=None, wait=5):
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(wait)
    try: s.sendall(b"POST /x HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % (whole or len(body)) + body)
    except OSError: pass
    return s
def answer(s):
    try: return s.recv(4096)
    except OSError: return b""
held = [ask(b"a" * 8000000, 9000000) for _ in range(60)]
small = answer(ask(b"abc")); large = answer(ask(b"a" * 1000000))
used = int([l for l in open(f"/proc/{srv.pid}/status") if l.startswith("VmHWM")][0].split()[1]) // 1024 if os.path.exists("/proc/self/status") else 0
for s in held: s.settimeout(0.01)
refused = sum(b" 503 " in answer(s) for s in held)
for s in held: s.close()
after = answer(ask(b"a" * 1000000)); srv.kill()
good = small.endswith(b"\r\n3") and (b" 503 " in large or large.endswith(b"1000000")) and used < 600 and refused > 5 and after.endswith(b"\r\n1000000")
print(f"crowd: {'ok' if good else 'FAILED'}; {refused} of 60 refused, at most {used} MB, others got {small[-1:]} {large[9:12]} {after[-7:]}")
for f in os.listdir(work): os.unlink(f"{work}/{f}")
os.rmdir(work); sys.exit(not good)
