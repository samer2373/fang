#!/usr/bin/env python3
"""WebSockets, spoken by hand. usage: http_live_test.py FANG --dev|--release [ALLOW]"""
import atexit, faulthandler, os, random, socket, struct, subprocess, sys, tempfile, threading, time
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; lock = len(sys.argv) > 3
here = os.path.dirname(os.path.abspath(__file__)); err = tempfile.TemporaryFile(); done = 0
srv = subprocess.Popen([fang, "run", mode, *(["--allow", sys.argv[3]] if lock else []), f"{here}/http_live.fang"], stdout=subprocess.PIPE, stderr=err, text=True)
_, port, pid = srv.stdout.readline().split(); port = int(port)
def stop():
    try: os.kill(int(pid), 9)
    except OSError: pass
    srv.kill()
atexit.register(stop)
def broke(kind, e, tb): sys.__excepthook__(kind, e, tb); print(f"after {done} checks", errors()[-900:])
sys.excepthook = broke
faulthandler.dump_traceback_later(90, exit=True)
def errors(): err.seek(0); return err.read().decode(errors="replace")
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info, "\n", errors()[-900:], flush=True); stop(); os._exit(1)
    done += 1
def http(path, extra=""):
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(20)
    s.sendall(f"GET {path} HTTP/1.1\r\nHost: x.org:80\r\nConnection: close\r\n{extra}\r\n".encode()); out = b""
    while b := s.recv(65536): out += b
    return out.decode()
from ws import KEY, code, frame
import ws
def WS(*a, **k): return ws.WS(port, *a, **k)
# the handshake
w = WS("/echo"); ok("handshake", w.head.startswith(b"HTTP/1.1 101 ") and b"Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=" in w.head, w.head)
ok("ordinary request", http("/echo").startswith("HTTP/1.1 426 ")); ok("others still served", http("/x").endswith("plain"))
ok("another site", http("/echo", KEY + "Origin: https://evil.org\r\n").startswith("HTTP/1.1 403 ")); ok("this site", b" 101 " in WS("/echo", "Origin: http://X.org:80\r\n").head)
ok("behind a proxy", b" 101 " in WS("/echo", "Origin: https://a.org\r\nX-Forwarded-Host: a.org\r\n").head)
a = WS("/any", "Origin: https://evil.org\r\n"); ok("any site, sent at once", b" 101 " in a.head and a.frame() == (0x81, b"hello"))
ok("wrong version", http("/echo", KEY.replace("13", "8")).startswith("HTTP/1.1 426 "))
# messages of every length, both kinds
for n in [0, 1, 2, 3, 7, 8, 9, 125, 126, 127, 1000, 65535, 65536, 65537, 3000000]:
    t = "".join(random.choice("abc é✓😀") for _ in range(n)).encode()[:n].decode(errors="ignore")
    w.send(t); ok("text", w.frame() == (0x81, t.encode()), n); d = os.urandom(n); w.send(d, 2); ok("bytes", w.frame() == (0x82, d), n)
# in pieces, with a question for a sign of life in between; many in one go; one byte at a time
w.s.sendall(frame("one ", last=False) + frame("hi", 9) + frame("two ", 0, False) + frame("", 0, False) + frame("three", 0))
ok("pong", w.frame() == (0x8A, b"hi")); ok("pieces", w.frame() == (0x81, b"one two three")); w.send("x", 10)
w.s.sendall(b"".join(frame(str(i)) for i in range(20000))); ok("many", all(w.frame() == (0x81, str(i).encode()) for i in range(20000)))
for b in frame("slowly", last=False) + frame(" but whole", 0): w.s.sendall(bytes([b])); time.sleep(.002)
ok("byte by byte", w.frame() == (0x81, b"slowly but whole")); f = WS("/echo", first=frame("first")); ok("sent with the request", f.frame() == (0x81, b"first"))
split = "é✓".encode(); w.s.sendall(frame(split[:1], last=False) + frame(split[1:], 0)); ok("a character in two pieces", w.frame() == (0x81, split))
# what must be refused
def bad(what, data, want): x = WS("/echo"); x.s.sendall(data); f = x.frame(); ok(what, code(f) == want and x.end(), f)
bad("not masked", frame("a", masked=False), 1002); bad("extension", frame("a", extra=0x40), 1002); bad("unknown kind", frame("a", 3), 1002)
bad("nothing to go on with", frame("a", 0), 1002); bad("new one in between", frame("a", last=False) + frame("b"), 1002)
bad("ping in pieces", frame("a", 9, False), 1002); bad("long ping", frame("a" * 126, 9), 1002); bad("broken text", frame(b"\xc3("), 1007)
bad("too long", frame(b"")[:1] + b"\xff" + struct.pack(">Q", 1 << 62) + b"mask", 1009); bad("negative length", frame(b"")[:1] + b"\xff" + b"\xff" * 8 + b"mask", 1009)
x = WS("/echo"); x.s.sendall(b"".join(frame("a" * 1000000, 1 if i == 0 else 0, False) for i in range(12))); ok("too long in pieces", code(x.frame()) == 1009)
# many that never finish their message must not fill the memory: some are sent away, short messages and new long ones still get through
part = [frame("a" * 1000000, 1 if i == 0 else 0, False) for i in range(5)]; many = [WS("/echo") for i in range(50)]
for x in many:
    try:
        for m in part: x.s.sendall(m)
    except OSError: pass                 # sent away already
x = WS("/echo"); x.send("short"); ok("short ones get through", x.frame() == (0x81, b"short"))
if os.path.exists(f"/proc/{pid}/status"): held = int(next(l for l in open(f"/proc/{pid}/status") if l.startswith("VmRSS")).split()[1]) // 1024; ok("unfinished messages", held < 230, held)
for q in many: q.s.close()
time.sleep(.3); x.s.sendall(part[0] + part[1] + frame("!", 0)); ok("room again", x.frame() == (0x81, b"a" * 2000000 + b"!"))
# the end, from both sides, told once
before = int(http("/closed").split()[-1]); w.send(struct.pack(">H", 1000) + b"done", 8); ok("goodbye", w.frame() == (0x88, struct.pack(">H", 1000)) and w.end())
f.s.close(); time.sleep(.2); ok("told", int(http("/closed").split()[-1]) == before + 2, before)
x = WS("/bye"); x.send("a"); ok("closed by the server", x.frame() == (0x81, b"bye") and code(x.frame()) == 1000 and x.end())
# a room
p = [WS(f"/ro%20om?n={i}", f"Cookie: c={i}\r\n") for i in range(200)]
for i, q in enumerate(p): q.send(f"name p{i}")
time.sleep(.2); p[7].send("hello ✓"); ok("everyone hears it", all(q.frame() == (0x81, "p7: hello ✓".encode()) for q in p))
p[3].s.close(); ok("who left", all(q.frame() == (0x81, b"p3 left 3 3 199") for q in p if q is not p[3]))
o = WS("/odd"); ok("kept for later", http("/kept").endswith("1 true")); ok("late", o.frame() == (0x81, b"late")); o.s.close(); time.sleep(.2); ok("gone", http("/kept").endswith("1 false"))
# work, and a slow one that does not hold up the others
x = WS("/work"); y = WS("/work"); t = time.time(); x.send("500"); time.sleep(.05); y.send("1"); y.send("2"); x.send("3")
ok("work", y.frame() == (0x81, b"2 true") and y.frame()[1].startswith(b"4 ")); quick = time.time() - t
ok("beside", quick < .45, quick); ok("in order", x.frame()[1].startswith(b"1000 ") and x.frame()[1].startswith(b"6 "))
x.send("7"); ok("work that fails", code(x.frame()) == 1011 and x.end()); ok("said", "seven" in errors())
z = WS("/work"); z.send("300"); time.sleep(.1); z.s.close(); ok("left during work", http("/x").endswith("plain"))
# one that does not read is dropped and does not hold up the others
z = WS("/flood"); z.send("go"); t = time.time(); ok("the others go on", http("/x").endswith("plain") and time.time() - t < 5)
got = 0
try:
    while d := z.s.recv(1 << 20): got += len(d)
except ConnectionResetError: pass
ok("dropped", got < 60000000, got)
# a request cannot pose as a message
def plain(data):
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(20); s.sendall(data); out = b""
    while b := s.recv(65536): out += b
    return out
for m in (b"MESSAGE", b"BYTES", b"CLOSE"): ok("not a message", plain(m + b" /echo HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n").startswith(b"HTTP/1.1 501 "))
# handshakes that are none
def shake(head): return plain(("GET /echo HTTP/1.1\r\nHost: x\r\n" + head + "\r\n").encode()).split()[1]
for h in ("Connection: close\r\n" + KEY, "Connection: close, Upgrade\r\n" + KEY.replace("dGhl", "!!!!")): ok("no handshake", shake(h) == b"426", h)
ok("nor in HTTP/1.0", plain(("GET /echo HTTP/1.0\r\nConnection: Upgrade\r\n" + KEY + "\r\n").encode()).split()[1] == b"426")
ok("too many headers", shake("Connection: close, Upgrade\r\n" + KEY + "".join(f"X-{i}: {'a' * 300}\r\n" for i in range(100))) == b"431")
for body, want in ((b"\3", 1002), (struct.pack(">H", 1005), 1002), (struct.pack(">H", 1000) + b"\xff", 1007), (struct.pack(">H", 3000) + b"ok", 3000)): bad("goodbye", frame(body, 8), want)
# much on the way while work goes on
x = WS("/bigwork"); x.send("a"); time.sleep(.3); ok("sent beside work", len(x.frame()[1]) == 8000000 and x.frame() == (0x81, b"5"))
x = WS("/work"); x.send("300"); time.sleep(.1); ok("pushed", http("/push?to=/work&n=8000000").split()[-1].isdigit()); ok("sent during work", {len(x.frame()[1]), len(x.frame()[1])} == {8000000, 8})
# several connections with more than one message each: nobody is forgotten
q = [WS("/work") for _ in range(6)]
for x in q: x.s.sendall(frame("30") + frame("31") + frame("32"))
ok("all in line", all([x.frame()[1][:2] for _ in range(3)] == [b"60", b"62", b"64"] for x in q))
# one that never stops does not keep the others waiting, and leaves nothing behind
def flood(w, data):
    try:
        while going: w.s.sendall(data)
    except OSError: pass
for data in (frame("") * 5000, frame("p" * 125, 10) * 500):
    going = True; w = WS("/quiet"); th = threading.Thread(target=flood, args=(w, data), daemon=True); th.start(); time.sleep(.2); t = time.time()
    for _ in range(5): http("/x")
    quick = time.time() - t; going = False; w.s.close(); th.join(10); ok("a flood", quick < 2.5, quick)
# a reader that is behind, but never by much
x = WS("/quiet"); x.s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536); behind = 0
for i in range(40): http("/push?to=/quiet&n=1000000"); behind += 1; ok("keeps up", behind < 8 or (behind := behind - 1) and len(x.frame()[1]) == 1000000, i)
x.s.close()
before = int(http("/closed").split()[-1]); x = WS("/last"); x.s.close(); time.sleep(.2); ok("work at the end", int(http("/closed").split()[-1]) == before + 100)
# damaged input must never stop the server
rnd = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 5)
for i in range(300):
    x = WS("/echo"); d = bytearray(b"".join(frame(os.urandom(rnd.choice([0, 3, 130])), rnd.choice([0, 1, 2, 8, 9, 10]), rnd.random() < .7) for _ in range(rnd.randint(1, 6))))
    for _ in range(rnd.randint(0, 3)): d[rnd.randrange(len(d))] = rnd.randrange(256)
    x.s.sendall(d[:rnd.randint(1, len(d))]); x.s.close()
ok("still there", http("/x").endswith("plain") and srv.poll() is None)
# a trap ends all of them, and the server starts again
if not lock:
    e = WS("/echo"); x = WS("/reply"); x.send("a"); f = x.frame(); ok("a message has no answer", code(f) == 1011, f); ok("all ended", e.end())
    ok("started again", http("/closed").endswith("\r\n\r\n0")); ok("says why", "has no answer" in errors() and "a message to /reply failed" in errors())
    # also when it had answered already; numbers do not come twice
    first = int(WS("/id").frame()[1]); ok("answered, then failed", http("/replytrap").endswith("ok")); x = WS("/closetrap"); x.s.close(); time.sleep(.3)
    ok("goes on", http("/x").endswith("plain") and "after it" in errors() and "at the end" in errors()); second = int(WS("/id").frame()[1]); ok("new numbers", second >> 16 > first >> 16, (first, second))
print(f"{done} checks passed")
