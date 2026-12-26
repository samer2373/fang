#!/usr/bin/env python3
"""std/live and `stream` of std/fetch against servers that behave well and badly. usage: live_test.py FANG --dev|--release [ALLOW]"""
import base64, concurrent.futures as cf, hashlib, os, random, socket, ssl, struct, subprocess, sys, tempfile, threading, time
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-live-"); done = 0
exe = f"{tmp}/client" + (".exe" if os.name == "nt" else ""); allow = ["--allow", sys.argv[3]] if len(sys.argv) > 3 else []
subprocess.run([fang, "build", mode, "--quiet", *allow, f"{here}/live_client.fang", "-o", exe], check=True)
parts = dict(p.split("\n", 1) for p in open(f"{here}/certs.txt").read().split("### ")[1:])
for k in ("roots", "ok-server"): open(f"{tmp}/{k}", "w").write(parts[k])
env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()} | {"SSL_CERT_FILE": f"{tmp}/roots"}
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, str(info)[:1500], flush=True); os._exit(1)
    done += 1
def client(what, url):
    r = subprocess.run([exe, what, url], capture_output=True, env=env, timeout=60)
    if r.returncode or r.stderr: ok("no crash", False, (url, r))
    return r.stdout.decode()
def frame(data, kind=1, last=True, extra=0, masked=False):
    if isinstance(data, str): data = data.encode()
    n = len(data); h = bytes([kind | (128 if last else 0) | extra, (n if n < 126 else 126 if n < 65536 else 127) | (128 if masked else 0)]) + (b"" if n < 126 else struct.pack(">H", n) if n < 65536 else struct.pack(">Q", n))
    return h + (b"\0" * 4 if masked else b"") + data
class End:
    def __init__(self, k): self.k = k; self.b = b""
    def need(self, n):
        while len(self.b) < n:
            d = self.k.recv(1 << 20)
            if not d: raise EOFError
            self.b += d
        r, self.b = self.b[:n], self.b[n:]; return r
    def frame(self):
        h = self.need(2); n = h[1] & 127; assert h[1] & 128, "not masked"
        if n == 126: n = struct.unpack(">H", self.need(2))[0]
        elif n == 127: n = struct.unpack(">Q", self.need(8))[0]
        m = self.need(4); d = self.need(n); p = (m * (n // 4 + 1))[:n]
        return h[0], (int.from_bytes(d, "big") ^ int.from_bytes(p, "big")).to_bytes(n, "big")
said = {}; stamps = {}
def answer(k):
    k.setsockopt(6, 1, 1) if not isinstance(k, ssl.SSLSocket) else None; e = End(k); d = b""
    while not d.endswith(b"\r\n\r\n"): d += e.need(1)
    head = d.decode().split("\r\n"); path = head[0].split()[1]; h = dict(l.split(": ", 1) for l in head[1:] if l); say = k.sendall
    sse = b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\n\r\n"
    def chunk(b): say(b"%x\r\n" % len(b) + b + b"\r\n")
    if path == "/events":
        say(sse); chunk(b": hello\r\n\r\ndata: one\n\nda"); chunk(b"ta:two\ndata: 2\ndata\nid: 7\r\n\r\nevent: tick\ndata: {\"a\":1}\n\nevent: nothing\n\nfoo: bar\ndata:  x\n\ndata: lost"); say(b"0\r\n\r\n")
    elif path == "/tokens":
        say(sse)
        for i in range(5): stamps[i] = time.time(); chunk(b"data: t%d\n\n" % i); time.sleep(.2)
        say(b"0\r\n\r\n")
    elif path == "/stops": say(sse); chunk(b"data: a\n\n"); time.sleep(4)
    elif path == "/cut": say(sse); chunk(b"data: a\n\n")
    elif path == "/lines": say(b"HTTP/1.1 200 OK\r\n\r\n" + b"".join(b"%d\n" % i for i in range(200000)) + b"no end")
    elif path == "/length": say(b"HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\nfirst\nsecond\nthird\n!and more")
    elif path == "/long": say(b"HTTP/1.1 200 OK\r\n\r\n"); say(b"x" * 20000000)
    elif path == "/405": say(b"HTTP/1.1 405 No\r\nContent-Length: 3\r\n\r\nno\n")
    if not path.startswith("/ws"): return
    good = base64.b64encode(hashlib.sha1((h["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode(); assert h["X-Who"] == "fang" and len(base64.b64decode(h["Sec-WebSocket-Key"])) == 16
    what = path[4:]; key = {"wrongkey": "AAAA"}.get(what, good)
    if what == "refused": say(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n"); return
    if what == "ordinary": say(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"); return
    say(f"HTTP/1.1 101 Switching\r\nupgrade: WebSocket\r\nConnection: keep-alive, Upgrade\r\nSec-WebSocket-Accept: {key}\r\n{'Sec-WebSocket-Extensions: x' + chr(13) + chr(10) if what == 'extension' else ''}\r\n".encode() + (frame("early") if what == "early" else b""))
    if what == "early": assert e.frame() == (0x81, b"early"); say(frame(struct.pack(">H", 1000), 8)); assert e.frame() == (0x88, b"\x03\xe8")
    elif what == "echo":
        r = random.Random(1)
        for n in [0, 1, 2, 5, 125, 126, 127, 65535, 65536, 1000000]:
            t = "".join(r.choice("ab é✓😀") for _ in range(n)).encode()[:n].decode(errors="ignore"); say(frame(t)); assert e.frame() == (0x81, t.encode()); d = r.randbytes(n); say(frame(d, 2)); assert e.frame() == (0x82, d)
        say(frame("one ", last=False) + frame("hi", 9) + frame("two", 0)); assert e.frame() == (0x8A, b"hi") and e.frame() == (0x81, b"one two"); say(frame("x", 10))
        for b in frame("slowly", last=False) + frame(" but whole", 0): say(bytes([b])); time.sleep(.003)
        assert e.frame() == (0x81, b"slowly but whole"); say(b"".join(frame(str(i)) for i in range(3000))); assert all(e.frame() == (0x81, str(i).encode()) for i in range(3000)); say(frame("bye")); assert e.frame() == (0x88, b"\x03\xe8")
    elif what in ("pings", "trickle"):
        if what == "trickle": say(frame("a", last=False))
        while True: say(frame("p" * 125, 9) * 50 if what == "pings" else frame("", 0, last=False) * 500)   # and it never reads
    elif what == "reason": say(frame(struct.pack(">H", 4001) + "schluß".encode(), 8)); assert e.frame() == (0x88, struct.pack(">H", 4001))
    elif what == "gone": say(frame("a")); e.frame()
    elif what in BAD: say(BAD[what][0]); f = e.frame(); assert f == (0x88, struct.pack(">H", BAD[what][1])), f
    said[path] = said.get(path, 0) + 1
BAD = {"masked": (frame("a", masked=True), 1002), "rsv": (frame("a", extra=64), 1002), "kind": (frame("a", 3), 1002), "loose": (frame("a", 0), 1002), "between": (frame("a", last=False) + frame("b"), 1002), "pieces": (frame("a", 9, False), 1002),
  "longping": (frame("a" * 126, 9), 1002), "text": (frame(b"\xc3("), 1007), "huge": (b"\x81\x7f" + struct.pack(">Q", 1 << 40), 1009), "negative": (b"\x81\x7f" + b"\xff" * 8, 1002), "many": (b"".join(frame("a" * 1000000, 1 if i == 0 else 0, False) for i in range(18)), 1009)}
bad = []
def told(path):
    # the server's thread may still be reading what the client said last
    for _ in range(300):
        if said.get(path) or bad: break
        time.sleep(.01)
    return said.get(path) and not bad
def serve(tls):
    s = socket.create_server(("127.0.0.1", 0)); c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(f"{tmp}/ok-server")
    def one(k):
        try:
            k.settimeout(20)
            if tls: k = c.wrap_socket(k, server_side=True)
            answer(k)
        except (OSError, EOFError): pass
        except Exception as x: bad.append(repr(x)[:500])
        try:
            k.shutdown(1)
            while k.recv(65536): pass
        except OSError: pass
        k.close()
    def go():
        while True: threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()
    threading.Thread(target=go, daemon=True).start(); return s.getsockname()[1]
def both(base, ws):
    r = client("events", f"{base}/events"); ok("events", r == '200 text/event-stream\nmessage|one|\nmessage|two/2/|7\ntick|{"a":1}|\nmessage| x|\nend []\n', r)
    r = client("events", f"{base}/stops"); ok("nothing more comes", r.endswith("message|a|\nend [no answer in time]\n") or "[the time" in r, r)
    r = client("events", f"{base}/cut"); ok("cut off", "message|a|\nend [" in r and "[]" not in r, r); r = client("events", f"{base}/405"); ok("not that", r.startswith("405 ") and r.endswith("end []\n"), r)
    r = client("lines", f"{base}/lines"); ok("lines", r == f"200001 {sum(len(str(i)) for i in range(200000)) + 6} []\n" or base.startswith("https") and r.startswith("20000"), r); r = client("lines", f"{base}/length"); ok("so many bytes", r == "4 17 []\n", r)
    r = client("mixed", f"{base}/length"); ok("a line, then the rest", r == "first 14 []\n", r); r = client("lines", f"{base}/long"); ok("too long a line", "more than 16 MB" in r, r)
    p = subprocess.Popen([exe, "events", f"{base}/tokens"], stdout=subprocess.PIPE, env=env); p.stdout.readline(); late = []
    for i in range(5): p.stdout.readline(); late.append(time.time() - stamps[i])
    p.wait(); ok("at once", max(late) < .15 + 1 * (os.name == "nt"), late)
    r = client("ws", f"{ws}/ws/echo"); ok("echo", r == "closed 3023\n" and not bad, (r, bad)); r = client("ws", f"{ws}/ws/early"); ok("sent with the answer", r == "over 1 [] false\n" and not bad, (r, bad))
    r = client("ws", f"{ws}/ws/reason"); ok("a reason", r == "over 0 [ended with code 4001: schluß] false\n", r); r = client("ws", f"{ws}/ws/gone"); ok("gone", r.startswith("over 1 [") and "[]" not in r, r)
    for k in ("pings", "trickle"): r = client("wait", f"{ws}/ws/{k}").split(); ok(f"wait and {k}", r[:2] == ["true", "true"] and 400 < int(r[2]) < 4000, r)
    for k in ("refused", "ordinary", "wrongkey", "extension"): r = client("ws", f"{ws}/ws/{k}"); ok(k, r.startswith("no: no WebSocket there"), r)
    for k in BAD: r = client("ws", f"{ws}/ws/{k}"); ok(k, r.startswith("over 0 [") and "[]" not in r and not bad and (k == "many" or told(f"/ws/{k}")), (r, bad))   # with "many" the server is still sending when it is hung up on; said.clear()
both(f"http://localhost:{serve(False)}", f"ws://localhost:{serve(False)}"); both(f"https://localhost:{serve(True)}", f"wss://localhost:{serve(True)}")
ok("not a url", client("ws", "http://x/").startswith("no: the url"))
print(f"{done} checks passed", flush=True); os._exit(0)
