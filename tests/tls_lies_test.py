#!/usr/bin/env python3
"""Servers and clients that know TLS well and break its rules: messages left out, doubled, too early or in the wrong place, and certificates
that no honest tool would make. Everything here is Python alone, slow and not for real use, so that it shares no mistake with std/tls.
usage: tls_lies_test.py FANG --dev|--release [ALLOW]"""
import base64, concurrent.futures as cf, hashlib, hmac, os, re, socket, struct, subprocess, sys, tempfile, threading, time
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-lies-"); done = 0; bad = []
allow = ["--allow", sys.argv[3]] if len(sys.argv) > 3 else []; X = ".exe" if os.name == "nt" else ""
# ---- just enough cryptography
P = 2**255 - 19
def x25519(k, u):
    k = bytearray(k); k[0] &= 248; k[31] = k[31] & 127 | 64; k = int.from_bytes(k, "little"); u = int.from_bytes(u, "little") % 2**255 % P; a, b, c, d = 1, u, 0, 1; s = 0
    for t in range(254, -1, -1):
        bit = k >> t & 1
        if s ^ bit: a, b, c, d = b, a, d, c
        s = bit; e, f, g, h = a + c, a - c, b - d, b + d; ee, ff = e * e % P, f * f % P; da, cb = g * e, h * f; b = (da + cb) ** 2 % P; d = u * (da - cb) ** 2 % P; w = ee - ff; a = ee * ff % P; c = w * (ee + 121665 * w) % P
    if s: a, c = b, d
    return (a * pow(c, P - 2, P) % P).to_bytes(32, "little")
def chacha(key, nonce, n, data):
    out = bytearray()
    for i in range(0, len(data), 64):
        s = list(struct.unpack("<16I", b"expand 32-byte k" + key + struct.pack("<I", n + i // 64) + nonce)); x = s[:]
        for _ in range(10):
            for a, b, c, d in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
                for p, q, r, k in ((a, b, d, 16), (c, d, b, 12), (a, b, d, 8), (c, d, b, 7)): x[p] = x[p] + x[q] & 0xFFFFFFFF; v = x[r] ^ x[p]; x[r] = (v << k | v >> 32 - k) & 0xFFFFFFFF
        out += bytes(a ^ b for a, b in zip(data[i:i + 64], struct.pack("<16I", *((a + b) & 0xFFFFFFFF for a, b in zip(x, s)))))
    return bytes(out)
def tag(key, nonce, aad, ct):
    k = chacha(key, nonce, 0, bytes(32)); r = int.from_bytes(k[:16], "little") & 0x0ffffffc0ffffffc0ffffffc0fffffff; h = 0; pad = lambda b: b + bytes(-len(b) % 16); m = pad(aad) + pad(ct) + struct.pack("<QQ", len(aad), len(ct))
    for i in range(0, len(m), 16): h = (h + int.from_bytes(m[i:i + 16] + b"\1", "little")) * r % (2**130 - 5)
    return (h + int.from_bytes(k[16:], "little") & 2**128 - 1).to_bytes(16, "little")
def seal(key, nonce, aad, data): c = chacha(key, nonce, 1, data); return c + tag(key, nonce, aad, c)
def unseal(key, nonce, aad, c): assert tag(key, nonce, aad, c[:-16]) == c[-16:], "a record that does not open"; return chacha(key, nonce, 1, c[:-16])
p = 2**256 - 2**224 + 2**192 + 2**96 - 1; q = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551; G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296, 0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
def add(a, b):
    if a is None or b is None: return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % p == 0: return None
        l = (3 * a[0] ** 2 - 3) * pow(2 * a[1], -1, p) % p
    else: l = (b[1] - a[1]) * pow(b[0] - a[0], -1, p) % p
    x = (l * l - a[0] - b[0]) % p; return x, (l * (a[0] - x) - a[1]) % p
def times(k, a):
    r = None
    while k: r = add(r, a) if k & 1 else r; a = add(a, a); k >>= 1
    return r
sha = lambda b: hashlib.sha256(b).digest(); mac = lambda k, b: hmac.new(k, b, "sha256").digest()
def der(t, *b): b = b"".join(b); n = len(b); return bytes([t]) + (bytes([n]) if n < 128 else b"\x82" + n.to_bytes(2, "big") if n < 65536 else b"\x83" + n.to_bytes(3, "big")) + b
def num(n): return der(2, n.to_bytes(n.bit_length() // 8 + 1, "big"))
def sign(d, m): k = int.from_bytes(sha(d.to_bytes(32, "big") + m), "big") % q; r = times(k, G)[0] % q; return der(0x30, num(r), num(pow(k, -1, q) * (int.from_bytes(sha(m), "big") + r * d) % q))
# ---- certificates
def spki(d): x, y = times(d, G); return der(0x30, der(0x30, bytes.fromhex("06072a8648ce3d020106082a8648ce3d030107")), der(3, b"\0\4", x.to_bytes(32, "big"), y.to_bytes(32, "big")))
def who(n): return der(0x30, der(0x31, der(0x30, b"\6\3\x55\4\3", der(12, n.encode()))))
def ext(oid, v, critical=b""): return der(0x30, der(6, bytes.fromhex(oid)), critical, der(4, v))
YES = b"\1\1\xff"; HOW = der(0x30, bytes.fromhex("06082a8648ce3d040302"))
def names(*n): return ext("551d11", der(0x30, *(der(0x87 if isinstance(x, bytes) else 0x82, x if isinstance(x, bytes) else x.encode("latin1")) for x in n)))
def ca(*more, critical=YES): return ext("551d13", der(0x30, YES, *more), critical)
def limits(kind, *n): return ext("551d1e", der(0x30, der(kind, *(der(0x30, der(0x87 if isinstance(x, bytes) else 0x82, x if isinstance(x, bytes) else x.encode())) for x in n))), YES)
def cert(name, issuer, d, by, *exts, start="200101000000Z", end="491231235959Z", how=HOW, how2=None, tail=b""):
    t = der(0x30, b"\xa0\3\2\1\2\2\1\7", how, who(issuer), der(0x30, der(23, start.encode()), der(23, end.encode())), who(name), spki(d), der(0xA3, der(0x30, *exts)) if exts else b"", tail); return der(0x30, t, how2 or how, der(3, b"\0", sign(by, t)))
ROOT, MID, LEAF, MID2 = 1111, 2222, 3333, 4444; L = names("localhost"); SIGNS = ext("551d0f", b"\3\2\1\6", YES); ROOTS = [cert("root", "root", ROOT, ROOT, ca(), SIGNS)]; GOOD = [cert("leaf", "root", LEAF, ROOT, L)]
def pem(c): return "-----BEGIN CERTIFICATE-----\n" + base64.encodebytes(c).decode() + "-----END CERTIFICATE-----\n"
# ---- records and keys of TLS 1.3
def vec(n, b): return len(b).to_bytes(n, "big") + b
def msg(kind, b): return bytes([kind]) + vec(3, b)
def rec(kind, b): return bytes([kind, 3, 3]) + vec(2, b)
def expand(s, label, ctx, n=32): return mac(s, struct.pack(">HB", n, len(label) + 6) + b"tls13 " + label + vec(1, ctx) + b"\1")[:n]
class Lane:
    def __init__(self, s): self.s = s; self.key = expand(s, b"key", b""); self.iv = expand(s, b"iv", b"", 12); self.n = 0
    def nonce(self): self.n += 1; return bytes(a ^ b for a, b in zip(self.iv, (self.n - 1).to_bytes(12, "big")))
    def seal(self, kind, data, pad=0): m = data + bytes([kind]) * (kind > 0) + bytes(pad); h = b"\x17\3\3" + struct.pack(">H", len(m) + 16); return h + seal(self.key, self.nonce(), h, m)
    def open(self, r): m = unseal(self.key, self.nonce(), r[:5], r[5:]).rstrip(b"\0"); return m[-1], m[:-1]
    def next(self): return Lane(expand(self.s, b"traffic upd", b""))
class Gone(Exception): pass
def read(s, n):
    b = b""
    while len(b) < n:
        d = s.recv(n - len(b))
        if not d: raise Gone
        b += d
    return b
def record(s): h = read(s, 5); return h + read(s, int.from_bytes(h[3:], "big"))
def parts(b, n=2):
    out = {}; i = 0
    while i < len(b): k = int.from_bytes(b[i:i + 2], "big"); z = int.from_bytes(b[i + 2:i + 4], "big"); out[k] = b[i + 4:i + 4 + z]; i += 4 + z
    return out
def secrets(common, log): # client and server while shaking hands, and the one for afterwards
    e = sha(b""); h = mac(expand(mac(bytes(32), bytes(32)), b"derived", e), common); return expand(h, b"c hs traffic", sha(log)), expand(h, b"s hs traffic", sha(log)), mac(expand(h, b"derived", e), bytes(32))
# ---- a server: `k` says where it lies
SECRET = b"\x42" * 32; PAGE = b"HTTP/1.1 200 OK\r\n" + b"x" * 500; BASE = b"\x09" + bytes(31); OPEN = x25519(SECRET, BASE)
def serve(s, k):
    hello = record(s)[5:]; n = hello[38]; session = hello[39:39 + n]; i = 39 + n; i += 2 + int.from_bytes(hello[i:i + 2], "big"); e = parts(hello[i + 4:]); chance = hello[6:38]
    if k.get("old"): return older(s, k, hello, chance)
    share = e[51][6:38]; mine = k.get("share", OPEN); log = hello
    def first(rand=None, **o):
        o = {**k, **o}; ex = o.get("first_ext", b"\0\x2b\0\2\3\4" + b"\0\x33" + vec(2, o.get("group", b"\0\x1d") + (vec(2, mine) if not rand else b"")))
        return msg(2, o.get("legacy", b"\3\3") + (rand or o.get("random", b"R" * 32)) + vec(1, o.get("session", session)) + o.get("suite", b"\x13\3") + o.get("squeeze", b"\0") + vec(2, ex))
    AGAIN = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")
    if "before" in k: s.sendall(k["before"])
    for g in k.get("again", ()):
        m = first(AGAIN, group=g); s.sendall(rec(22, m)); hello = record(s)
        if hello[0] != 22: hello = record(s)
        log = msg(254, sha(log)) + m + hello[5:]
    sh = first(); log += sh; c, sv, master = secrets(x25519(SECRET, share), log); out, inn = Lane(sv), Lane(c); s.sendall(rec(22, sh + k.get("behind_first", b"")) + k.get("ccs", rec(20, b"\1")))
    certs = k.get("certs", GOOD); ms = {"ee": msg(8, b"\0\0"), "cert": msg(11, b"\0" + vec(3, b"".join(vec(3, x) + vec(2, e) for x, e in zip(certs, k.get("extra", ()) or [b""] * len(certs)))))}; flight = k.get("flight", ("ee", "cert", "verify", "fin")); sent = []
    for f in flight:
        if f == "verify": m = msg(15, k.get("scheme", b"\4\3") + vec(2, sign(k.get("signer", LEAF), b" " * 64 + k.get("words", b"TLS 1.3, server CertificateVerify") + b"\0" + sha(log))))
        elif f == "fin": m = msg(20, mac(expand(sv, b"finished", b""), sha(log))[:k.get("fin_len", 32)]); m = bytes(m[:-1]) + bytes([m[-1] ^ k.get("fin_flip", 0)])
        elif f in ms: m = ms[f]
        elif isinstance(f, tuple): sent.append(f); continue
        else: m = f
        log += m; sent.append((22, m))
    if k.get("open"): s.sendall(b"".join(rec(a, b) for a, b in sent))
    elif "cut" in k:
        b = b"".join(m for _, m in sent); n = k["cut"]; s.sendall(b"".join(out.seal(22, b[i:i + n]) + (k.get("between", b"") if i + n < len(b) else b"") for i in range(0, len(b), n)))
    else: s.sendall(b"".join(out.seal(*f) for f in sent))
    out = Lane(expand(master, b"s ap traffic", sha(log))); after = Lane(expand(master, b"c ap traffic", sha(log))); got = b""; asked = b""
    def hear(inn):
        while True:
            r = record(s)
            if r[0] == 20: continue
            if r[0] != 23: raise Gone
            return inn.open(r)
    kind, m = hear(inn)
    if kind != 22 or m != msg(20, mac(expand(c, b"finished", b""), sha(log))): raise Gone
    k["in"] = True
    while b"\r\n\r\n" not in asked: kind, m = hear(after); asked += m if kind == 23 else b""
    for what in k.get("after", ((23, PAGE), (21, b"\1\0"))):
        if what == "next": out = out.next()
        elif isinstance(what, bytes): s.sendall(what)
        elif what == "twice": x = out.seal(23, PAGE); s.sendall(x + x)
        elif what == "close": s.shutdown(1)
        elif what == "gap": out.n += 1
        elif isinstance(what, float): time.sleep(what)
        else: s.sendall(out.seal(*what))
    try:
        while True:
            kind, m = hear(after); k.setdefault("heard", []).append((kind, m))
            if m[:1] == b"\x18" and kind == 22: after = after.next()
    except (Gone, OSError): pass
def older(s, k, hello, chance): # TLS 1.2
    log = hello; rand = k.get("random", b"R" * 32); prf = lambda sec, seed, n: b"".join(mac(sec, a + seed) for a in spread(sec, seed, n))[:n]
    def spread(sec, seed, n):
        a = seed
        for _ in range(-(-n // 32)): a = mac(sec, a); yield a
    ex = {"ems": b"\0\x17\0\0", "no": b""}[k.get("bound", "ems")]; ske = b"\3\0\x1d" + vec(1, k.get("share", OPEN)) if "curve" not in k else k["curve"]; flight = k.get("flight", ("hello", "cert", "ske", "done")); data = b""
    for f in flight:
        m = {"hello": lambda: msg(2, b"\3\3" + rand + b"\0" + k.get("suite", b"\xcc\xa9") + b"\0" + vec(2, ex + k.get("more", b""))), "cert": lambda: msg(11, vec(3, b"".join(vec(3, c) for c in k.get("certs", GOOD)))),
            "ske": lambda: msg(12, ske + b"\4\3" + vec(2, sign(k.get("signer", LEAF), (chance if "stale" not in k else b"o" * 32) + rand + ske))), "done": lambda: msg(14, b"")}.get(f, lambda: f)(); log += m; data += m
    s.sendall(rec(22, data)); m = record(s); share = None
    if m[0] != 22: raise Gone
    log += m[5:]; common = x25519(SECRET, m[10:42]); master = prf(common, b"extended master secret" + sha(log), 48) if ex else prf(common, b"master secret" + chance + rand, 48); keys = prf(master, b"key expansion" + rand + chance, 88)
    ck, sk, ci, si = keys[:32], keys[32:64], keys[64:76], keys[76:]; ns = nc = 0; nonce = lambda iv, n: bytes(a ^ b for a, b in zip(iv, n.to_bytes(12, "big")))
    def put(kind, b): nonlocal ns; x = seal(sk, nonce(si, ns), struct.pack(">QBHH", ns, kind, 0x303, len(b)), b); ns += 1; return rec(kind, x)
    def get(): nonlocal nc; r = record(s); x = unseal(ck, nonce(ci, nc), struct.pack(">QBHH", nc, r[0], 0x303, len(r) - 21), r[5:]); nc += 1; return r[0], x
    assert record(s) == rec(20, b"\1"); kind, f = get(); assert f == msg(20, prf(master, b"client finished" + sha(log), 12)); log += f; fin = msg(20, prf(master, b"server finished" + sha(log), 12))
    fin = fin[:-1] + bytes([fin[-1] ^ k.get("fin_flip", 0)]); s.sendall({"ok": lambda: rec(20, b"\1") + put(22, fin), "no ccs": lambda: put(22, fin), "in the clear": lambda: rec(22, fin), "clear, then ccs": lambda: rec(22, fin) + rec(20, b"\1"), "two ccs": lambda: rec(20, b"\1") * 2 + put(22, fin)}[k.get("end", "ok")]())
    if get()[0] != 23: raise Gone
    k["in"] = True; s.sendall(b"".join(put(*f) for f in k.get("after", ((23, PAGE), (21, b"\1\0")))))
    if "close" in k: s.shutdown(1)
    try:
        while True: k.setdefault("heard", []).append(get())
    except (Gone, OSError): pass
def ok(what, cond, info=""):
    global done
    done += 1
    if not cond: bad.append(f"{what}: {info}"); print("FAILED", what, info, flush=True)
def build(name): subprocess.run([fang, "build", mode, "--quiet", *allow, f"{here}/{name}.fang", "-o", f"{tmp}/{name}{X}"], check=True); return f"{tmp}/{name}{X}"
with cf.ThreadPoolExecutor(2) as ex: client, server = ex.map(build, ("tls_client", "https_server"))
def visit(a):
    what, want, k = a; k = dict(k); l = socket.create_server(("127.0.0.1", 0)); roots = k.get("roots", ROOTS); f = f"{tmp}/{abs(hash(what))}.pem"; open(f, "w").write("".join(map(pem, roots)))
    def go():
        s = l.accept()[0]; s.settimeout(4)
        try: serve(s, k)
        except (Gone, OSError): pass
        except AssertionError as e: k["broken"] = e
        s.close()
    t = threading.Thread(target=go, daemon=True); t.start()
    t0 = time.time(); r = subprocess.run([client, str(l.getsockname()[1]), *k.get("args", ())], capture_output=True, text=True, timeout=60, env={**os.environ, "SSL_CERT_FILE": f}); k["took"] = time.time() - t0; t.join(20); l.close(); return what, want, r, k
FINE = f"HTTP/1.1 200 OK 500 {120 * 500} "; cases = []
def good(what, want=FINE, **k): cases.append((what, ("=", want), k))
def refused(what, **k): cases.append((what, ("ERR", k.pop("says", "")), k))
def breaks(what, says, *after, **k): cases.append((what, ("end", says), {"after": after, **k}))
TICKET = msg(4, b"\0\0\x0e\x10abcd" + vec(1, b"n") + vec(2, b"t" * 40) + b"\0\0"); BYE = (21, b"\1\0"); NEW = msg(24, b"\0"); ASK = msg(24, b"\1")
good("an honest server"); good("tickets", after=((22, TICKET), (22, TICKET * 2), (23, PAGE), BYE)); good("a ticket in parts", after=((22, TICKET[:9]), (22, TICKET[9:]), (23, PAGE), BYE)); good("new keys", after=((22, NEW), "next", (23, PAGE), BYE)); good("new keys for both", after=((22, ASK), "next", (23, PAGE), BYE))
good("no change of cipher spec", ccs=b""); good("padding", after=((23, PAGE, 300), BYE)); good("a flight in small parts", cut=50); good("ccs between parts of a message", cut=300, between=rec(20, b"\1")); good("empty records", after=((23, b""), (23, b""), (23, PAGE), BYE))
# left out, doubled, in another order
E_, C_, V_, F_ = "ee", "cert", "verify", "fin"
for name, f in (("no extensions", (C_, V_, F_)), ("no certificate", (E_, V_, F_)), ("no proof", (E_, C_, F_)), ("neither certificate nor proof", (E_, F_)), ("nothing but the end", (F_,)), ("proof first", (E_, V_, C_, F_)), ("certificate twice", (E_, C_, C_, V_, F_)), ("proof twice", (E_, C_, V_, V_, F_)), ("extensions twice", (E_, E_, C_, V_, F_)),
    ("end before the proof", (E_, C_, F_, V_)), ("a ticket too early", (E_, C_, V_, TICKET, F_)), ("new keys too early", (E_, C_, V_, NEW, F_)), ("a hello inside", (E_, msg(2, bytes(40)), C_, V_, F_)), ("an unknown message", (E_, msg(99, b""), C_, V_, F_)), ("data too early", (E_, C_, V_, (23, PAGE), F_)),
    ("data before the certificate", (E_, (23, PAGE), C_, V_, F_)), ("an empty message part", (E_, (22, b""), C_, V_, F_)), ("a record of zeros", (E_, (0, bytes(9)), C_, V_, F_)), ("an enormous message", (E_, b"\x0b\xff\xff\xff" + bytes(300), C_, V_, F_)), ("a certificate asked for twice", (E_, msg(13, b"\0\0\0"), msg(13, b"\0\0\0"), C_, V_, F_))): refused(name, flight=f)
refused("in the clear", open=True); refused("all of it in one record with the hello", behind_first=msg(8, b"\0\0")); refused("a wrong end", fin_flip=1); refused("a short end", fin_len=31); refused("another key", signer=MID, says="does not have the key"); refused("words of a client", words=b"TLS 1.3, client CertificateVerify"); refused("SHA-1", scheme=b"\2\3"); refused("old RSA", scheme=b"\4\1"); refused("another curve", scheme=b"\5\3"); refused("no certificates", certs=[])
# the first message
for name, k in (("downgraded to 1.2", dict(old=1, random=b"R" * 24 + b"DOWNGRD\1")), ("downgraded to 1.1", dict(old=1, random=b"R" * 24 + b"DOWNGRD\0")), ("no version", dict(first_ext=b"")), ("version 1.1", dict(legacy=b"\3\2", first_ext=b"")), ("a suite not offered", dict(suite=b"\x13\2")), ("a suite of 1.2", dict(suite=b"\xcc\xa9")), ("another session", dict(session=b"s" * 32)), ("compressed", dict(squeeze=b"\1")), ("a group not offered", dict(group=b"\0\x19")), ("a group without our key", dict(group=b"\0\x17")),
    ("a short key", dict(share=OPEN[:31])), ("a long key", dict(share=OPEN + b"\0")), ("again for the key it has", dict(again=(b"\0\x1d",))), ("again for an unknown group", dict(again=(b"\0\x19",))), ("again and again", dict(again=(b"\0\x17", b"\0\x18"))), ("ccs first", dict(before=rec(20, b"\1"))), ("another ccs", dict(ccs=rec(20, b"\2"))), ("data first", dict(before=rec(23, b"abc"))), ("an empty record first", dict(before=rec(22, b""))), ("too long a record", dict(before=b"\x16\3\3\x41\1")), ("not TLS", dict(before=b"HTTP/1.1 400 Bad Request\r\n\r\n"))): refused(name, **k)
for u in (0, 1, P - 1, P, P + 1, 325606250916557431795983626356110631294008115727848805560023387167927233504, 39382357235489614581723060781553021112529911719440698176882885853963445705823): refused(f"a key of low order {u % 1000}", share=u.to_bytes(32, "little"))
# afterwards
breaks("cut off", "broke off", (23, PAGE), "close"); breaks("cut off in a record", "broke off", (23, PAGE), b"\x17\3\3\1\0abc", "close"); breaks("an alert", "alert 80", (23, PAGE), (21, b"\2\x50")); breaks("a goodbye in the clear", "changed", (23, PAGE), rec(21, b"\1\0")); breaks("ccs", "changed", (23, PAGE), rec(20, b"\1")); breaks("twice the same", "changed", "twice"); breaks("one is missing", "changed", (23, PAGE), "gap", (23, PAGE))
for name, m in (("new keys with something behind", NEW + TICKET), ("twice new keys in a record", NEW * 2), ("new keys of kind 2", msg(24, b"\2")), ("long new keys", msg(24, b"\0\0")), ("another hello", msg(2, bytes(40))), ("another end", msg(20, bytes(32))), ("a certificate asked for", msg(13, b"\0\0\0")), ("1.2 starts again", msg(0, b"")), ("an empty part", b"")): breaks(name, "changed", (23, PAGE), (22, m))
breaks("data inside a ticket", "changed", (23, PAGE), (22, TICKET[:9]), (23, PAGE), (22, TICKET[9:]), BYE); breaks("too much in a record", "changed", (23, PAGE), (23, b"x" * 16385), BYE); breaks("old keys go on", "changed", (23, PAGE), (22, NEW), (23, PAGE)); cases += [(n, ("none", "changed"), dict(flight=(E_, C_, V_, F_, m))) for n, m in (("end twice", F_), ("new keys with the keys of the handshake", NEW), ("a ticket with the keys of the handshake", TICKET))]
breaks("a record of zeros later", "changed", (23, PAGE), (0, bytes(9)))
# TLS 1.2
O = dict(old=1); good("1.2", **O); good("1.2 without the longer master secret", bound="no", **O); H_, S_, D_ = "hello", "ske", "done"
for name, k in (("no certificate", dict(flight=(H_, S_, D_))), ("no key", dict(flight=(H_, C_, D_))), ("no done", dict(flight=(H_, C_, S_, S_))), ("only done", dict(flight=(H_, D_))), ("certificate twice", dict(flight=(H_, C_, C_, S_, D_))), ("another key", dict(signer=MID)), ("an old signature", dict(stale=1)), ("zeros", dict(share=bytes(32))), ("a curve written out", dict(curve=b"\1" + bytes(60))), ("a curve not offered", dict(curve=b"\3\0\x19" + vec(1, b"\4" + bytes(132)))),
    ("RSA without its own keys", dict(suite=b"\0\x2f")), ("a suite of 1.3", dict(suite=b"\x13\3")), ("no ccs", dict(end="no ccs")), ("end in the clear", dict(end="in the clear")), ("ccs after the end", dict(end="clear, then ccs")), ("two ccs", dict(end="two ccs")), ("a wrong end", dict(fin_flip=1))): refused("1.2: " + name, **O, **k)
breaks("1.2: cut off", "broke off", (23, PAGE), close=1, **O); breaks("1.2: a certificate later", "changed", (23, PAGE), (22, msg(11, b"\0\0\0")), **O)
# certificates
def chain(what, fine, *certs, **k): (good if fine else refused)("certificate: " + what, certs=list(certs), **k) if fine else refused("certificate: " + what, certs=list(certs), **{"says": "certificate", **k})
def leaf(*e, **k): return cert("leaf", "mid", LEAF, MID, *(e or (L,)), **k)
def mid(*e, **k): return cert("mid", "root", MID, ROOT, *(e or (ca(), SIGNS)), **k)
def one(*e, **k): return cert("leaf", "root", LEAF, ROOT, *e, **k)
chain("through another", True, leaf(), mid()); chain("no more below: fine", True, leaf(), mid(ca(num(0)), SIGNS)); below = [leaf(), cert("mid", "top", MID, MID2, ca(), SIGNS)]
for name, n, fine in (("0", num(0), False), ("1", num(1), True), ("0 with a zero in front", b"\2\2\0\0", False), ("nothing", b"\2\0", False), ("below zero", b"\2\1\xff", False), ("much", b"\2\2\1\0", True)): chain("how many below: " + name, fine, *below, cert("top", "root", MID2, ROOT, ca(n), SIGNS))
chain("is no authority", False, leaf(), mid(ext("551d13", der(0x30), YES), SIGNS)); chain("says nothing about being one", False, leaf(), mid(SIGNS)); chain("a limit without being one", False, leaf(), mid(ext("551d13", der(0x30, num(3)), YES), SIGNS)); chain("may not sign", False, leaf(), mid(ca(), ext("551d0f", b"\3\2\7\x80", YES)))
chain("first a yes, then a no", False, leaf(), mid(ca(), ext("551d13", der(0x30), YES), SIGNS)); chain("first a no, then a yes", False, leaf(), mid(ext("551d0f", b"\3\2\7\x80", YES), ca(), SIGNS)); chain("names twice", False, one(names("other.org"), L)); chain("four parts in an extension", False, one(L, der(0x30, b"\6\3\x2a\3\4", YES, der(4, b""), der(4, b"")))); chain("critical is no yes or no", False, one(L, ext("2a0304", b"", b"\2\1\1")))
chain("unknown and critical", False, one(L, ext("2a0304", b"\5\0", YES))); chain("unknown", True, one(L, ext("2a0304", b"\5\0"))); chain("not finished (CT)", False, one(L, ext("2b06010401d679020403", b"\5\0", YES))); chain("unknown and critical above", False, leaf(), mid(ca(), SIGNS, ext("2a0304", b"\5\0", YES)))
chain("for e-mail", False, one(L, ext("551d25", der(0x30, der(6, bytes.fromhex("2b06010505070304")))))); chain("above only for e-mail", False, leaf(), mid(ca(), SIGNS, ext("551d25", der(0x30, der(6, bytes.fromhex("2b06010505070304")))))); chain("only to sign others", False, one(L, SIGNS))
chain("over", False, one(L, end="200102000000Z"), says="expired"); chain("not yet", False, one(L, start="480101000000Z"), says="not valid yet"); chain("above is over", False, leaf(), mid(ca(), SIGNS, end="200102000000Z")); chain("a date without Z", False, one(L, end="491231235959+")); chain("month 13", False, one(L, end="491331235959Z"))
chain("other kinds of signature inside and outside", False, one(L, how2=der(0x30, bytes.fromhex("06082a8648ce3d040303")))); chain("something behind it", False, one(L) + b"\0"); chain("something behind it inside", False, der(0x30, one(L)[4:], b"\5\0")); chain("signed by itself", False, cert("leaf", "leaf", LEAF, LEAF, L), says="by the server itself"); chain("signed by the wrong one", False, cert("leaf", "root", LEAF, MID, L))
x = bytearray(one(L)); x[-1] ^= 1; chain("a wrong signature", False, bytes(x)); chain("an unknown one above", False, leaf(), cert("mid", "nobody", MID, MID, ca(), SIGNS)); chain("above is missing", False, leaf()); chain("the root sent along", True, leaf(), mid(), ROOTS[0]); chain("a false root sent along", False, leaf(), cert("mid", "root", MID, MID2, ca(), SIGNS), cert("root", "root", MID2, MID2, ca(), SIGNS))
chain("a circle", False, cert("leaf", "a", LEAF, MID, L), cert("a", "b", MID, MID2, ca(), SIGNS), cert("b", "a", MID2, MID, ca(), SIGNS)); chain("many of one name", False, cert("leaf", "a", LEAF, MID, L), *(cert("a", "a", MID, MID, ca(num(100 + i)), SIGNS) for i in range(15))); chain("seventeen", False, *([one(L)] * 17)); chain("too old a root", False, one(L), roots=[cert("root", "root", ROOT, ROOT, ca(), SIGNS, end="200102000000Z")])
for n, fine in (("LOCALHOST", True), ("localhost\0.evil.org", False), ("localhost.evil.org", False), ("*", False), ("*.localhost", False), ("local*", False), ("*ocalhost", False), ("localhost.", False), ("", False), ("\x1b[2Jevil", False)): chain(f"the name {n!r}", fine, one(names(n)))
chain("only a common name", False, cert("localhost", "root", LEAF, ROOT)); chain("only an address", False, one(names(b"\x7f\0\0\1")))
for name, l, fine in (("only here", limits(0xA0, "localhost"), True), ("only elsewhere", limits(0xA0, "other.org"), False), ("not here", limits(0xA1, "localhost"), False), ("nowhere", limits(0xA1, ""), False), ("only below", limits(0xA0, ".localhost"), False), ("another kind", ext("551d1e", der(0x30, der(0xA0, der(0x30, der(0x86, b"a")))), YES), False), ("damaged", ext("551d1e", b"\x30\x05\xa0", YES), False)): chain("limits above: " + name, fine, leaf(), mid(ca(), SIGNS, l))
big = [cert("leaf", "mid", LEAF, MID, names("localhost", *["aa"] * 20000)), mid(ca(), SIGNS, limits(0xA1, *["bb"] * 11000))]; chain("more names and limits than anybody needs", False, *big, cut=16000); chain("twenty names and ten limits", True, leaf(names("localhost", *(f"a{i}" for i in range(20)))), mid(ca(), SIGNS, limits(0xA1, *(f"b{i}" for i in range(10)))), cut=9000)
chain("thousands of extensions", False, one(L, *(ext("2a03%02x%02x" % (i >> 7, i & 127), b"") for i in range(9000))), cut=16000)
# the word of an authority about each certificate (std/revoked; the rest of that is in revoked_test.py)
def word(by, name, about, state):
    h = lambda b: der(4, hashlib.sha1(b).digest()); t = time.strftime("%Y%m%d%H%M%SZ", time.gmtime()).encode()
    d = der(0x30, der(0xA1, who(name)), der(24, t), der(0x30, der(0x30, der(0x30, der(0x30, bytes.fromhex("06052b0e03021a0500")), h(who(name)), h(spki(by)[26:]), num(about)), der(0xA1, der(24, t)) if state else b"\x80\0", der(24, t))))
    return der(0x30, b"\x0a\1\0", der(0xA0, der(0x30, bytes.fromhex("06092b0601050507300101"), der(4, der(0x30, d, HOW, der(3, b"\0", sign(by, d)))))))
def status(w): return b"\1" + vec(3, w)
def e13(w): return b"\0\5" + vec(2, status(w))
two = [leaf(), mid()]; yes, no = word(ROOT, "root", 7, 0), word(ROOT, "root", 7, 1); own, own_no = word(MID, "mid", 7, 0), word(MID, "mid", 7, 1)
good("words: both good", certs=two, extra=[e13(own), e13(yes)]); refused("words: the server's", certs=two, extra=[e13(own_no), b""], says="the certificate was revoked"); refused("words: in between", certs=two, extra=[e13(own), e13(no)], says="in between was revoked"); good("words: about the wrong one", certs=two, extra=[e13(no), e13(own_no)]); good("words: with others", certs=two, extra=[b"\0\x12\0\2ab" + e13(own), b""])
for name, e in (("twice", e13(own) * 2), ("of another kind", b"\0\5" + vec(2, b"\2" + vec(3, own))), ("too short", b"\0\5\0\2\1\0"), ("with something behind", b"\0\5" + vec(2, status(own) + b"x")), ("longer than there is", b"\0\5\xff\xff\1"), ("half a head", b"\0")): refused("words: " + name, certs=two, extra=[e, b""], says="cannot be read")
SAYS = dict(more=b"\0\5\0\0", **O); W = msg(22, status(own_no)); good("1.2: words that do not come", **SAYS); good("1.2: a good word", certs=two, flight=(H_, C_, msg(22, status(own)), S_, D_), **SAYS); refused("1.2: a bad word", certs=two, flight=(H_, C_, W, S_, D_), says="the certificate was revoked", **SAYS)
for name, f, k in (("unannounced", (H_, C_, W, S_, D_), O), ("twice", (H_, C_, msg(22, status(own)), W, S_, D_), SAYS), ("before the certificate", (H_, W, C_, S_, D_), SAYS), ("after the key", (H_, C_, S_, W, D_), SAYS), ("empty", (H_, C_, msg(22, b""), S_, D_), SAYS), ("of another kind", (H_, C_, msg(22, b"\2" + vec(3, own)), S_, D_), SAYS), ("with something behind", (H_, C_, msg(22, status(own) + b"x"), S_, D_), SAYS)): refused("1.2: a word " + name, certs=two, flight=f, **k)
def judge(a):
    what, (how, text), r, k = a; out = r.stdout.strip("\n"); info = (out[:200], r.stderr[:200], k.get("broken", ""))
    if r.returncode or r.stderr or "broken" in k or any(ord(c) < 32 and c != "\n" for c in out): return ok(what, False, info)
    if "more names" in what: ok(what + ": time", k["took"] < 3, k["took"])
    ok(what, out == text if how == "=" else out.startswith("none 0 0 ") and text in out if how == "none" else out.startswith("ERR ") and text in out and "in" not in k if how == "ERR" else out.startswith("HTTP/1.1 200 OK 500 ") and text in out, info)
ex = cf.ThreadPoolExecutor(4)
for a in ex.map(visit, cases): judge(a)
# copies of the program must not use the same keys
if os.name != "nt":
    r = visit(("copies", 0, dict(args=("copies",), after=((23, b"HTTP/1.1 200 OK\r\n"), 1.5, (23, b"x" * 500), BYE)))); said = b"".join(m for kind, m in r[3].get("heard", []) if kind == 23)
    ok("copies", r[2].stdout.split("\n")[:4] == ["false an encrypted connection works only in the program that opened it, not in a copy made by std/work"] * 3 + ["true"] and FINE in r[2].stdout and said == b"still here\r\n" and "broken" not in r[3], (r[2].stdout, r[2].stderr, r[3].get("heard"), r[3].get("broken")))
# ---- a client that lies to std/https
key = pem(GOOD[0]) + "-----BEGIN EC PRIVATE KEY-----\n" + base64.encodebytes(der(0x30, b"\2\1\1", der(4, LEAF.to_bytes(32, "big")), der(0xA0, bytes.fromhex("06082a8648ce3d030107")))).decode() + "-----END EC PRIVATE KEY-----\n"; open(f"{tmp}/server.pem", "w").write(key)
srv = subprocess.Popen([server, f"{tmp}/server.pem", f"{tmp}/server.pem"], stdout=subprocess.PIPE, text=True); port = int(srv.stdout.readline().split()[1]); GET = b"GET /x HTTP/1.1\r\nHost: a\r\nConnection: close\r\n\r\n"
def call(k):
    s = socket.create_connection(("127.0.0.1", port), timeout=10); out = b""
    try:
        def hello(share=True, suites=b"\0\2\x13\3"):
            e = {43: b"\2\3\4", 10: b"\0\4\0\x1d\0\x17", 13: b"\0\2\4\3", 51: vec(2, b"\0\x1d" + vec(2, k.get("share", OPEN)) if share else b"")}; return msg(1, b"\3\3" + b"C" * 32 + b"\0" + suites + b"\1\0" + vec(2, b"".join(struct.pack(">H", a) + vec(2, b) for a, b in e.items())))
        h = hello("again" not in k); log = h; s.sendall(k.get("before", b"") + rec(22, h + k.get("behind_first", b"")))
        if "again" in k:
            m = record(s)[5:]; s.sendall(k.get("middle", b"")); h2 = hello(k["again"] != "no", b"\0\2\x13\1" if k["again"] == "suite" else b"\0\2\x13\3"); log = msg(254, sha(h)) + m + h2; s.sendall(rec(22, h2))
        r = record(s)
        while r[0] == 20: r = record(s)
        if r[0] != 22: return b""
        log += r[5:]; e = parts(r[5 + 4 + 2 + 32 + 1 + 3 + 2:]); c, sv, master = secrets(x25519(SECRET, e[51][4:]), log); inn, out_ = Lane(sv), Lane(c); got = b""
        while not got or len(got) < 4 or not full(got):
            r = record(s)
            if r[0] == 23: got += inn.open(r)[1]
        log += got; fin = msg(20, mac(expand(c, b"finished", b""), sha(log))); ap = Lane(expand(master, b"c ap traffic", sha(log))); inn = Lane(expand(master, b"s ap traffic", sha(log)))
        for w in k.get("say", ("fin", "get")):
            if w == "fin": s.sendall(out_.seal(22, fin))
            elif w == "get": s.sendall(ap.seal(23, GET))
            elif w == "next": ap = ap.next()
            elif isinstance(w, bytes): s.sendall(w)
            else: lane, kind, m = w; s.sendall({"old": out_, "new": ap}[lane].seal(kind, m(fin) if callable(m) else m))
        while True:
            r = record(s)
            if r[0] != 23: continue
            kind, m = inn.open(r)
            if kind == 23: out += m
            if kind == 22: inn = inn.next()
            if kind == 21: return out
    except (Gone, OSError): return out
    finally: s.close()
def full(b):
    i = 0; kind = 0
    while i + 4 <= len(b): kind = b[i]; i += 4 + int.from_bytes(b[i + 1:i + 4], "big")
    return i == len(b) and kind == 20
yes = [("honest", {}), ("again", dict(again=1)), ("ccs", dict(say=(rec(20, b"\1"), "fin", "get"))), ("end in parts", dict(say=(("old", 22, lambda f: f[:7]), ("old", 22, lambda f: f[7:]), "get"))), ("new keys", dict(say=("fin", ("new", 22, ASK), "next", "get"))), ("empty", dict(say=("fin", ("new", 23, b""), "get")))]
no = [("no end", dict(say=("get",))), ("data with the keys of the handshake", dict(say=(("old", 23, GET), "fin"))), ("a wrong end", dict(say=(("old", 22, lambda f: f[:-1] + bytes([f[-1] ^ 1])), "get"))), ("a short end", dict(say=(("old", 22, lambda f: msg(20, f[4:-1])), "get"))), ("an empty end", dict(say=(("old", 22, msg(20, b"")), "get"))), ("end twice", dict(say=("fin", "fin", "get"))), ("end again later", dict(say=("fin", ("new", 22, lambda f: f), "get"))),
    ("end and more in a record", dict(say=(("old", 22, lambda f: f + NEW), "get"))), ("new keys before the end", dict(say=(("old", 22, NEW), "fin", "get"))), ("a hello instead of the end", dict(say=(("old", 22, msg(1, bytes(60))), "fin", "get"))), ("end in the clear", dict(say=(rec(22, msg(20, bytes(32))), "get"))), ("data in the clear", dict(say=("fin", rec(23, GET)))), ("a certificate nobody asked for", dict(say=(("old", 22, msg(11, b"\0\0\0\0")), "fin", "get"))), ("a hello later", dict(say=("fin", ("new", 22, msg(1, bytes(60))), "get"))),
    ("ccs later", dict(say=("fin", rec(20, b"\1"), "get"))), ("new keys and more in a record", dict(say=("fin", ("new", 22, NEW + NEW), "next", "get"))), ("new keys not used", dict(say=("fin", ("new", 22, NEW), "get"))), ("new keys of kind 2", dict(say=("fin", ("new", 22, msg(24, b"\2")), "next", "get"))), ("data inside a message", dict(say=("fin", ("new", 22, NEW[:2]), "get"))), ("too much in a record", dict(say=("fin", ("new", 23, b"GET /x HTTP/1.1\r\nHost: a\r\nConnection: close\r\nX: " + b"x" * 16384 + b"\r\n\r\n")))), ("a record of zeros", dict(say=("fin", ("new", 0, bytes(20)), "get"))),
    ("an empty part", dict(say=("fin", ("new", 22, b""), "get"))), ("ccs first", dict(before=rec(20, b"\1"))), ("two hellos", dict(behind_first=msg(1, bytes(60)))), ("again without a key", dict(again="no")), ("again with another suite", dict(again="suite")), ("zeros as a key", dict(share=bytes(32))), ("a short key", dict(share=OPEN[:31]))]
for (what, k), out in zip(yes + no, ex.map(lambda a: call(a[1]), yes + no)): ok("client: " + what, out.endswith(b"GET /x 0") if (what, k) in yes else b"GET /x" not in out, out[-200:])
ok("the server lives", srv.poll() is None and call({}).endswith(b"GET /x 0")); srv.kill()
if bad: print(f"{len(bad)} of {done} failed", flush=True); os._exit(1)
import shutil; shutil.rmtree(tmp, ignore_errors=True); print(f"{done} checks passed", flush=True); os._exit(0)
