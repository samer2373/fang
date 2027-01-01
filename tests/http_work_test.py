#!/usr/bin/env python3
"""Work beside the server, and requests that fail. usage: http_work_test.py FANG --dev|--release [ALLOW]"""
import atexit, http.client, os, signal, socket, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; lock = len(sys.argv) > 3
here = os.path.dirname(os.path.abspath(__file__)); win = os.name == "nt"; linger = b"\1\0\0\0" if win else b"\1\0\0\0\0\0\0\0"
exe = f"{tempfile.gettempdir()}/fang-work-{os.getpid()}{'.exe' if win else ''}"
src = f"{here}/http_work.fang"
if lock: # what it is not allowed to do must not be in it
    t = open(src, encoding="utf-8").read(); src = f"{tempfile.mkdtemp()}/http_work.fang"; a, b = t.index('        "/net" =>'), t.index('        "/inside" =>'); open(src, "w", encoding="utf-8").write(t[:a] + t[b:])
r = subprocess.run([fang, "build", mode, src, "-o", exe], capture_output=True, text=True)
if r.returncode: print(r.stdout + r.stderr); sys.exit(1)
atexit.register(lambda: os.path.exists(exe) and os.unlink(exe))
err = tempfile.TemporaryFile()
srv = subprocess.Popen([fang, "run", mode, "--allow", sys.argv[3], src] if lock else [exe], stdout=subprocess.PIPE, stderr=err, text=True)
atexit.register(srv.kill)
_, port, pid = srv.stdout.readline().split(); port = int(port); done = 0
def errors(): err.seek(0); return err.read().decode(errors="replace")
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info, "\n", errors()[-900:], flush=True); srv.kill(); os._exit(1)
    done += 1
def get(p, body=None, wait=20):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=wait)
    try: c.request("POST" if body is not None else "GET", p, body); r = c.getresponse(); d = r.read(); c.close(); return r.status, d
    except Exception as e: return 0, f"{p} after {done} checks: {e!r}".encode()
def raw(data):
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(20); s.sendall(data); return s
def rest(s):
    out = b""
    while True:
        try: b = s.recv(65536)
        except ConnectionResetError: break
        if not b: break
        out += b
    return out
pool = ThreadPoolExecutor(150)
want = f'café "x" 11 {5/3} true café "x" 11 {5/3}'.encode()
s, d = get("/two?n=5"); ok("three pieces of work", s == 200 and d == want, d)
ok("many at once", all(x == (200, want) for x in pool.map(lambda i: get("/two?n=5"), range(100))))
for n in (0, 1, 255, 65535, 65536, 3000000):
    s, d = get(f"/bytes?n={n}"); ok("bytes", s == 200 and d == bytes((i * 7 + i // 256) & 255 for i in range(n)), (n, len(d)))
s, d = get("/again"); ok("back again", d == b"1 false 1", d); s, d = get("/again"); ok("counted once", d.endswith(b" 2"), d)
b = os.urandom(300000); ok("body kept for the second turn", get("/echo", b) == (200, b))
ok("an answer given all the same", get("/fast")[0] == 200)
t = time.time(); slow = [pool.submit(get, "/sleep?n=1000") for _ in range(40)]; time.sleep(.2)
a = time.time(); ok("fast meanwhile", get("/fast")[0] == 200); quick = time.time() - a
ok("nobody waits", quick < .5, quick); ok("each in a copy", all(x.result() == (200, b"true") for x in slow))
ok("side by side", time.time() - t < 6, time.time() - t)
# several requests in one go on one connection keep their order
m = b"GET /%s HTTP/1.1\r\nHost: x\r\n%s\r\n"
o = rest(raw(m % (b"two?n=5", b"") + m % (b"fast", b"") + m % (b"two?n=5", b"") + m % (b"bytes?n=3", b"Connection: close\r\n")))
ok("in order", o.count(b"HTTP/1.1 200") == 4 and o.count(want) == 2 and o.index(want) < o.index(b"fast ") < o.rindex(want) and o.endswith(bytes([0, 7, 14])), o)
h = b"POST /echo HTTP/1.1\r\nHost: x\r\nConnection: close\r\nExpect: 100-continue\r\n"
s = raw(h + b"Content-Length: 3\r\n\r\n"); ok("continue", s.recv(100).startswith(b"HTTP/1.1 100")); s.sendall(b"abc"); o = rest(s); ok("once", o.count(b" 100 ") == 0 and o.endswith(b"abc"), o)
# failures in the work harm nobody else
s, d = get("/worktrap?n=3"); ok("trap in the work", s == 500, d); ok("it says where", "index 3 out of bounds" in errors())
ok("same turn count", int(get("/fast")[1].split()[1]) > 100)
s, d = get("/store"); ok("store in the work", s == 500 and "store cannot be changed inside `work`" in errors(), d)
s, d = get("/inside"); ok("answer in the work", s == 500 and "cannot be answered inside `work`" in errors(), d)
# clients that leave
gone = [raw(m % (b"sleep?n=700", b"")) for _ in range(30)]; time.sleep(.2)
for g in gone: g.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger); g.close()
ok("after clients left", get("/two?n=5") == (200, want))
half = raw(m % (b"sleep?n=300", b"")); half.shutdown(socket.SHUT_WR); ok("client done sending", b"true" in rest(half))
# a queue, and a time limit
get("/limit?n=2"); t = time.time(); q = [pool.submit(get, "/sleep?n=300") for _ in range(8)]
time.sleep(.1); g = raw(m % (b"sleep?n=300", b"")); g2 = raw(m % (b"sleep?n=300", b"Connection: close\r\n")); time.sleep(.1); g.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger); g.close()
ok("queue", all(x.result() == (200, b"true") for x in q) and time.time() - t > 1.1, time.time() - t); ok("end of the queue", b"true" in rest(g2))
s, d = get("/sleep?n=5000"); ok("too long", s == 504 and "took more than 1 seconds" in errors(), (s, d))
ok("still there", get("/two?n=5") == (200, want))
if sys.platform == "linux" and not lock:
    time.sleep(.3); kids = subprocess.run(["ps", "--ppid", pid, "-o", "stat="], capture_output=True, text=True).stdout.split(); ok("nothing left behind", kids == [], kids)
    fds = len(os.listdir(f"/proc/{pid}/fd")); ok("files closed", fds < 12, os.listdir(f"/proc/{pid}/fd"))
# what a copy cannot do on Windows is done in the server
if not lock: s, d = get("/net"); ok("network in the work", (s, d) == (200, b"connected"), (s, d)); ok("program in the work", get("/program") == (200, b"a program"))
# a trap in a handler: 500, and the program starts again in the same process (on Windows in a new one, which the first one waits for)
if not lock:
    for i, p in enumerate(["/trap?n=3", "/half?n=7", "/par?n=1", "/both", "/deep?n=1", "/deep?n=2", "/trap?n=9"]):
        s, d = get(p); ok("trap", s == 500, (p, s, d)); s, d = get("/fast"); ok("started again", s == 200 and int(d.split()[1]) < 5, d)
        l = srv.stdout.readline().split(); ok("same process, same port", l == ["port", str(port), l[2] if win else pid], l)
    ok("log", "fang: `GET /half?...` was answered with 500" in errors() and "n=7" not in errors() and "X-Secret" not in errors())
    get("/sleep?n=1"); slow = pool.submit(lambda: rest(raw(m % (b"sleep?n=3000", b"")))); time.sleep(.2); get("/trap?n=3"); slow.result()
    threading.Thread(target=srv.stdout.read, daemon=True).start()          # every start prints a line: a full pipe would stop the server
    # nobody is turned away meanwhile: connections made during the restart are served
    bad = 0; stop = time.time() + 1.5
    def hit(i):
        n = 0
        while time.time() < stop:
            try: s = socket.create_connection(("127.0.0.1", port), timeout=10); s.close()
            except ConnectionRefusedError: n += 1
            except ConnectionResetError: pass   # over_tls.py: the keys were being agreed on at that moment
            time.sleep(.003)            # thousands of connections a second use up the ports of some systems
        return n
    hits = [pool.submit(hit, i) for i in range(4)]
    while time.time() < stop: get("/trap?n=3")
    ok("never refused", sum(x.result() for x in hits) == 0)
    if sys.platform == "linux": time.sleep(.1); ok("files after restarts", len(os.listdir(f"/proc/{pid}/fd")) < 12, os.listdir(f"/proc/{pid}/fd"))
    r = get("/two?n=5"); ok("work after a restart", r == (200, want), r); ok("alive", srv.poll() is None)
else:
    s, d = get("/trap?n=3"); ok("trap", s == 500, d); ok("ends", srv.wait(10) == 101, srv.returncode)
print(done, "checks passed", flush=True); srv.kill(); os.path.exists(exe) and not win and os.unlink(exe); os._exit(0)
