#!/usr/bin/env python3
"""Many who ask for large answers and never read them must not fill the memory; who does read gets all of it. usage: http_unread_test.py FANG --dev|--release"""
import atexit, os, socket, subprocess, sys, tempfile, threading, time
from ws import KEY
here = os.path.dirname(os.path.abspath(__file__)); exe = os.path.join(tempfile.mkdtemp(), "unread"); done = 0
subprocess.run([os.path.abspath(sys.argv[1]), "build", sys.argv[2], "--allow", "net", "--quiet", f"{here}/http_unread.fang", "-o", exe], check=True)
p = subprocess.Popen([exe], stdout=subprocess.PIPE, text=True); atexit.register(p.kill); port = int(p.stdout.readline())
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info); p.kill(); os._exit(1)
    done += 1
def ask(path, more=""):
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536); s.connect(("127.0.0.1", port)); s.settimeout(20)
    s.sendall(f"GET {path} HTTP/1.1\r\nHost: x\r\n{more}\r\n".encode()); return s
reader = ask("/big"); got = []
def read():
    n = 0
    while n < 20000000:
        b = reader.recv(200000)
        if not b: break
        n += len(b); time.sleep(.01)
    got.append(n)
t = threading.Thread(target=read); t.start()
held = [ask("/big") for i in range(40)]; live = [ask("/live", KEY) for i in range(10)]; time.sleep(1.2); held += [ask("/big") for i in range(10)]
s = ask("/"); ok("small ones are answered", s.recv(1000).endswith(b"ok")); t.join(); ok("who reads gets all", got[0] >= 20000000, got)
if os.path.exists(f"/proc/{p.pid}/status"): most = int(next(l for l in open(f"/proc/{p.pid}/status") if l.startswith("VmHWM")).split()[1]) // 1024; ok("memory", most < 300, most)
for s in held + live: s.close()
time.sleep(.3); s = ask("/big"); ok("room again", s.recv(100).startswith(b"HTTP/1.1 200")); ok("still there", p.poll() is None); print(f"ok {done} checks of unread answers")
