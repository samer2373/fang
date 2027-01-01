#!/usr/bin/env python3
"""Drives tests/http_server.fang over real sockets, politely and not."""
import atexit, socket, subprocess, sys, os, time, http.client, random, threading, json
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
import tempfile
exe = f"{tempfile.gettempdir()}/fang-http-{os.getpid()}{'.exe' if os.name == 'nt' else ''}"
r = subprocess.run([fang, "build", mode, f"{here}/http_server.fang", "-o", exe], capture_output=True, text=True)
if r.returncode: print(r.stdout + r.stderr); sys.exit(1)
if len(sys.argv) > 3:                 # inside the kernel's lock
    os.unlink(exe); srv = subprocess.Popen([fang, "run", mode, "--allow", sys.argv[3], f"{here}/http_server.fang"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=here)
else: srv = subprocess.Popen([exe], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=here)
# Windows keeps a running program; macOS stops one whose new file goes away before its first check ends, so remove it after
if sys.platform == "darwin": atexit.register(lambda: os.path.exists(exe) and os.unlink(exe))
elif os.path.exists(exe) and os.name != "nt": os.unlink(exe)
atexit.register(srv.kill)
threading.Timer(20, lambda: started or srv.kill()).start(); started = []
started.append(srv.stdout.readline()); port = int(started[0].split()[1])
done = 0
def ok(what, cond, info=""):
    global done
    if not cond:
        print("FAILED", what, info); srv.kill(); print(srv.communicate()[1][-500:]); sys.exit(1)
    done += 1
def raw(data, wait=5, pieces=None):
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(wait)
    if pieces:
        for i in range(0, len(data), pieces): s.sendall(data[i:i+pieces]); time.sleep(0.0005)
    else: s.sendall(data)
    out = b""
    try:
        while True:
            b = s.recv(65536)
            if not b: break
            out += b
    except socket.timeout: out += b"<TIMEOUT>"
    except ConnectionResetError: out += b"<RESET>"
    s.close(); return out
def req(m, p, body=None, h={}):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request(m, p, body, h); r = c.getresponse(); d = r.read(); c.close(); return r, d
s = socket.create_connection(("127.0.0.1", port)); s.settimeout(5); s.sendall(b"".join(b"GET /echo%d HTTP/1.1\r\nHost: a\r\n\r\n" % i for i in range(9))); s.shutdown(socket.SHUT_WR); out = b""
while b := s.recv(65536): out += b
s.close(); ok("nine requests, then nothing more to say", all(b"/echo%d" % i in out for i in range(9)), out)
H = b"Host: x\r\nConnection: close\r\n"
for p in ("..%5Cbuild.sh", "x%5C..%5C..%5Cbuild.sh"): r, d = req("GET", "/file?p=" + p); ok("backslash leaves the folder", r.status == 404, p)
r, d = req("GET", "/?q=%3Cb%3E+1"); ok("html", r.status == 200 and d == b"<p>&lt;b&gt; 1</p>" and "text/html" in r.headers["content-type"], d)
r, d = req("POST", "/item", '{"id": 7, "name": "caf\\u00e9"}'); ok("post", r.status == 201, d)
r, d = req("GET", "/item?id=7"); ok("get", json.loads(d) == {"id": 7, "name": "café"}, d)
r, d = req("POST", "/item", '{"id": 7}'); ok("bad json", r.status == 400 and b"missing field `name`" in d, d)
r, d = req("GET", "/cookie", h={"Cookie": "a=1; sid=zz"}); ok("cookie", d == b"zz" and "HttpOnly" in r.headers["set-cookie"] and r.headers["x-bad"] is None, r.headers)
r, d = req("GET", "/cookie?v=a%3B%20%C3%A9%25%0Ab"); ok("any text as a cookie", "name=a%3B%20%C3%A9%25%0Ab; Path" in str(r.headers), r.headers)
r, d = req("GET", "/cookie", h={"Cookie": "sid=a%3B%20%C3%A9%25"}); ok("cookie turned back", d == "a; é%".encode(), d)
out = raw(b"GET / HTTP/1.1\nHost: x\n\n"); ok("lines without \\r", out.startswith(b"HTTP/1.1 400"), out)
r, d = req("GET", "/who"); ok("who asks", d == b"127.0.0.1", d)
import zlib
for said, yes in (("gzip", 1), ("br, GZip;q=0.5", 1), ("*", 1), ("gzip;q=0, br", 0), ("gzip; q=0.0", 0), ("br", 0), (None, 0)):
    r, d = req("GET", "/big?n=500", h={"Accept-Encoding": said} if said else {"Accept-Encoding": "identity"}); ok("packed", (r.headers["content-encoding"] == "gzip") == bool(yes) and r.headers["vary"] == "Accept-Encoding" and int(r.headers["content-length"]) == len(d) and (zlib.decompress(d, 31) if yes else d) == b"0123456789" * 500, (said, r.headers))
gz = {"Accept-Encoding": "gzip"}
r, d = req("GET", "/big?n=5", h=gz); ok("too short to pack", r.headers["content-encoding"] is None and d == b"0123456789" * 5)
r, d = req("GET", "/big?n=200000", h=gz); ok("too long to pack", r.headers["content-encoding"] is None and len(d) == 2000000)
r, d = req("GET", "/coded", h=gz); ok("coded before", r.headers["content-encoding"] == "br" and d == b"x" * 5000)
r, d = req("POST", "/echo", "y" * 5000, gz); ok("not text", r.headers["content-encoding"] is None and d == b"y" * 5000)
r, d = req("HEAD", "/big?n=500", h=gz); ok("head of packed", d == b"" and r.headers["content-encoding"] == "gzip" and int(r.headers["content-length"]) < 200)
r, d = req("HEAD", "/big?n=5"); ok("head", d == b"" and r.headers["content-length"] == "50")
r, d = req("GET", "/silent"); 
ok("silent", r.status == 500, d)
r, d = req("GET", "/file?p=/power.fang"); ok("file", r.status == 200 and d == open(f"{here}/power.fang", "rb").read())
for p in ["/../README.md", "/", "/nope", "..", "/x/../../README.md", "/%00"]:
    r, d = req("GET", "/file?p=" + p); ok("file " + p, r.status == 404, d)
r, d = req("GET", "/a%2Fb%20c"); ok("path", d == b"not found: /a/b c", d)
# bodies: exact, in pieces, chunked, big answers
for n in (0, 1, 1000, 65536, 200000):
    b = os.urandom(n); r, d = req("POST", "/echo", b); ok("echo", d == b)
    ch = b"".join(b"%x\r\n" % len(b[i:i+777]) + b[i:i+777] + b"\r\n" for i in range(0, n, 777)) + b"0\r\nT: x\r\n\r\n"
    out = raw(b"POST /echo HTTP/1.1\r\nTransfer-Encoding: chunked\r\n" + H + b"\r\n" + ch); ok("chunked", out.split(b"\r\n\r\n", 1)[1] == b, (n, out[:200]))
b = os.urandom(3000); out = raw(b"POST /echo HTTP/1.1\r\nContent-Length: 3000\r\n" + H + b"\r\n" + b, pieces=97); ok("pieces", out.endswith(b))
out = raw(b"GET /cookie HTTP/1.1\r\n" + H + b"\r\n", pieces=1); ok("bytewise", out.startswith(b"HTTP/1.1 200"))
r, d = req("GET", "/big?n=3000000"); ok("30 MB", len(d) == 30000000 and d[-10:] == b"0123456789")
s = socket.create_connection(("127.0.0.1", port)); s.sendall(b"GET /big?n=2000000 HTTP/1.1\r\n" + H + b"\r\n"); time.sleep(.2)   # slow reader must not block others
t = time.time(); r, d = req("GET", "/"); ok("slow reader", time.time() - t < 1); n = 0
while True:
    b = s.recv(1 << 20)
    if not b: break
    n += len(b)
ok("slow reader gets all", n > 20000000, n)
# pipelining
one = b"GET /a%d HTTP/1.1\r\nHost: x\r\n\r\n"
out = raw(b"".join(one % i for i in range(200)) + b"GET /end HTTP/1.1\r\n" + H + b"\r\n"); ok("pipeline", all(b"not found: /a%d" % i in out for i in range(200)) and out.endswith(b"/end") and out.count(b"HTTP/1.1 404") == 201, out[-300:])
# refusals
bad = {b"GARBAGE\r\n\r\n": 400, b"GET / HTTP/1.1\r\nConnection: close\r\n\r\n": 400, b"GET  / HTTP/1.1\r\n" + H + b"\r\n": 400, b"GET / HTTP/2.0\r\n" + H + b"\r\n": 505,
  b"GET / HTTP/1.1\r\nBad Name: x\r\n" + H + b"\r\n": 400, b"GET / HTTP/1.1\r\n folded: x\r\n" + H + b"\r\n": 400, b"GET / HTTP/1.1\r\nHost: y\r\n" + H + b"\r\n": 400,
  b"POST /echo HTTP/1.1\r\nContent-Length: 5\r\nTransfer-Encoding: chunked\r\n" + H + b"\r\n0\r\n\r\n": 400, b"POST /echo HTTP/1.1\r\nContent-Length: 5\r\nContent-Length: 6\r\n" + H + b"\r\nhello!": 400,
  b"POST /echo HTTP/1.1\r\nContent-Length: -5\r\n" + H + b"\r\n": 400, b"POST /echo HTTP/1.1\r\nContent-Length: +5\r\n" + H + b"\r\nhello": 400, b"POST /echo HTTP/1.1\r\nContent-Length: 99999999999\r\n" + H + b"\r\n": 413,
  b"POST /echo HTTP/1.1\r\nTransfer-Encoding: gzip, chunked\r\n" + H + b"\r\n": 501, b"POST /echo HTTP/1.1\r\nTransfer-Encoding: chunked\r\n" + H + b"\r\nzz\r\n": 400, b"POST /echo HTTP/1.1\r\nTransfer-Encoding: chunked\r\n" + H + b"\r\n3\r\nabcde\r\n": 400,
  b"POST /echo HTTP/1.1\r\nTransfer-Encoding: chunked\r\n" + H + b"\r\nfffffffff\r\n": 413, b"GET / HTTP/1.1\r\nX: " + b"a" * 70000 + b"\r\n\r\n": 431, b"GET / HTTP/1.1\r\nX: a\x00b\r\n" + H + b"\r\n": 400}
# what somebody else on the way may read in another way than we do: a line feed or NUL in a length, a chunk's extension, a trailer or the address
post = b"POST /echo HTTP/1.1\r\n" + H; chunks = post + b"Transfer-Encoding: chunked\r\n\r\n"
for c in (b"\x0b", b"\0", b"\n", b"\r", b"\x7f"):
    for l in (b"Transfer-Encoding: %cchunked", b"Transfer-Encoding: chunked%c"): bad[post + l.replace(b"%c", c) + b"\r\n\r\n3\r\nabc\r\n0\r\n\r\n"] = 400
    for l in (b"Content-Length: %c3", b"Content-Length: 3%c"): bad[post + l.replace(b"%c", c) + b"\r\n\r\nabc"] = 400
    bad[chunks + b"3;a" + c + b"b\r\nabc\r\n0\r\n\r\n"] = bad[chunks + b"3\r\nabc\r\n0;" + c + b"\r\n\r\n"] = bad[chunks + b"0\r\nA: b" + c + b"GET /x HTTP/1.1\r\n\r\n"] = bad[b"GET /a" + c + b"b HTTP/1.1\r\n" + H + b"\r\n"] = 400
for l in (b"A : b", b" A: b", b"no colon", b": b"): bad[chunks + b"0\r\n" + l + b"\r\n\r\n"] = 400
out = raw(chunks + b"3;a=\"b c\";d\t\r\nabc\r\n0;x\r\nA: b\tc\r\nD:\r\n\r\n"); ok("extensions and trailers", out.startswith(b"HTTP/1.1 200") and out.endswith(b"\r\n\r\nabc"), out)
out = raw(b"CONNECT a.b:443 HTTP/1.1\r\nHost: a.b:443\r\n\r\nGET /inner HTTP/1.1\r\nHost: x\r\n\r\n"); ok("nothing after CONNECT", out.startswith(b"HTTP/1.1 404") and b"Connection: close" in out and b"inner" not in out, out)
for q, code in bad.items():
    out = raw(q); ok("refuse", out.startswith(b"HTTP/1.1 %d" % code) or (code in (413, 431) and b"RESET" in out), (q[:90], code, out[:200]))
# random junk and random edits of a good request; then the server must still be well
rnd = random.Random(3); good = b"POST /echo?x=%41 HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nCookie: a=b\r\n\r\n5\r\nhello\r\n0\r\n\r\n"
def junk(seed):
    rnd = random.Random(seed)
    for i in range(150):
        b = bytearray(good)
        for _ in range(rnd.randint(1, 6)):
            k = rnd.randrange(len(b)); c = rnd.random()
            if c < .4: b[k] = rnd.randrange(256)
            elif c < .7: del b[k:k + rnd.randint(1, 9)]
            else: b[k:k] = bytes(rnd.choice(b"\r\n :%0f;") for _ in range(rnd.randint(1, 5)))
            if not b: b = bytearray(good)
        try:
            s = socket.create_connection(("127.0.0.1", port)); s.sendall(bytes(b)); s.shutdown(socket.SHUT_WR); s.settimeout(5)
            while s.recv(65536): pass
            s.close()
        except (ConnectionResetError, BrokenPipeError): pass
        except socket.timeout: errs.append(bytes(b))
errs = []; ts = [threading.Thread(target=junk, args=(i,)) for i in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]
ok("junk", not errs, errs[:2]); r, d = req("GET", "/"); ok("alive", r.status == 200)
# many connections at once, and memory that stays flat
proc = os.path.exists("/proc/self/status")
mac = sys.platform == "darwin"  # no /proc there: ps and lsof say the same
def rss(): return int(subprocess.run(["ps", "-o", "rss=", "-p", str(srv.pid)], capture_output=True, text=True).stdout) if mac else 0 if not proc else int([l for l in open(f"/proc/{srv.pid}/status") if l.startswith("VmRSS")][0].split()[1])
conns = [socket.create_connection(("127.0.0.1", port)) for _ in range(900)]
for round in range(3):
    for i, c in enumerate(conns): c.sendall(one % i)
    for i, c in enumerate(conns): ok("many", b"/a%d" % i in c.recv(4096))
for c in conns: c.close()
def load(n):
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(5); batch = b"POST /item HTTP/1.1\r\nHost: x\r\nContent-Length: 23\r\n\r\n" + b'{"id": 3, "name":"abc"}'
    for _ in range(n // 50):
        s.sendall(batch * 50); got = b""
        while got.count(b"HTTP/1.1 201") < 50:
            d = s.recv(1 << 18)
            if not d: errs.append("closed " + got[-300:].decode("latin1")); return
            got += d
load(2000); a = rss(); t = time.time(); load(40000); t = time.time() - t; b = rss()
ok("load", not errs, errs[:1]); ok("memory", b - a < 600, (a, b))
fds = len(os.listdir(f"/proc/{srv.pid}/fd")) if proc else len(subprocess.run(["lsof", "-a", "-p", str(srv.pid), "-d", "0-65535"], capture_output=True, text=True).stdout.splitlines()[1:]) if mac else 0; ok("no leaked sockets", fds < 12, fds)
srv.terminate(); srv.wait(); ok("stopped by us", srv.returncode == (1 if os.name == "nt" else -15), srv.stderr.read())
print(f"ok {done} http checks {mode}; {40000 / t:.0f} requests/s on one connection; memory {a} -> {b} KB")
