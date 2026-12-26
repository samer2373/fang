#!/usr/bin/env python3
"""std/https against OpenSSL, and against clients that lie, stop halfway or send nonsense. usage: https_test.py FANG --dev|--release [ALLOW] [SEED]"""
import atexit, base64, concurrent.futures as cf, os, random, re, shutil, socket, ssl, subprocess, sys, tempfile, threading, time
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-https-"); done = 0
allow = ["--allow", sys.argv[3]] if len(sys.argv) > 3 and sys.argv[3] != "all" else []; seed = int(sys.argv[4]) if len(sys.argv) > 4 else 5
exe = f"{tmp}/server" + (".exe" if os.name == "nt" else "")
subprocess.run([fang, "build", mode, "--quiet", *allow, f"{here}/https_server.fang", "-o", exe], check=True)
parts = dict(p.split("\n", 1) for p in open(f"{here}/certs.txt").read().split("### ")[1:]); running = []
atexit.register(lambda: [p.kill() for p in running])
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info, flush=True); [p.kill() for p in running]; os._exit(1)
    done += 1
def start(cert, key=None):
    p = subprocess.Popen([exe, cert, key or cert], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True); running.append(p); l = p.stdout.readline(); return p, int(l.split()[1]) if l else p.stderr.read()
def put(name, text): open(f"{tmp}/{name}", "w").write(text); return f"{tmp}/{name}"
roots = "".join(re.findall("-----BEGIN CERT.*?END CERTIFICATE-----\n", parts["roots"], re.S))
def context(**k):
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.load_verify_locations(cadata=roots)
    for a, b in k.items(): getattr(c, a)(b) if callable(getattr(c, a)) else setattr(c, a, b)
    return c
def talk(port, data=b"GET /x HTTP/1.1\r\nHost: a\r\nConnection: close\r\n\r\n", ctx=None):
    with (ctx or context()).wrap_socket(socket.create_connection(("127.0.0.1", port), timeout=20), server_hostname="localhost") as s:
        s.sendall(data); out = b""
        while b := s.recv(65536): out += b
        return out
# every kind of key and chain
names = [k for k in parts if k.startswith("ok-")]
for k in names:
    p, port = start(put(k, parts[k])); ok(k, isinstance(port, int) and talk(port).endswith(b"GET /x 0"), port); p.kill()
# what cannot work is said at the start
cert = "".join(re.findall("-----BEGIN CERT.*?END CERTIFICATE-----\n", parts["ok-server"], re.S)); other = parts["ok-p384-p256"]
for what, a, b, say in (("no file", f"{tmp}/none", None, "cannot read"), ("no certificate", put("k", "x"), None, "no certificate"), ("no key", put("c", cert), None, "no private key"), ("another key", put("c", cert), put("o", other), "does not belong")):
    p, said = start(a, b); ok(what, isinstance(said, str) and say in said, said)
srv, port = start(put("cert", parts["ok-server"])); H = b"Host: a\r\nConnection: close\r\n\r\n"
ok("large", len(talk(port, b"GET /big HTTP/1.1\r\n" + H)) > 3200000); up = os.urandom(3000000); ok("upload", talk(port, b"POST /u HTTP/1.1\r\nContent-Length: 3000000\r\n" + H + up).endswith(b"POST /u 3000000"))
ok("cookies", b"; Secure\r\n" in talk(port, b"GET /cookie HTTP/1.1\r\n" + H))
def fails(what, say, **k):
    try: talk(port, ctx=context(**k)); ok(what, False, "it worked")
    except (ssl.SSLError, ConnectionError) as e: ok(what, say in str(e), e)
fails("TLS 1.2", "PROTOCOL_VERSION", maximum_version=ssl.TLSVersion.TLSv1_2); fails("only HTTP/2", "SSL", set_alpn_protocols=["h2"])
c = context(set_alpn_protocols=["h2", "http/1.1"]).wrap_socket(socket.create_connection(("127.0.0.1", port)), server_hostname="localhost"); ok("which protocol", c.selected_alpn_protocol() == "http/1.1" and c.version() == "TLSv1.3"); c.close()
for g in ("X25519", "prime256v1", "secp384r1"): ok(g, talk(port, ctx=context(set_ecdh_curve=g)).endswith(b"GET /x 0"))
s = socket.create_connection(("127.0.0.1", port)); s.sendall(b"GET / HTTP/1.1\r\n" + H); ok("without the s", b"This port speaks https" in s.recv(999))
# files that go bad while it runs: it keeps the pair it has, also when it has to start anew after a crash
p2, port2 = start(put("cert2", parts["ok-p384-p256"])); ok("before", talk(port2).endswith(b"GET /x 0")); put("cert2", "garbage")
for _ in range(3 if not allow and os.name != "nt" else 0):     # there it ends instead, see docs/LANGUAGE.md
    try: talk(port2, b"GET /trap HTTP/1.1\r\n" + H)
    except (ssl.SSLError, OSError): pass
    ok("after a crash, with bad files", talk(port2).endswith(b"GET /x 0") and p2.poll() is None)
p2.kill()
# a key whose parts do not fit together must not give a wrong signature away, which would tell the key
def damaged(text, back):
    a, b, z = re.search("(-----BEGIN[A-Z ]*PRIVATE KEY-----)(.*?)(-----END)", text, re.S).groups(); d = bytearray(base64.b64decode(b)); d[-back] ^= 1; return text.replace(b, "\n" + base64.encodebytes(bytes(d)).decode())
for back in (5, 150, 300, 500):
    p2, port2 = start(put("cert3", damaged(parts["ok-rsa4-rsa3"], back)))
    if isinstance(port2, int):
        try: talk(port2); ok("a damaged key", False, back)
        except (ssl.SSLError, OSError): ok("a damaged key", p2.poll() is None, back)
        p2.kill()
    else: ok("a damaged key", port2 != "", port2)
# by hand: the first message, changed in every way. Whatever comes, the server answers with an alert or nothing, and lives
def first(ctx=None):
    i, o = ssl.MemoryBIO(), ssl.MemoryBIO(); b = (ctx or context()).wrap_bio(i, o, server_hostname="localhost")
    try: b.do_handshake()
    except ssl.SSLWantReadError: pass
    return b, i, o, o.read()
def ask(data, wait=5, end=True):
    s = socket.create_connection(("127.0.0.1", port), timeout=wait); out = b""
    try:
        s.sendall(data)
        if end: s.shutdown(1)
        while b := s.recv(65536): out += b
    except ConnectionError: pass
    except TimeoutError: return "waits"
    finally: s.close()
    return out
hello = first()[3]
def nonsense(n):
    r = random.Random(n); b = bytearray(first(context(set_ecdh_curve="prime256v1"))[3] if n % 5 == 0 else hello)
    for _ in range(r.choice((1, 1, 1, 2, 5))):
        at = r.randrange(len(b)) if r.random() < .8 else r.randrange(min(len(b), 12)); how = r.random()
        if how < .5: b[at] = r.choice((0, 1, 255, b[at] ^ 1 << r.randrange(8), r.randrange(256)))
        elif how < .65: del b[at:at + r.randint(1, 60)]
        elif how < .8: b[at:at] = r.randbytes(r.randint(1, 60))
        elif how < .9: b = b[:at + 1]
        else: b[at:at] = b[r.randrange(len(b)):][:r.randint(1, 200)]
        if not b: b = bytearray(hello)
    # half of the time the lengths outside are right, so that what is inside gets looked at
    if r.random() < .6 and len(b) > 9: b[0:9] = b"\x16\x03\x01" + (len(b) - 5).to_bytes(2, "big") + b"\1" + (len(b) - 9).to_bytes(3, "big")
    out = ask(bytes(b)); return out != "waits" and (out == b"" or out[0] in (0x15, 0x16) or out.startswith(b"HTTP/1.1 400")), n, out if out == "waits" else out[:60]
ex = cf.ThreadPoolExecutor(8); count = 4000 if os.name != "nt" else 600
for r in ex.map(nonsense, range(seed * 100000, seed * 100000 + count)): ok("nonsense", *r[:1], r[1:])
ok("alive", talk(port).endswith(b"GET /x 0") and srv.poll() is None)
# alerts with the right number
def alert(data, code): out = ask(data); ok(f"alert {code}", out[-7:] == b"\x15\3\3\0\2\2" + bytes([code]), out[-20:])
def rec(kind, b): return bytes([kind, 3, 3]) + len(b).to_bytes(2, "big") + b
body = hello[5:]
def hello_with(**k):
    # takes the message apart and puts it together again without or with other parts
    at = 4 + 2 + 32; n = body[at]; head = body[4:at + 1 + n]; at += 1 + n; n = int.from_bytes(body[at:at + 2], "big"); suites = body[at + 2:at + 2 + n]; at += 2 + n + 2; e = {}; i = at + 2; order = []
    while i < len(body): t, n = int.from_bytes(body[i:i + 2], "big"), int.from_bytes(body[i + 2:i + 4], "big"); e[t] = body[i + 4:i + 4 + n]; order.append(t); i += 4 + n
    for t, v in k.get("ext", {}).items(): e.pop(t, None) if v is None else e.update({t: v})
    x = b"".join(t.to_bytes(2, "big") + len(v).to_bytes(2, "big") + v for t, v in e.items()) + k.get("more", b""); s = k.get("suites", suites)
    m = head + len(s).to_bytes(2, "big") + s + k.get("squeeze", b"\1\0") + len(x).to_bytes(2, "big") + x; return rec(22, b"\1" + len(m).to_bytes(3, "big") + m)
ok("taken apart and put together", ask(hello_with())[0] == 0x16)
alert(hello_with(ext={16: b"\0\3\2h2"}), 120); alert(hello_with(ext={43: b"\2\3\3"}), 70); alert(hello_with(ext={43: None}), 70); alert(hello_with(suites=b"\x13\2"), 40); alert(hello_with(squeeze=b"\2\1\0"), 47); alert(hello_with(ext={51: None}), 109)
alert(hello_with(ext={13: b"\0\2\x08\7"}), 40); alert(hello_with(ext={10: b"\0\2\x11\xec"}), 40); alert(hello_with(more=b"\0\x2b\0\3\2\3\4"), 47); alert(rec(22, b"\2" + body[1:]), 10); alert(rec(22, body + b"\0"), 10)
alert(rec(23, b"abc"), 10); alert(b"\x16\3\3\x50\0", 22); alert(hello_with(ext={51: b"\0\x24\0\x1d\0\x20" + bytes(32)}), 47); alert(hello_with(ext={51: b"\0\x45\0\x17\0\x41\4" + b"\1" * 64}), 47)
again = ask(hello_with(ext={51: b"\0\0"}), end=False, wait=1); ok("waits for a second one", again == "waits")
s = socket.create_connection(("127.0.0.1", port), timeout=5); s.sendall(hello_with(ext={51: b"\0\0"})); x = s.recv(9999); ok("hint", x[0] == 0x16 and x[11:15] == b"\xcf\x21\xad\x74"); s.sendall(hello_with(ext={51: b"\0\0"})); ok("no second hint", s.recv(99)[-1] == 47)
# in small pieces, over several records, and stopping after every one of them
for b in (hello, b"".join(rec(22, body[i:i + 50]) for i in range(0, len(body), 50))):
    s = socket.create_connection(("127.0.0.1", port), timeout=5); s.setsockopt(6, 1, 1)
    for i in range(0, len(b), 40): s.sendall(b[i:i + 40]); time.sleep(.002)
    ok("in pieces", s.recv(5)[0] == 0x16)
def by_hand():
    b, i, o, m = first(); s = socket.create_connection(("127.0.0.1", port), timeout=5); s.setsockopt(6, 1, 1); s.sendall(m)
    while True:
        i.write(s.recv(65536))
        try: b.do_handshake(); break
        except ssl.SSLWantReadError: pass
    return b, i, o, s, o.read()
def hear(b, i, s):
    out = b""
    while True:
        try:
            d = b.read(65536)
            if not d: return out
            out += d
        except ssl.SSLWantReadError:
            d = s.recv(65536)
            if not d: return out + b"<cut>"
            i.write(d)
        except ssl.SSLZeroReturnError: return out
GET = b"GET /x HTTP/1.1\r\n" + H
b, i, o, s, m = by_hand(); s.sendall(m); b.write(GET * 1); q = o.read()
for x in q: s.sendall(bytes([x])); time.sleep(.0005)
ok("byte by byte", hear(b, i, s).endswith(b"GET /x 0"))
b, i, o, s, m = by_hand(); b.write(GET); s.sendall(m + o.read()); ok("all at once", hear(b, i, s).endswith(b"GET /x 0"))
b, i, o, s, m = by_hand(); b.write(GET); q = o.read()
try: b.unwrap()
except ssl.SSLWantReadError: pass
s.sendall(m + q + o.read()); ok("a goodbye right behind the question", hear(b, i, s).endswith(b"GET /x 0"))
b, i, o, s, m = by_hand(); b.write(b"".join(b"GET /%d HTTP/1.1\r\nHost: a\r\n\r\n" % k for k in range(9))); q = o.read()
try: b.unwrap()
except ssl.SSLWantReadError: pass
s.sendall(m + q + o.read()); s.shutdown(1); ok("nine questions and a goodbye", hear(b, i, s).count(b"200 OK") == 9)
# what was encrypted may not change, move, come twice or go missing
def forged(n):
    r = random.Random(n); b, i, o, s, m = by_hand(); q = []
    for k in range(4): b.write(b"GET /%d HTTP/1.1\r\nHost: a\r\n\r\n" % k); q.append(o.read())
    how = n % 5; k = r.randrange(3)
    if how == 0: x = bytearray(q[k]); x[r.randrange(len(x))] ^= 1 << r.randrange(8); q[k] = bytes(x)
    elif how == 1: q[k], q[k + 1] = q[k + 1], q[k]
    elif how == 2: q.insert(k, q[k])
    elif how == 3: del q[k]
    else: x = bytearray(m); x[r.randrange(6, len(x))] ^= 1 << r.randrange(8); m = bytes(x)
    out = b""
    try:
        s.sendall(m + b"".join(q)); s.settimeout(3)
        while d := s.recv(65536): i.write(d)
    except ConnectionError: pass
    except TimeoutError: return False, how, n, "waits"
    try:
        while d := b.read(65536): out += d
    except ssl.SSLError: pass
    return how == 4 and out == b"" or how < 4 and all(out.count(b"GET /%d " % j) <= 1 for j in range(4)) and out.count(b"GET /") <= k + 1, how, n, out
for r in ex.map(forged, range(seed * 1000, seed * 1000 + (300 if os.name != "nt" else 50))): ok("forged", r[0], r[1:])
# many who stop halfway do not keep the others waiting, and leave nothing behind
half = [socket.create_connection(("127.0.0.1", port)) for _ in range(300)]
for i, s in enumerate(half): s.sendall(hello[:random.Random(i).randrange(1, len(hello) + 1)])
t = time.time(); ok("others stop halfway", talk(port).endswith(b"GET /x 0") and time.time() - t < 3, time.time() - t); [s.close() for s in half]
if sys.platform == "linux":
    def rss(): return int(re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{srv.pid}/status").read())[1])
    def round(): return list(ex.map(lambda i: talk(port), range(300)))
    round(); a = rss(); [round() for _ in range(3)]; b = rss(); ok("memory", b - a < 600, (a, b)); time.sleep(.3); ok("sockets", len(os.listdir(f"/proc/{srv.pid}/fd")) < 12)
ok("still alive", srv.poll() is None and talk(port).endswith(b"GET /x 0")); srv.kill(); print(f"{done} checks passed", flush=True); ex.shutdown(wait=False, cancel_futures=True); shutil.rmtree(tmp, ignore_errors=True); os._exit(0)
