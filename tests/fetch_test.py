#!/usr/bin/env python3
"""std/fetch against servers that behave well and badly, a proxy, and https. usage: fetch_test.py FANG --dev|--release [ALLOW]"""
import base64, json, os, select, socket, ssl, subprocess, sys, tempfile, threading, time, zlib
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-fetch-"); done = 0
exe = f"{tmp}/client" + (".exe" if os.name == "nt" else "")
subprocess.run([fang, "build", mode, "--quiet", *(["--allow", sys.argv[3]] if len(sys.argv) > 3 else []), f"{here}/fetch_client.fang", "-o", exe], check=True)
parts = dict(p.split("\n", 1) for p in open(f"{here}/certs.txt").read().split("### ")[1:])
for k in ("roots", "ok-rsa-p384"): open(f"{tmp}/{k}", "w").write(parts[k])
env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()} | {"SSL_CERT_FILE": f"{tmp}/roots"}; big = bytes(range(256)) * 2000
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, str(info)[:1500], flush=True); os._exit(1)
    done += 1
def read(k):
    d = b""
    while b"\r\n\r\n" not in d:
        p = k.recv(65536)
        if not p: raise OSError
        d += p
    head, body = d.split(b"\r\n\r\n", 1); h = dict(l.lower().split(": ", 1) for l in head.decode().split("\r\n")[1:])
    while len(body) < int(h.get("content-length", 0)): body += k.recv(65536)
    return head.decode().split("\r\n"), h, body
seen = []
# lengths that contradict each other, and a coding that is not the one we know
odd = {"/two": b"Content-Length: 3\r\nContent-Length: 6\r\n\r\nabcdef", "/two-in-one": b"Content-Length: 3, 6\r\n\r\nabcdef", "/plus": b"Content-Length: +3\r\n\r\nabc", "/xchunked": b"Transfer-Encoding: xchunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n", "/same": b"Content-Length: 3\r\nContent-Length: 3\r\n\r\nabc"}
def answer(k, tls):
    lines, h, body = read(k); path = lines[0].split()[1]; seen.append((lines, h, body)); say = k.sendall
    if path == "/echo": b = json.dumps([lines[0], h, body.decode()]).encode(); say(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(b) + b)
    elif path == "/chunks":
        say(b"HTTP/1.1 103 Early\r\nLink: x\r\n\r\nHTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nX-A: 1\r\nx-a: 2\r\n\r\n")
        for i in range(0, len(big), 70001): say(b"%X;a=b\r\n" % len(big[i:i + 70001]) + big[i:i + 70001] + b"\r\n")
        say(b"0\r\nTrailer: x\r\n\r\n")
    elif path == "/close": say(b"HTTP/1.0 404 Not Found\r\n\r\n" + big)
    elif path == "/short": say(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nabc")
    elif path == "/badchunk": say(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\nabc\r\n")
    elif path == "/cutchunk": say(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nabc")
    elif path == "/nonsense": say(b"SSH-2.0-OpenSSH\r\n\r\n")
    elif path == "/204": say(b"HTTP/1.1 204 No Content\r\n\r\n"); time.sleep(.3)
    elif path == "/slow":
        say(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n")
        for i in range(100): say(b"x"); time.sleep(.1)
    elif path.startswith("/to"): say(b"HTTP/1.1 302 Found\r\nLocation: " + path[3:].encode() + b"\r\nContent-Length: 0\r\n\r\n")
    elif path.startswith("/gzip"):
        b = zlib.compress(big, 9, 31)
        if path == "/gzip-bad": b = b[:-9] + bytes([b[-9] ^ 1]) + b[-8:]
        if path == "/gzip-cut": b = b[:len(b) // 2]
        if path == "/gzip-bomb": z = zlib.compressobj(9, 8, 31); b = b"".join(z.compress(bytes(1 << 24)) for _ in range(20)) + z.flush()
        say(b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: %d\r\n\r\n" % len(b) + (b if not lines[0].startswith("HEAD") else b""))
    elif path in odd: say(b"HTTP/1.1 200 OK\r\n" + odd[path])
    elif path == "/early": say(b"HTTP/1.1 413 Too Large\r\nContent-Length: 2\r\n\r\nno")
def serve(what, tls=False):
    s = socket.create_server(("127.0.0.1", 0)); c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(f"{tmp}/ok-rsa-p384")
    def one(k):
        try:
            if tls: k = c.wrap_socket(k, server_side=True)
            what(k, tls)
            if tls: k.unwrap()
        except (OSError, ValueError, IndexError): pass
        try: k.close()
        except OSError: pass
    def go():
        while True: threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()
    threading.Thread(target=go, daemon=True).start(); return s.getsockname()[1]
def fetch(url, extra=None, **call):
    r = subprocess.run([exe, json.dumps({"method": "", "url": url, "headers": {}, "body": "", "seconds": 0} | call)], capture_output=True, env=env | (extra or {}), timeout=60)
    if r.returncode or r.stderr: ok("no crash", False, r)
    a = json.loads(r.stdout.decode("utf-8", "surrogateescape")); return a["answer"] if a["ok"] else a["why"]
P, T = serve(answer), serve(answer, True); H, X = f"http://localhost:{P}", f"https://localhost:{T}"
for base in (H, X):
    a = fetch(f"{base}/echo"); l, h, b = json.loads(a["body"]); ok("get", a["status"] == 200 and a["kind"] == "application/json" and l == "GET /echo HTTP/1.1" and h["host"] == base.split("//")[1] and b == "" and "content-length" not in h, a)
    a = fetch(f"{base}/echo", body="ä\0x", headers={"X-One": "1", "user-agent": "me"}); l, h, b = json.loads(a["body"]); ok("post", l.startswith("POST ") and b == "ä\0x" and h["x-one"] == "1" and h["user-agent"] == "me" and h["content-type"] == "application/json", a)
    a = fetch(f"{base}/chunks"); ok("chunks", a["status"] == 200 and a["headers"]["x-a"] == "1, 2" and len(a["body"]) > 400000, a)
    ok("head", fetch(f"{base}/chunks", method="HEAD")["body"] == ""); ok("nothing", fetch(f"{base}/204")["status"] == 204); a = fetch(f"{base}/close"); ok("until the end", a["status"] == 404 and len(a["body"]) > 400000)
    a = fetch(f"{base}/gzip"); ok("packed", len(a["body"]) > 400000 and a["body"] == fetch(f"{base}/chunks")["body"] and "content-encoding" not in a["headers"], str(a)[:300])
    a = fetch(f"{base}/gzip", headers={"accept-encoding": "gzip"}); ok("packed as asked", a["headers"]["content-encoding"] == "gzip", str(a)[:300]); ok("head of packed", fetch(f"{base}/gzip", method="HEAD")["body"] == "")
    for bad in ("gzip-bad", "gzip-cut", "gzip-bomb"): a = fetch(f"{base}/{bad}"); ok(bad, isinstance(a, str) and "cannot unpack" in a, str(a)[:300])
    for bad in ("short", "badchunk", "cutchunk", "nonsense", "two", "two-in-one", "plus", "xchunked"): a = fetch(f"{base}/{bad}"); ok(bad, isinstance(a, str) and a.startswith("localhost: "), a)
    ok("the same length twice", fetch(f"{base}/same")["body"] == "abc")
    for to, want in (("/a?b", "/a?b"), ("//x.org/y", None), ("https://q.org/", None), ("z", "/z"), ("?q", "/to?q?q")): a = fetch(f"{base}/to{to}"); ok("redirect", a["location"] == (base + want if want else (base.split("//")[0] if to[0] == "/" else "") + to) or to == "?q", (to, a))
    t = time.time(); a = fetch(f"{base}/slow", seconds=2); ok("time limit", isinstance(a, str) and time.time() - t < 6, (a, time.time() - t)); ok("early answer", fetch(f"{base}/early", body="x" * 1000)["status"] == 413)
# servers that never come to an end: none of them holds the program longer than it said, or fills its memory
def interim(k, tls):
    k.recv(65536)
    while True: k.sendall(b"HTTP/1.1 100 Continue\r\n\r\n"); time.sleep(.3)
def interims(k, tls):
    k.recv(65536)
    while True: k.sendall(b"HTTP/1.1 100 Continue\r\nA: " + b"x" * 60000 + b"\r\n\r\n")
def dripping(first, drop):
    def go(k, tls):
        k.recv(65536); k.sendall(first)
        while True: k.sendall(drop); time.sleep(.3)
    return go
start = b"HTTP/1.1 200 OK\r\n"
def held(c): t = time.time(); return c[0], fetch(f"{c[1]}://localhost:{serve(c[2])}/", seconds=2), time.time() - t
from concurrent.futures import ThreadPoolExecutor
for what, a, t in ThreadPoolExecutor(8).map(held, (("100 without end", "http", interim), ("many 100", "http", interims), ("chunks without end", "http", dripping(start + b"Transfer-Encoding: chunked\r\n\r\n", b"1\r\na\r\n")), ("a slow body", "http", dripping(start + b"Content-Length: 100000\r\n\r\n", b"a")),
                     ("a slow head", "http", dripping(b"", b"H")), ("headers without end", "http", dripping(start, b"a: b\r\n" * 9000)), ("slow and packed", "http", dripping(start + b"Content-Encoding: gzip\r\n\r\n" + zlib.compress(b"x" * 999, 9, 31)[:10], b"\x02\x08\x20\x80\0" * 99)), ("a slow handshake", "https", dripping(b"\x16\3\3\0\1\2", b"\x16\3\3\0\1\0")), ("a handshake of nothing", "https", dripping(b"\x16\3\3\0\1\2", b"\x14\3\3\0\1\1")))): ok(what, isinstance(a, str) and t < 6, (a, t))
def endless(k, tls):
    k.recv(65536); k.sendall(start + b"\r\n"); m = bytes(1 << 20)
    while True: k.sendall(m)
a = fetch(f"http://localhost:{serve(endless)}/"); ok("a body without end", isinstance(a, str), str(a)[:200])
ok("login", json.loads(fetch(f"http://ann:p%40s@localhost:{P}/echo")["body"])[1]["authorization"] == "basic " + base64.b64encode(b"ann:p@s").decode().lower())
for url in ("ftp://x", "http://", "http://a b/", "http://x:99999/", "http://localhost:1/", f"http://x.org\\@localhost:{P}/echo", "http://no.such.name.invalid/"): ok("refused", isinstance(fetch(url), str), url)
for h in ({"a b": "1"}, {"a": "1\r\nX: y"}, {"Content-Length": "5"}, {"": "x"}): ok("header", isinstance(fetch(f"{H}/echo", headers=h), str), h)
# a proxy
asked = []
def proxy(k, tls):
    d = k.recv(65536); l = d.split(b"\r\n"); asked.append(d.decode()); what, to, _ = l[0].split()
    if b"no.org" in to: k.sendall(b"HTTP/1.1 403 Forbidden\r\n\r\n"); return
    if what == b"CONNECT": r = socket.create_connection(("127.0.0.1", int(to.split(b":")[1]))); k.sendall(b"HTTP/1.1 200 Go\r\n\r\n")
    else: r = socket.create_connection(("127.0.0.1", P)); r.sendall(d.replace(H.encode(), b"", 1))
    while True:
        for a in select.select([k, r], [], [], 10)[0] or [None]:
            d = a.recv(65536) if a else b""
            if not d: r.close(); return
            (r if a is k else k).sendall(d)
Q = serve(proxy); v = {"http_proxy": f"http://u:p@127.0.0.1:{Q}", "https_proxy": f"127.0.0.1:{Q}"}
ok("through a proxy", fetch(f"{H}/echo", v)["status"] == 200 and asked[-1].startswith(f"GET {H}/echo ") and "Proxy-Authorization: Basic dTpw" in asked[-1], asked)
ok("https through a proxy", fetch(f"{X}/echo", v)["status"] == 200 and asked[-1].startswith(f"CONNECT localhost:{T} "), asked); n = len(asked)
ok("not for this one", fetch(f"{H}/echo", v | {"no_proxy": "x.org, localhost"})["status"] == 200 and len(asked) == n); ok("the proxy says no", "403" in fetch("https://no.org/", v))
ok("not trusted", "authority" in fetch(f"{X}/echo", {"SSL_CERT_FILE": ""}) or len(sys.argv) > 3)
if os.name == "nt": a = fetch("https://github.com/", {"SSL_CERT_FILE": ""}); ok("Windows knows them", isinstance(a, dict) and a["status"] == 200, a)
print(f"{done} checks passed", flush=True); os._exit(0)
