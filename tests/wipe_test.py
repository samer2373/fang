#!/usr/bin/env python3
"""Do secrets stay in memory? tests/wipe.fang does one thing with secrets that this test knows or can work out, and waits. Then all of its memory is
searched from outside for them and for what is made of them: numbers as the library calculates with them, keys spread out, hashes that began with a key.
Each is looked for in pieces of 8 bytes, so a part of one is found too.
usage: wipe_test.py FANG --dev|--release [before] [NAME...]   (Linux; with `before`, for a library without `wipe`, it only tells what it finds)"""
import base64, collections, concurrent.futures as cf, ctypes, ctypes.util, hashlib, os, re, shutil, socket, ssl, struct, subprocess, sys, tempfile, threading, time
here = os.path.dirname(os.path.abspath(__file__)); fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; before = "before" in sys.argv[3:]
if sys.platform != "linux" or not shutil.which("openssl"): print("not here: needs Linux and openssl"); sys.exit(0)
# the cryptography and the servers of another test, which notes here what they calculate
N = {"__file__": f"{here}/tls_lies_test.py", "__name__": "parts"}; argv, sys.argv = sys.argv, [sys.argv[0], fang, mode]
exec(open(f"{here}/tls_lies_test.py", encoding="utf-8").read().split("\ndef ok(")[0], N); sys.argv = argv
tmp = N["tmp"]; noted = threading.local(); plain_mac, plain_x = N["mac"], N["x25519"]
def noting_mac(k, b):
    out = plain_mac(k, b)
    if any(k): getattr(noted, "l", []).extend([("a key of HMAC", k), ("what HMAC gave", out)])
    return out
def noting_x(k, u):
    out = plain_x(k, u)
    if u != N["BASE"]: getattr(noted, "l", []).append(("the common secret", out))
    return out
N["mac"], N["x25519"] = noting_mac, noting_x
text = open(f"{here}/wipe.fang", encoding="utf-8").read()
if before: text = re.sub(r"\n\s*(wipe\(.*\)|k\.wipe\(\))(?=\n)", "", text).replace("read_key_file(a[3])", 'read_key(read_file(a[3]) ?? "")').replace("var out = pbkdf2", "let out = pbkdf2")
open(f"{tmp}/wipe.fang", "w").write(text); exe = f"{tmp}/wipe"
subprocess.run([fang, "build", mode, "--quiet", f"{tmp}/wipe.fang", "-o", exe], check=True)

# ---- the memory of another program
def memory(pid):
    """(name, address, bytes) of all that is there. Of large rooms only the beginning is in use, and the system is asked whether that was all."""
    out = []; maps = []
    for l in open(f"/proc/{pid}/smaps"):
        if m := re.match(r"([0-9a-f]+)-([0-9a-f]+) (\S+) \S+ \S+ \S+\s*(.*)", l): maps.append([int(m[1], 16), int(m[2], 16), m[3], m[4], 0])
        elif l.startswith(("Rss:", "Swap:")): maps[-1][4] += int(l.split()[1]) // 4
    with open(f"/proc/{pid}/mem", "rb", 0) as mem, open(f"/proc/{pid}/pagemap", "rb", 0) as pages:
        for a, b, how, name, used in maps:
            if how[0] != "r" or name.startswith("[v") or not used: continue
            n = min((b - a) >> 12, 1 << 16); pages.seek(a >> 12 << 3); bits = struct.unpack(f"<{n}Q", pages.read(n * 8)); there = [i for i in range(n) if bits[i] >> 62]
            if (b - a) >> 12 > n: assert len(there) >= used, f"{name or 'memory'}: {used} pages in use, {len(there)} of them found"
            i = 0
            while i < len(there):
                j = i
                while j + 1 < len(there) and there[j + 1] == there[j] + 1: j += 1
                at = a + there[i] * 4096; mem.seek(at); size = (there[j] - there[i] + 1) * 4096; data = b""
                while len(data) < size: data += mem.read(size - len(data))
                out.append((name.replace("[stack]", "the stack") or ("the arena" if b - a > 1 << 30 else "the heap"), at, data)); i = j + 1
    return out
def places(mem, piece):
    for name, at, data in mem:
        i = data.find(piece)
        while i >= 0: yield name, at + i; i = data.find(piece, i + 1)
def found(mem, secrets, size=8):
    """What of these is there: {name: places}"""
    out = collections.defaultdict(dict)
    for name, s in dict.fromkeys(secrets):
        for i in range(0, len(s) - size + 1, size):
            if len(set(s[i:i + size])) < min(5, size - 2): continue
            for where, at in places(mem, s[i:i + size]): out[name][at - i] = where
    return {k: sorted(v.items()) for k, v in out.items()}

# ---- what the library makes of a secret
K = [int(x, 16) for x in re.findall(r"0x([0-9a-f]{8})\b", re.search(r"const __K: .*?\]\n", open(f"{here}/../std/crypto.fang").read(), re.S)[0])]; START = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]; M = 0xFFFFFFFF
def block(h, b): # one step of SHA-256, whose numbers the library keeps
    w = list(struct.unpack(">16I", b)); r = lambda x, n: (x >> n | x << 32 - n) & M
    for i in range(16, 64): w.append((w[-16] + (r(w[-15], 7) ^ r(w[-15], 18) ^ w[-15] >> 3) + w[-7] + (r(w[-2], 17) ^ r(w[-2], 19) ^ w[-2] >> 10)) & M)
    a, b_, c, d, e, f, g, h_ = h
    for i in range(64):
        t = (h_ + (r(e, 6) ^ r(e, 11) ^ r(e, 25)) + (e & f ^ ~e & M & g) + K[i] + w[i]) & M; u = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + (a & b_ ^ a & c ^ b_ & c)) & M; a, b_, c, d, e, f, g, h_ = (t + u) & M, a, b_, c, (d + t) & M, e, f, g
    return [(x + y) & M for x, y in zip(h, (a, b_, c, d, e, f, g, h_))]
assert block(START, b"\x80" + bytes(63)) == list(struct.unpack(">8I", hashlib.sha256(b"").digest()))
def hashed(name, key):
    """A key of HMAC: itself, with the two pads, and the state after each."""
    k = key if len(key) <= 64 else hashlib.sha256(key).digest(); out = [(name, key)]
    for pad in (0x36, 0x5c):
        x = bytes(b ^ pad for b in k); state = block(START, x + bytes([pad]) * (64 - len(k)))
        out += [(name + ", padded", x), (name + ", hashed", struct.pack("<8I", *state)), (name + ", hashed", struct.pack(">8I", *state))]
    return out
def box():
    p = q = 1; s = [0] * 256
    while True:
        p = p ^ p << 1 & 255 ^ (0x1B if p & 128 else 0); q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 255; q ^= 9 if q & 128 else 0
        s[p] = q ^ (q << 1 | q >> 7) & 255 ^ (q << 2 | q >> 6) & 255 ^ (q << 3 | q >> 5) & 255 ^ (q << 4 | q >> 4) & 255 ^ 0x63
        if p == 1: s[0] = 0x63; return s
BOX = box()
def spread(key): # AES-128: the keys of the rounds
    w = [key[i:i + 4] for i in range(0, 16, 4)]; c = 1
    for i in range(4, 44):
        t = w[-1]
        if i % 4 == 0: t = bytes(BOX[x] for x in t[1:] + t[:1]); t = bytes([t[0] ^ c]) + t[1:]; c = c << 1 ^ (0x11B if c & 128 else 0)
        w.append(bytes(a ^ b for a, b in zip(w[-4], t)))
    return [b"".join(w[i:i + 4]) for i in range(0, 44, 4)]
assert spread(bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c"))[10].hex() == "d014f9a8c9ee2589e13f0cc8b6630ca6"
def planes(r): # the same as the library has them, bit by bit for four blocks at a time
    b = r * 4; return b"".join(sum((b[g * 8 + j] >> i & 1) << g * 8 + j for g in range(8) for j in range(8)).to_bytes(8, "little") for i in range(8))
def key_of(suite, name, k): return [(name, k)] + ([(name + ", key of a round", r) for r in spread(k)] if suite == "aes" else [])
def number(name, x, n, m=None, more=()):
    """A number below m: its bytes, its words, and in the form of Montgomery."""
    out = [(name, x.to_bytes(n, "big")), (name + ", as words", x.to_bytes(n, "little"))]
    if m: out.append((name + ", to calculate with", ((x << 8 * n) % m).to_bytes(n, "little")))
    return out + [(name + ", plus the order", (y % (1 << 8 * n)).to_bytes(n, "little")) for y in more]
q = N["q"]
def curve_key(d, e, sig):
    """The key and, from a signature, the number that must never be known."""
    r, s = sig; k = pow(s, -1, q) * (e + r * d) % q; assert N["times"](k, N["G"])[0] % q == r
    return number("the private key", d, 32, q) + number("the nonce of the signature", k, 32, q, (k + q, k + 2 * q)) + number("1 / the nonce", pow(k, -1, q), 32, q)
def der(b, at=0):
    """(kind, contents, where the next begins)"""
    n = b[at + 1]; at += 2
    if n > 127: k = n - 128; n = int.from_bytes(b[at:at + k], "big"); at += k
    return b[at:at + n], at + n
def numbers(b):
    out = []; at = 0
    while at < len(b): x, at = der(b, at); out.append(int.from_bytes(x, "big"))
    return out
def word(seed, n):
    out = bytearray()
    for _ in range(n): seed = seed * 1103515245 + 12345 & 0x7FFFFFFF; out.append(97 + (seed >> 16) % 26)
    return bytes(out)

# the secret that a public number of X25519 belongs to, whoever has it: every place is tried
try:
    C = ctypes.CDLL(ctypes.util.find_library("crypto")); C.EVP_PKEY_new_raw_private_key.restype = ctypes.c_void_p; C.EVP_PKEY_new_raw_private_key.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t); C.EVP_PKEY_get_raw_public_key.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p); C.EVP_PKEY_free.argtypes = (ctypes.c_void_p,)
    def public(s):
        k = C.EVP_PKEY_new_raw_private_key(1034, None, s, 32); b = ctypes.create_string_buffer(32); n = ctypes.c_size_t(32); C.EVP_PKEY_get_raw_public_key(k, b, ctypes.byref(n)); C.EVP_PKEY_free(k); return b.raw
    assert public(N["SECRET"]) == N["OPEN"]
except (OSError, TypeError, AttributeError): public = None
def ephemeral(mem, share):
    out = {}; tried = set()
    for name, at, data in mem if public else ():
        for i in range(0, len(data) - 31, 8):
            s = data[i:i + 32]
            if len(set(s)) < 21 or s in tried: continue
            tried.add(s)
            if public(s) == share: out[at + i] = name
    return {"the secret of the exchange": sorted(out.items())} if out else {}

# ---- what is tried
running = []
def start(*a): running.append(subprocess.Popen([exe, *map(str, a)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**os.environ, "SSL_CERT_FILE": f"{tmp}/roots.pem"})); return running[-1]
def run(p):
    """What is in its memory when it waits, and what it says afterwards."""
    end = time.time() + 60
    while p.poll() is None and not open(f"/proc/{p.pid}/syscall").read().startswith("0 0x0 "): # it reads from its input
        assert time.time() < end, "it does not get there"; time.sleep(.01)
    mem = memory(p.pid) if p.poll() is None else []; out, err = p.communicate("\n"); assert not err and p.returncode == 0, (out, err); return mem, out.split("\n")[0]
def look(mem, secrets, big=(), share=None):
    out = found(mem, secrets); out.update(found(mem, big, 64))
    if share: out.update(ephemeral(mem, share))
    return out
SEED = 20270102; WORD = word(SEED, 32); E = int.from_bytes(hashlib.sha256(b"data").digest(), "big")
def t_hmac(): p = start("hmac", SEED); mem, _ = run(p); return look(mem, hashed("the key", WORD))
def t_pbkdf2(): p = start("pbkdf2", SEED); mem, _ = run(p); return look(mem, hashed("the password", WORD) + [("the result", hashlib.pbkdf2_hmac("sha256", WORD, b"salt", 10))])
def t_password(): p = start("password", SEED); mem, said = run(p); assert before or said.startswith("true "); return look(mem, hashed("the password", WORD))
def t_x25519(): p = start("x25519", SEED); mem, _ = run(p); return look(mem, [("the secret", WORD), ("the secret, clamped", bytes([WORD[0] & 248]) + WORD[1:31] + bytes([WORD[31] & 127 | 64]))])
def t_encrypt():
    p = start("encrypt", SEED); mem, said = run(p); text_ = bytes.fromhex(said)[1:]; s = list(struct.unpack("<16I", b"expand 32-byte k" + WORD + text_[:16]))
    for _ in range(10):
        for a, b, c, d in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
            for x, y, z, k in ((a, b, d, 16), (c, d, b, 12), (a, b, d, 8), (c, d, b, 7)): s[x] = s[x] + s[y] & M; v = s[z] ^ s[x]; s[z] = (v << k | v >> 32 - k) & M
    sub = struct.pack("<8I", *s[:4], *s[12:]); nonce = bytes(4) + text_[16:24]; assert N["unseal"](sub, nonce, b"", text_[24:]).startswith(b"a long")
    mem2, said = run(start("decrypt", SEED, "01" + text_.hex())); assert said == "a long message, or is it"
    return look(mem + mem2, [("the key", WORD), ("the key for this message", sub), ("the key of Poly1305", N["chacha"](sub, nonce, 0, bytes(32)))])
KEY = 0x5A17C3D2E4F60718293A4B5C6D7E8F90A1B2C3D4E5F60718293A4B5C6D7E8F91; EC = N["der"](0x30, b"\2\1\1", N["der"](4, KEY.to_bytes(32, "big")), N["der"](0xA0, bytes.fromhex("06082a8648ce3d030107")))
PEM = "-----BEGIN EC PRIVATE KEY-----\n" + base64.encodebytes(EC).decode() + "-----END EC PRIVATE KEY-----\n"; INFILE = [("the text of the file", PEM.split("\n")[1][12:52].encode())]; open(f"{tmp}/key.pem", "w").write(PEM)
def t_sign(): p = start("sign", 0, f"{tmp}/key.pem"); mem, said = run(p); sig = bytes.fromhex(said); return look(mem, curve_key(KEY, E, numbers(der(sig)[0])) + INFILE)
def t_rsa():
    subprocess.run(["openssl", "genrsa", "-traditional", "-out", f"{tmp}/rsa.pem", "2048"], check=True, capture_output=True); t = open(f"{tmp}/rsa.pem").read(); _, n, _, d, a, b, da, db, c = numbers(der(base64.b64decode("".join(t.split("\n")[1:-2])))[0])
    p = start("sign", 0, f"{tmp}/rsa.pem"); mem, said = run(p); s = int(said, 16); x = []
    for name, v, m in (("p", a, 0), ("q", b, 0), ("d mod p-1", da, 0), ("d mod q-1", db, 0), ("1/q", c, a), ("the signature mod p", s % a, a), ("the signature mod q", s % b, b), ("the message mod p", pow(s, 65537, n) % a, a), ("the message mod q", pow(s, 65537, n) % b, b)): x += number(name, v, 128, m)
    return look(mem, x + number("d", d, 256) + [("the text of the file", l.encode()) for l in t.split("\n")[1:-2]])
def traffic(suite, l): # what hangs on the secrets that OpenSSL tells
    out = []
    for name, s in l: k = [N["expand"](s, b"key", b"", 16 if suite == "aes" else 32), N["expand"](s, b"finished", b"")]; out += hashed(name, s) + key_of(suite, name + ": the key", k[0]) + hashed(name + ": the end of the handshake", k[1])
    return out
def told(path): return [(l.split()[0].lower().replace("_", " "), bytes.fromhex(l.split()[2])) for l in open(path) if "TRAFFIC" in l]
def between(port):
    """A door to that port that writes down what goes through: (port, both directions)."""
    l = socket.create_server(("127.0.0.1", 0)); both = (bytearray(), bytearray())
    def pipe(a, b, log):
        try:
            while d := a.recv(65536): log += d; b.sendall(d)
        except OSError: pass
        for x in (a, b):
            try: x.shutdown(2)
            except OSError: pass
    def go():
        while True: k = l.accept()[0]; r = socket.create_connection(("127.0.0.1", port)); [b.clear() for b in both]; threading.Thread(target=pipe, args=(k, r, both[0]), daemon=True).start(); threading.Thread(target=pipe, args=(r, k, both[1]), daemon=True).start()
    threading.Thread(target=go, daemon=True).start(); return l.getsockname()[1], both
def share_of(hello, server): # in the first message of either side
    n = hello[43]; i = 44 + n + (3 if server else 0)
    if not server: i += 2 + int.from_bytes(hello[i:i + 2], "big"); i += 1 + hello[i]
    end = i + 2 + int.from_bytes(hello[i:i + 2], "big"); e = N["parts"](bytes(hello[i + 2:end]))[51]; return e[4:] if server else e[6:38]
open(f"{tmp}/roots.pem", "w").write("".join(map(N["pem"], N["ROOTS"])))
def client(want="[1-9]\\d+ bytes ", **k):
    l = socket.create_server(("127.0.0.1", 0)); door, both = between(l.getsockname()[1]); notes = []
    def go():
        noted.l = notes; s = l.accept()[0]; s.settimeout(20)
        try: N["serve"](s, k)
        except (N["Gone"], OSError): pass
        s.close()
    threading.Thread(target=go, daemon=True).start(); p = start("client", door); mem, said = run(p); assert re.fullmatch(want, said), said
    return look(mem, [x for name, s in notes for x in hashed(name, s)], share=share_of(both[0], False))
ASK = N["msg"](24, b"\1"); BYE = (21, b"\1\0")
def t_client(): return client(after=((23, N["PAGE"]), (22, ASK), "next", (23, N["PAGE"]), BYE))
def t_client_12(): return client(old=1)
def t_client_fails(): return client("ERR .*the first messages were changed.*", fin_flip=1)
def t_client_fails_12(): return client("ERR .*", fin_flip=1, old=1)
def t_client_aes():
    cert = f"{tmp}/server.pem"; d = N["LEAF"]; open(cert, "w").write(N["pem"](N["GOOD"][0]) + "-----BEGIN EC PRIVATE KEY-----\n" + base64.encodebytes(N["der"](0x30, b"\2\1\1", N["der"](4, d.to_bytes(32, "big")), N["der"](0xA0, bytes.fromhex("06082a8648ce3d030107")))).decode() + "-----END EC PRIVATE KEY-----\n")
    s = socket.create_server(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); log = f"{tmp}/aes.log"
    o = subprocess.Popen(["openssl", "s_server", "-accept", f"127.0.0.1:{port}", "-cert", cert, "-key", cert, "-ciphersuites", "TLS_AES_128_GCM_SHA256", "-keylogfile", log, "-www", "-naccept", "1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); o.stdout.readline(); time.sleep(.3)
    try: door, both = between(port); p = start("client", door); mem, said = run(p); assert re.match("[1-9]\\d+ bytes ", said), said
    finally: o.kill()
    l = told(log); assert len(l) >= 4; return look(mem, traffic("aes", l), [("the keys of the rounds, by bits", b"".join(map(planes, spread(N["expand"](s, b"key", b"", 16))))) for _, s in l], share_of(both[0], False))
def t_postgres(wrong=0):
    l = socket.create_server(("127.0.0.1", 0)); notes = []; mac = plain_mac; m = lambda k, b: k + struct.pack(">I", len(b) + 4) + b
    def go():
        k = l.accept()[0]; k.recv(65536); k.sendall(m(b"R", struct.pack(">I", 10) + b"SCRAM-SHA-256\0\0")); first = k.recv(9999); mine = first[first.index(b"n=,r="):]
        said = b"r=" + mine[5:] + b"X,s=" + base64.b64encode(b"salt1234") + b",i=4096"; k.sendall(m(b"R", struct.pack(">I", 11) + said)); last = k.recv(9999)[5:]; salted = hashlib.pbkdf2_hmac("sha256", WORD, b"salt1234", 4096)
        all_ = mine + b"," + said + b"," + last[:last.index(b",p=")]; ck, sk = mac(salted, b"Client Key"), mac(salted, b"Server Key"); notes.extend([("the password", WORD), ("the password, salted", salted), ("the client's key", ck), ("the client's key, hashed", hashlib.sha256(ck).digest()), ("the server's key", sk)])
        k.sendall(m(b"R", struct.pack(">I", 12) + b"v=" + base64.b64encode(mac(sk, all_ + b"!" * wrong))) + m(b"R", bytes(4)) + m(b"Z", b"I")); k.recv(99)
    threading.Thread(target=go, daemon=True).start(); p = start("postgres", SEED, l.getsockname()[1]); mem, said = run(p); assert ("did not prove" in said) if wrong else said == "open", said
    return look(mem, [x for name, s in notes for x in hashed(name, s)])
def t_postgres_fails(): return t_postgres(1)
def t_server():
    cert = f"{tmp}/https.pem"
    open(cert, "w").write(N["pem"](N["cert"]("leaf", "root", KEY, N["ROOT"], N["L"]))); p = start("server", 0, cert, f"{tmp}/key.pem"); door0 = int(p.stdout.readline()); door, both = between(door0); log = f"{tmp}/server.log"; out = collections.defaultdict(list)
    for turn in range(3):
        if os.path.exists(log): os.remove(log)
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.load_verify_locations(f"{tmp}/roots.pem"); c.keylog_filename = log
        with c.wrap_socket(socket.create_connection(("127.0.0.1", door), timeout=20), server_hostname="localhost") as s:
            s.sendall(b"GET / HTTP/1.1\r\nHost: a\r\nConnection: close\r\n\r\n"); got = b""
            while b := s.recv(9999): got += b
            assert got.endswith(b"hello") and s.cipher()[0] == "TLS_CHACHA20_POLY1305_SHA256"
    # somebody who goes away in the middle
    half = f"{tmp}/half.log"; c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.load_verify_locations(f"{tmp}/roots.pem"); c.keylog_filename = half; i, o = ssl.MemoryBIO(), ssl.MemoryBIO(); t = c.wrap_bio(i, o, server_hostname="localhost"); k = socket.create_connection(("127.0.0.1", int(door0)), timeout=20)
    while True:
        try: t.do_handshake(); break
        except ssl.SSLWantReadError:
            if b := o.read(): k.sendall(b)
            i.write(k.recv(65536))
    k.close()
    time.sleep(.5); l = told(log); secrets = traffic("chacha", l) + traffic("chacha", told(half)); lane = N["Lane"](dict(l)["server handshake traffic secret"]); b = bytes(both[1]); i = 0; flight = b""; hello = None; first = bytes(both[0]); ch = first[5:5 + int.from_bytes(first[3:5], "big")]
    while i < len(b) and len(flight) < 4 or not flight.startswith(b"\x08") or b"\x14\0\0\x20" not in flight:
        r = b[i:i + 5 + int.from_bytes(b[i + 3:i + 5], "big")]; i += len(r)
        if r[0] == 22: hello = r[5:]
        if r[0] == 23: flight += lane.open(r)[1]
    log_ = ch + hello; i = 0
    while flight[i] != 15: n = 4 + int.from_bytes(flight[i + 1:i + 4], "big"); log_ += flight[i:i + n]; i += n
    sig = flight[i + 8:i + 4 + int.from_bytes(flight[i + 1:i + 4], "big")]; e = int.from_bytes(hashlib.sha256(b" " * 64 + b"TLS 1.3, server CertificateVerify\0" + hashlib.sha256(log_).digest()).digest(), "big")
    mem = memory(p.pid); p.kill(); out = look(mem, secrets + curve_key(KEY, e, numbers(der(sig)[0])) + INFILE, share=share_of(both[1], True))
    # a server needs its key as long as it runs: once as it signs with it, once as it was in the file, for the program that starts again after a crash
    for name in ("the private key", "the text of the file"):
        if len({at for at, _ in out.get(name, ())}) == 1 and not before: del out[name]
        else: out.setdefault(name, [(0, "nowhere")])
    return out
bad = 0; tests = {k[2:]: f for k, f in list(globals().items()) if k.startswith("t_") and (k[2:] in sys.argv[3:] or not set(sys.argv[3:]) - {"before"})}
def one(a):
    try: return a[0], a[1]()
    except Exception as e: return a[0], {"it did not work": [(0, repr(e))]}
with cf.ThreadPoolExecutor(3) as ex:
    for name, out in ex.map(one, tests.items()):
        for what, at in out.items():
            bad += 1; where = collections.Counter(re.sub(r",.*", "", w) if len(at) > 3 else w for _, w in at); print(f"{'found' if before else 'FAILED'} {name}: {what} ({len(at)} places: {', '.join(f'{w} {n} times' if n > 1 else w for w, n in where.most_common(4))})", flush=True)
        if not out: print(f"{name}: nothing found", flush=True)
for p in running: p.kill()   # (one that is over already does not mind)
shutil.rmtree(tmp, ignore_errors=True)
if bad and not before: sys.exit(1)
print(f"{len(tests) if not before else bad} {'checks passed' if not before else 'kinds of secrets found'}"); sys.stdout.flush(); os._exit(0)
