#!/usr/bin/env python3
"""Certificates that were revoked: what the server sends along (OCSP), lists that are fetched (CRL), and the files of upki. The authorities, servers and lists
are made here, on 127.0.0.1, with openssl. usage: revoked_test.py FANG --dev|--release [ALLOW]"""
import concurrent.futures as cf, hashlib, http.server, os, random, re, shutil, struct, subprocess, sys, tempfile, threading, time
if not shutil.which("openssl"): print("skipped: no openssl"); sys.exit(0)
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-revoked-"); X = ".exe" if os.name == "nt" else ""
allow = ["--allow", sys.argv[3]] if len(sys.argv) > 3 else []; done = 0; bad = []; rnd = random.Random(7); NOW = int(time.time()); DAY = 86400
def sh(*a, data=None): return subprocess.run(a, input=data, capture_output=True, check=True).stdout
def ok(what, cond, info=""):
    global done; done += 1
    if not cond: bad.append(f"{what}: {info}"); print("FAILED", what, info, flush=True)
sh(fang, "build", mode, "--quiet", *allow, f"{here}/revoked_client.fang", "-o", f"{tmp}/client{X}")
subprocess.run([fang, "build", mode, "--quiet", f"{here}/revoked_probe.fang", "-o", f"{tmp}/probe{X}"], check=True, env={**os.environ, "FANG_INSIDE": "1"})
# ---- certificates, answers and lists, byte by byte
def der(k, *parts):
    b = b"".join(parts); n = len(b); return bytes([k]) + (bytes([n]) if n < 128 else bytes([128 + (n.bit_length() + 7) // 8]) + n.to_bytes((n.bit_length() + 7) // 8, "big")) + b
seq = lambda *p: der(0x30, *p)
def oid(s):
    v = [int(x) for x in s.split(".")]; out = bytes([v[0] * 40 + v[1]])
    for x in v[2:]: out += bytes(([x >> i & 127 | 128 for i in range(28, 0, -7) if x >> i]) + [x & 127])
    return der(6, out)
def num(n): return der(2, n.to_bytes(n.bit_length() // 8 + 1, "big"))
def when(t): return der(0x18, time.strftime("%Y%m%d%H%M%SZ", time.gmtime(t)).encode())
name = lambda s: seq(der(0x31, seq(oid("2.5.4.3"), der(12, s.encode())))); ext = lambda o, v, hard=False: seq(oid(o), der(1, b"\xff") if hard else b"", der(4, v))
class Key:
    def __init__(k, kind="ec"):
        k.file = tempfile.mktemp(dir=tmp); k.rsa = kind == "rsa"
        sh("openssl", "genpkey", "-algorithm", *(["RSA", "-pkeyopt", "rsa_keygen_bits:2048"] if k.rsa else ["EC", "-pkeyopt", "ec_paramgen_curve:P-256"]), "-out", k.file)
        k.open = sh("openssl", "pkey", "-in", k.file, "-pubout", "-outform", "DER"); k.how = seq(oid("1.2.840.113549.1.1.11"), b"\5\0") if k.rsa else seq(oid("1.2.840.10045.4.3.2")); k.bits = k.open[24:] if k.rsa else k.open[26:]
    def sign(k, d): return seq(d, k.how, der(3, b"\0", sh("openssl", "dgst", "-sha256", "-sign", k.file, data=d)))
SAN = ext("2.5.29.17", seq(der(0x82, b"localhost"))); WEB = "1.3.6.1.5.5.7.3.1"; OCSP = "1.3.6.1.5.5.7.3.9"; STAPLE = lambda hard=False: ext("1.3.6.1.5.5.7.1.24", seq(num(5)), hard)
use = lambda *o: ext("2.5.29.37", seq(*map(oid, o))); ca = lambda bits=6: [ext("2.5.29.19", seq(der(1, b"\xff")), True), ext("2.5.29.15", der(3, bytes([1, bits])), True)]
def at_urls(*u): return der(0xA0, der(0xA0, *(der(0x86, x.encode()) for x in u)))
def lists(*points): return ext("2.5.29.31", seq(*(seq(at_urls(*([p] if isinstance(p, str) else p))) for p in points)))
class Cert:
    def __init__(c, who, by=None, exts=(), key=None, serial=None, days=90, old=1):
        c.key = key or Key(); c.name = name(who); c.serial = serial or rnd.getrandbits(120) + 1; by = by or c; c.by = by
        c.der = by.key.sign(seq(der(0xA0, num(2)), num(c.serial), by.key.how, by.name, seq(when(NOW - old * DAY), when(NOW - old * DAY + days * DAY - 1)), c.name, c.key.open, der(0xA3, seq(*exts))))
def pem(d): return sh("openssl", "x509", "-inform", "DER", data=d).decode()
ALGS = {"sha1": "1.3.14.3.2.26", "sha256": "2.16.840.1.101.3.4.2.1"}
def one(c, by, state="good", this=-3600, until=DAY, alg="sha1", serial=None, more=b""):
    h = lambda b: der(4, hashlib.new(alg, b).digest()); s = {"good": der(0x80), "unknown": der(0x82), "revoked": der(0xA1, when(NOW - 99), der(0xA0, der(10, b"\1")))}[state]
    return seq(seq(seq(oid(ALGS[alg]), b"\5\0"), h(by.name), h(by.key.bits), num(serial or c.serial)), s, when(NOW + this), b"" if until is None else der(0xA0, when(NOW + until)), more)
def answer(signer, *ones, certs=(), by_key=False, key=None, status=0, exts=b"", kind="1.3.6.1.5.5.7.48.1.1"):
    who = der(0xA2, der(4, hashlib.sha1(signer.key.bits).digest())) if by_key else der(0xA1, signer.name); s = (key or signer.key).sign(seq(who, when(NOW - 60), seq(*ones), exts))
    if certs: inner = s[len(s) - len_of(s):]; s = seq(inner, der(0xA0, seq(*(c.der for c in certs))))
    return seq(der(10, bytes([status])), der(0xA0, seq(oid(kind), der(4, s))))
def len_of(d): return len(d) - 2 if d[1] < 128 else len(d) - 2 - (d[1] & 127)
def crl(by, serials=(), this=-3600, until=DAY, key=None, exts=(), entry=lambda s: b"", issuer=None, v2=True):
    return (key or by.key).sign(seq(num(1) if v2 else b"", (key or by.key).how, issuer or by.name, when(NOW + this), b"" if until is None else when(NOW + until), seq(*(seq(num(s), when(NOW - 500), entry(s)) for s in serials)) if serials else b"", der(0xA0, seq(ext("2.5.29.20", num(5)), *exts)) if v2 else b""))
scope = lambda *p, hard=True: ext("2.5.29.28", seq(*p), hard)
REASON = lambda s: seq(ext("2.5.29.21", der(10, b"\1")))
# ---- a server for lists
pages = {}; hits = {}
class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path; hits[p] = hits.get(p, 0) + 1; d = pages.get(p); w = self.wfile
        try:
            if callable(d): return d(self)
            self.send_response(200 if d is not None else 404); self.send_header("Content-Length", str(len(d or b""))); self.end_headers(); w.write(d or b"")
        except OSError: pass
web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start(); U = f"http://127.0.0.1:{web.server_address[1]}"
def raw(head, body=b"", wait=0):
    def f(h):
        h.wfile.write(head); h.wfile.flush()
        if wait:
            for i in range(300): h.wfile.write(b"x"); h.wfile.flush(); time.sleep(wait)
        h.wfile.write(body); h.close_connection = True
    return f
# ---- the authorities
root = Cert("root", exts=ca()); rsa_root = Cert("rsa root", exts=ca(), key=Key("rsa")); mid = Cert("mid", root, [*ca(), lists(f"{U}/mid")]); mute = Cert("mute", root, [*ca(4), lists(f"{U}/mid")]); other = Cert("root", exts=ca())
open(f"{tmp}/roots", "w").write(pem(root.der) + pem(rsa_root.der)); leaf_key = Key()
def leaf(by=root, *exts, **k): return Cert("localhost", by, [SAN, use(WEB), *exts], key=leaf_key, **k)
plain = leaf(); must = leaf(root, STAPLE()); hard = leaf(root, STAPLE(True)); below = leaf(mid); by_rsa = leaf(rsa_root, STAPLE())
helper = Cert("helper", root, [use(OCSP), ext("1.3.6.1.5.5.7.48.1.5", b"\5\0")]); no_right = Cert("helper2", root, [use(WEB)]); none_right = Cert("helper3", root); gone = Cert("helper4", root, [use(OCSP)], days=3, old=5); foreign = Cert("helper5", other, [use(OCSP)])
# openssl, which shares no line with the above, makes the same kinds of things
def real_ocsp(c, by, state):
    d = tempfile.mkdtemp(dir=tmp); open(f"{d}/ca", "w").write(pem(by.der)); open(f"{d}/c", "w").write(pem(c.der)); s = "%X" % c.serial; s = "0" * (len(s) % 2) + s; day = lambda t: time.strftime("%y%m%d%H%M%SZ", time.gmtime(t))
    open(f"{d}/index", "w").write(f"{'R' if state == 'revoked' else 'V'}\t{day(NOW + 80 * DAY)}\t{day(NOW - 50) if state == 'revoked' else ''}\t{s}\tunknown\t/CN=localhost\n")
    sh("openssl", "ocsp", "-index", f"{d}/index", "-CA", f"{d}/ca", "-rsigner", f"{d}/ca", "-rkey", by.key.file, "-issuer", f"{d}/ca", "-cert", f"{d}/c", "-ndays", "2", "-respout", f"{d}/out"); return open(f"{d}/out", "rb").read()
def real_crl(by, c, v2):
    d = tempfile.mkdtemp(dir=tmp); open(f"{d}/ca", "w").write(pem(by.der)); open(f"{d}/index", "w").close(); open(f"{d}/n", "w").write("07\n"); open(f"{d}/c", "w").write(pem(c.der))
    open(f"{d}/conf", "w").write(f"[ca]\ndefault_ca=x\n[x]\ndatabase={d}/index\ncrlnumber={d}/n\ndefault_md=sha256\ndefault_crl_days=5\n[e]\nauthorityKeyIdentifier=keyid,issuer\n"); a = ["openssl", "ca", "-config", f"{d}/conf", "-cert", f"{d}/ca", "-keyfile", by.key.file]
    sh(*a, "-revoke", f"{d}/c", "-crl_reason", "keyCompromise"); return sh("openssl", "crl", "-outform", "DER", data=sh(*a, "-gencrl", *(["-crlexts", "e"] if v2 else [])))
# ---- thousands of answers without a network
def probe(rows, env={}):
    r = subprocess.run([f"{tmp}/probe{X}"], input="".join(f"{k} {NOW} {c.der.hex()} {b.der.hex()} {d.hex()}\n" for k, c, b, d in rows), capture_output=True, text=True, env={**os.environ, **env}, timeout=300)
    if r.returncode or r.stderr: print("FAILED", r.stderr[-2000:]); sys.exit(1)
    return r.stdout.splitlines()
CRIT = lambda k: der(k, seq(ext("1.2.3.4", b"\5\0", True)))
staples = [("good", 1, answer(root, one(plain, root))), ("by the key", 1, answer(root, one(plain, root), by_key=True)), ("SHA-256", 1, answer(root, one(plain, root, alg="sha256"))), ("revoked", 2, answer(root, one(plain, root, "revoked"))), ("unknown", 0, answer(root, one(plain, root, "unknown"))),
    ("expired", 0, answer(root, one(plain, root, until=-1000))), ("expired, revoked", 0, answer(root, one(plain, root, "revoked", until=-1000))), ("from tomorrow", 0, answer(root, one(plain, root, this=DAY, until=2 * DAY))), ("no end, new", 1, answer(root, one(plain, root, until=None))), ("no end, old", 0, answer(root, one(plain, root, this=-2 * DAY, until=None))),
    ("about another", 0, answer(root, one(plain, root, serial=77))), ("another among others", 2, answer(root, one(plain, root, serial=77), one(plain, root, "revoked"), one(plain, root))), ("same number, other authority", 0, answer(root, one(plain, mid))),
    ("signed by another", 0, answer(root, one(plain, root), key=other.key)), ("somebody of the same name", 0, answer(other, one(plain, root), certs=[other])), ("wrong name", 0, answer(mid, one(plain, root), key=root.key)), ("an authority below", 0, answer(mid, one(plain, root), certs=[mid])),
    ("helper", 1, answer(helper, one(plain, root), certs=[helper])), ("helper, by the key", 2, answer(helper, one(plain, root, "revoked"), certs=[helper], by_key=True)), ("helper behind others", 1, answer(helper, one(plain, root), certs=[foreign, no_right, helper])), ("helper without a certificate", 0, answer(helper, one(plain, root))),
    ("helper without the right", 0, answer(no_right, one(plain, root), certs=[no_right])), ("helper with no rights", 0, answer(none_right, one(plain, root), certs=[none_right])), ("expired helper", 0, answer(gone, one(plain, root), certs=[gone])), ("helper of another", 0, answer(foreign, one(plain, root), certs=[foreign])), ("the server itself", 0, answer(plain, one(plain, root), certs=[plain])),
    ("try later", 0, seq(der(10, b"\3"))), ("status 3, but an answer", 0, answer(root, one(plain, root), status=3)), ("another kind", 0, answer(root, one(plain, root), kind="1.2.3")), ("demands", 0, answer(root, one(plain, root), exts=CRIT(0xA1))), ("demands in one", 0, answer(root, one(plain, root, more=CRIT(0xA1)))), ("empty", 0, b""), ("nothing in it", 0, answer(root)),
    ("openssl, good", 1, real_ocsp(plain, root, "good")), ("openssl, revoked", 2, real_ocsp(plain, root, "revoked"))]
for (what, want, _), got in zip(staples, probe([("staple", plain, root, d) for _, _, d in staples])): ok(f"answer: {what}", got == str(want), got)
def damaged(d, n):
    out = [d[:i] + bytes([d[i] ^ 1 << rnd.randrange(8)]) + d[i + 1:] for i in range(len(d))] + [d[:i] for i in range(0, len(d), 3)]
    for _ in range(n): i, j = sorted(rnd.sample(range(len(d)), 2)); out.append(rnd.choice((d[:i] + d[j:], d[:j] + d[i:], d[:i] + rnd.randbytes(j - i) + d[j:])))
    return out
for what, want, d in (staples[0], staples[3], staples[17]):
    rows = damaged(d, 500); got = probe([("staple", plain, root, x) for x in rows])
    # (a byte that decides nothing may differ: the helper's certificate has some, such as whether an extension is serious)
    ok(f"damaged: {what}", set(got) <= {"0", str(want)} and got.count("0") > len(got) * .97, (got.count("0"), len(got)))
got = probe([("sha1", plain, root, b"abc" * n) for n in range(60)]); ok("SHA-1", got == [hashlib.sha1(b"abc" * n).hexdigest() for n in range(60)])
here_url = lambda p: f"{U}/{p}"; listed = leaf(root, lists(here_url("a"))); two = leaf(root, lists([here_url("a"), here_url("b")])); low = Cert("low", root, [*ca(), lists(here_url("a"))]); S = listed.serial; many = [rnd.getrandbits(128) for _ in range(3000)]
kinds = [("good", "good", listed, root, crl(root, many)), ("empty", "good", listed, root, crl(root)), ("revoked", "revoked", listed, root, crl(root, [*many, S], entry=REASON)), ("first of many", "revoked", listed, root, crl(root, [S, *many])), ("expired", "its list is out of date", listed, root, crl(root, [S], until=-9)), ("without an end", "its list cannot be read", listed, root, crl(root, [S], until=None)),
    ("from tomorrow", "its list is not valid yet, or the clock is wrong", listed, root, crl(root, this=DAY, until=2 * DAY)), ("wrong key", "its list was not signed by its authority", listed, root, crl(root, key=other.key)), ("wrong authority", "its list comes from another authority", listed, root, crl(mid)), ("another authority of that name", "its list was not signed by its authority", listed, root, crl(other)),
    ("no right to sign lists", "its authority may not sign lists", below, mute, crl(mute)), ("one that demands", "its list cannot be read", listed, root, crl(root, exts=[ext("1.2.3.4", b"\5\0", True)])), ("one that asks", "good", listed, root, crl(root, exts=[ext("1.2.3.4", b"\5\0")])), ("an entry that demands", "its list cannot be read", listed, root, crl(root, [1, 2], entry=lambda s: seq(ext("2.5.29.29", b"\x30\0", True)))),
    ("only changes", "its list cannot be read", listed, root, crl(root, exts=[ext("2.5.29.27", num(4), True)])), ("old kind", "revoked", listed, root, crl(root, [S], v2=False)),
    ("its part", "revoked", listed, root, crl(root, [S], exts=[scope(at_urls(here_url("a")))])), ("its part, by the second name", "good", two, root, crl(root, exts=[scope(at_urls("http://x/", here_url("b")))])), ("another part", "about others", listed, root, crl(root, exts=[scope(at_urls(here_url("b")))])), ("for servers", "good", listed, root, crl(root, exts=[scope(der(0x81, b"\xff"))])),
    ("for authorities", "about others", listed, root, crl(root, exts=[scope(der(0x82, b"\xff"))])), ("for authorities, one", "good", low, root, crl(root, exts=[scope(der(0x82, b"\xff"))])), ("for servers, an authority", "about others", low, root, crl(root, exts=[scope(der(0x81, b"\xff"))])), ("some reasons", "about others", listed, root, crl(root, exts=[scope(der(0x83, b"\1\6"))])), ("of several", "about others", listed, root, crl(root, exts=[scope(der(0x84, b"\xff"))])),
    ("openssl", "revoked", listed, root, real_crl(root, listed, True)), ("openssl, old kind", "revoked", listed, root, real_crl(root, listed, False)), ("openssl, another", "good", listed, root, real_crl(root, plain, True)), ("nothing", "its list cannot be read", listed, root, b"<html>")]
for (what, want, *_), got in zip(kinds, probe([("list", c, b, d) for _, _, c, b, d in kinds])): ok(f"list: {what}", got == want, got)
d = crl(root, [*many[:20], S], entry=REASON, exts=[scope(at_urls(here_url("a")))]); got = probe([("list", listed, root, x) for x in damaged(d, 800)]); ok("damaged list", not {"good", "revoked", "about others"} & set(got), set(got))
# ---- the files of upki: a table of bits as in "Clubcards for the WebPKI", made the slow way
def solve(rows, width):
    piv = {}                                                                       # lowest bit -> row; bit `width` is what the sum has to be
    for r in rows:
        while r & (1 << width) - 1:
            b = (r & -r).bit_length() - 1
            if b not in piv: piv[b] = r; break
            r ^= piv[b]
        else: assert r == 0
    x = rnd.getrandbits(width)
    for b in sorted(piv, reverse=True): x = x & ~(1 << b) | ((piv[b] >> width) ^ bin(piv[b] & x & ~(1 << b) & (1 << width) - 1).count("1") & 1) << b
    return x
def words(x): b = x.to_bytes((x.bit_length() + 63) // 64 * 8, "little"); return struct.pack(">I", len(b) // 8) + b"".join(b[i:i + 8][::-1] for i in range(0, len(b), 8))
def card(cover, blocks):
    """cover: log -> (from, to); blocks: authority -> (revoked, good, rank, inverted, exceptions)"""
    top = max(b[2] for b in blocks.values()); cols = [0] * top; exact = 0; ao = eo = 0; index = b""
    for id, (rev, good, rank, inv, exc) in sorted(blocks.items()):
        def eq(s, m, v, width): h = int.from_bytes(hashlib.sha256(id + s).digest(), "little") | 1; return (h << (h >> 192) % m) | v << width, h, (h >> 192)
        m = 0 if not rev else len(rev) + 20; w = m + 256; g = 0
        if m:
            mine = [solve([eq(s, m, 0, w)[0] for s in rev], w) for _ in range(rank)]
            for i, x in enumerate(mine): cols[i] |= x << ao
            passes = [s for s in [*rev, *good] if all(bin(x & eq(s, m, 0, w)[0]).count("1") % 2 == 0 for x in mine)]; g = len(passes) + 40; r = set(rev); exact |= solve([eq(s, g, 0 if s in r else 1, g + 256)[0] for s in passes], g + 256) << eo
        index += id + struct.pack(">IBIIIBH", m, rank, ao, g, eo, inv, len(exc)) + b"".join(bytes([len(e)]) + e for e in exc); ao += w; eo += g + 256
    return b"\4\0" + struct.pack(">H", len(cover)) + b"".join(l + struct.pack(">QQ", *t) for l, t in cover.items()) + struct.pack(">I", len(blocks)) + index + bytes([top]) + b"".join(words(c) for c in cols) + words(exact)
def index(files):
    names = list(files); logs = {}
    for i, f in enumerate(names):
        for l, t in files[f][1].items(): logs.setdefault(l, []).append((i, *t))
    at = 14 + 32 * len(names) + 42 * len(logs); d = b""; body = b""
    for l in sorted(logs): d += l + struct.pack(">QH", at + len(body), len(logs[l])); body += b"".join(struct.pack(">HQQ", *e) for e in logs[l])
    return b"upkiidx1" + struct.pack(">HI", len(names), len(logs)) + b"".join(n.encode().ljust(32, b"\0") for n in names) + d + body
LOG = [bytes([i]) * 32 for i in range(40)]; stamp = lambda *s: ext("1.3.6.1.4.1.11129.2.4.2", der(4, (lambda b: struct.pack(">H", len(b)) + b)(b"".join(struct.pack(">HB", 47, 0) + LOG[l] + struct.pack(">Q", t) + b"\0\0\4\3\0\0" for l, t in s))))
places = 0
def cache(files, change=lambda d: d):
    global places; places += 1; d = f"{tmp}/cache{places}"; os.makedirs(f"{d}/upki/revocation")
    for n, (b, _) in files.items():
        if b is not None: open(f"{d}/upki/revocation/{n}", "wb").write(b)
    open(f"{d}/upki/revocation/index.bin", "wb").write(change(index(files))); return {"XDG_CACHE_HOME": d, "HOME": tmp}
spki = lambda c: hashlib.sha256(c.key.open).digest(); raw_num = lambda n: num(n)[2:]
certs = [Cert(f"c{i}", root if i % 2 else mid, [stamp((3, 1000), (5, 2000))], key=leaf_key) for i in range(60)]; part = lambda c, r: [raw_num(x.serial) for i, x in enumerate(certs) if x.by is c and (i % 3 == 0) == r]
cover = {LOG[3]: (500, 1500), LOG[9]: (0, 2 ** 64 - 1)}; fill = {bytes([250 - i]) * 32: ([b"%d" % i], [], 2, 0, [b"e%d" % k for k in range(i * 9)]) for i in range(90)}
blocks = {**fill, spki(root): (part(root, True) + [b"r%d" % i for i in range(900)], part(root, False) + [b"g%d" % i for i in range(3000)], 3, 0, []), spki(mid): (part(mid, True), part(mid, False), 5, 0, [])}; whole = card(cover, blocks); old = {LOG[3]: (500, 1500)}
ask = lambda env, cs=certs: probe([("heard", c, c.by, b"") for c in cs], env); want = ["true" if i % 3 == 0 else "false" for i in range(60)]; nothing = ["false"] * 60
ok("upki: each one", ask(cache({"a.filter": (whole, cover)})) == want); ok("upki: no files", ask({"XDG_CACHE_HOME": f"{tmp}/nowhere", "HOME": tmp}) == nothing)
empty = card(old, {spki(root): ([], [], 0, 0, [])}); flipped = card(old, {spki(root): ([], [], 0, 1, []), spki(mid): (part(mid, False), part(mid, True), 2, 1, [])})
ok("upki: nobody of them", ask(cache({"a": (empty, old)})) == nothing); ok("upki: turned round", ask(cache({"a": (flipped, old)})) == ["true" if i % 2 or i % 3 == 0 else "false" for i in range(60)])
spared = card(old, {spki(root): (part(root, True), part(root, False), 2, 0, part(root, True)[:4])}); ok("upki: exceptions", ask(cache({"a": (spared, old)})).count("true") == len(part(root, True)) - 4)
ok("upki: one of several is enough", ask(cache({"a": (empty, old), "b": (whole, cover), "c": (empty, old)})) == want); ok("upki: another time", ask(cache({"a": (whole, cover)}), [Cert("x", root, [stamp((3, 1501), (9, 0))], serial=certs[3].serial), Cert("x", root, [stamp((3, 1501), (8, 7))], serial=certs[3].serial), Cert("x", root, serial=certs[3].serial)]) == ["true", "false", "false"])
ok("upki: the file knows better than the index", ask(cache({"a": (card({LOG[3]: (0, 9)}, blocks), cover)})) == nothing); ok("upki: a file is gone", ask(cache({"a": (None, cover)})) == nothing)
ok("upki: outside of the folder", ask(cache({"../secret": (None, cover)})) == nothing); os.makedirs(f"{tmp}/escape/upki/revocation"); open(f"{tmp}/escape/upki/outside", "wb").write(whole); open(f"{tmp}/escape/upki/revocation/index.bin", "wb").write(index({"../outside": (whole, cover)})); ok("upki: out of the folder", ask({"XDG_CACHE_HOME": f"{tmp}/escape", "HOME": tmp}) == nothing)
def torn(d): k = rnd.randrange(3); i = rnd.randrange(len(d)); return d[:i] if k == 0 else d[:i] + bytes([d[i] ^ 1 << rnd.randrange(8)]) + d[i + 1:] if k == 1 else d[:i] + b"\xff" * 8 + d[i + 8:]
with cf.ThreadPoolExecutor(4) as ex:
    # only no crash and no hanging; what a changed file says is its own affair
    list(ex.map(lambda e: ask(e, certs[:6]), [cache({"a": (whole, cover)}, torn) if i % 2 else cache({"a": (torn(whole[:9000]) if i % 4 else torn(whole), cover)}) for i in range(80)])); ok("upki: damaged files", True)
# ---- whole connections
servers = []
def serve(c, chain=(), staple=None, tls="-tls1_3"):
    f = tempfile.mktemp(dir=tmp); open(f, "w").write(pem(c.der)); open(f + ".chain", "w").write("".join(pem(x.der) for x in chain)); a = ["openssl", "s_server", "-accept", "127.0.0.1:0", "-cert", f, "-key", c.key.file, "-www", tls]
    if chain: a += ["-cert_chain", f + ".chain"]
    if staple is not None: open(f + ".staple", "wb").write(staple); a += ["-status_file", f + ".staple"]
    p = subprocess.Popen(a, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.PIPE, text=True); servers.append(p)
    while line := p.stdout.readline():
        if m := re.match(r"ACCEPT .*:(\d+)", line): threading.Thread(target=p.stdout.read, daemon=True).start(); return int(m[1])
    raise SystemExit("openssl s_server does not start")
def client(port, how="off", times=1, env={}):
    t = time.time(); r = subprocess.run([f"{tmp}/client{X}", str(port), how, str(times)], capture_output=True, text=True, timeout=120, env={**os.environ, "SSL_CERT_FILE": f"{tmp}/roots", "HOME": tmp, "XDG_CACHE_HOME": f"{tmp}/nowhere", **env})
    return (r.stdout.strip().replace("HTTP/1.0 200 ok", "ok") if not r.returncode and not r.stderr else f"CRASH {r.stderr}"), time.time() - t
REVOKED = "ERR localhost: the certificate was revoked"; DEMANDS = "ERR localhost: the certificate demands"; NOBODY = "ERR localhost: nobody can say whether the certificate was revoked: "
def check(what, want, c, how="off", chain=(), staple=None, tls="-tls1_3", times=1, env={}, slow=None):
    try: got, t = client(serve(c, chain, staple, tls), how, times, env)
    except Exception as e: got, t = repr(e), 0
    lines = got.splitlines(); ok(f"{what} {tls} {how}", len(lines) == times and all(x.startswith(want) for x in lines) and (want != "ok" or got == "\n".join(["ok"] * times)), got)
    if slow: ok(f"{what}: time", t < slow, t)
def put(path, d): pages["/" + path] = d; return here_url(path)
jobs = []; job = lambda *a, **k: jobs.append((a, k)); good = {w: d for w, _, d in staples}
def for_(c, by, state="good", **k): return answer(by, one(c, by, state, **k))
for tls in ("-tls1_3", "-tls1_2"):
    job("no answer", "ok", plain, tls=tls); job("good", "ok", plain, staple=good["good"], tls=tls); job("revoked", REVOKED, plain, staple=good["revoked"], tls=tls); job("expired answer", "ok", plain, staple=good["expired"], tls=tls); job("signed by another", "ok", plain, staple=good["signed by another"], tls=tls)
    job("demanded, nothing", DEMANDS, must, tls=tls); job("demanded, good", "ok", must, staple=for_(must, root), tls=tls); job("demanded, revoked", REVOKED, must, staple=for_(must, root, "revoked"), tls=tls); job("demanded, expired", DEMANDS, must, staple=for_(must, root, until=-9), tls=tls); job("demanded, unknown", DEMANDS, must, staple=for_(must, root, "unknown"), tls=tls)
    job("demanded, about another", DEMANDS, must, staple=good["good"], tls=tls); job("demanded in earnest", "ok", hard, staple=for_(hard, root), tls=tls); job("demanded, RSA", "ok", by_rsa, staple=for_(by_rsa, rsa_root), tls=tls); job("below another", REVOKED, below, chain=[mid], staple=for_(below, mid, "revoked"), tls=tls)
    job("a good answer is enough", "ok", plain, "must", staple=good["good"], tls=tls)
def fresh(path, d, by=root, **k): u = put(path, None); c = leaf(by, lists(u), **k); pages["/" + path] = d(c) if callable(d) and not isinstance(d, Raw) else d; return c
class Raw:
    def __init__(s, *a): s.f = raw(*a)
    def __call__(s, h): return s.f(h)
job("no list", NOBODY + "it does not say", plain, "must"); job("no list", "ok", plain, "may"); job("short life", "ok", leaf(days=6), "must"); job("not so short", NOBODY, leaf(days=8), "must")
good_list = fresh("good", crl(root, many)); bad_list = fresh("bad", lambda c: crl(root, [*many, c.serial], entry=REASON))
for how, want in (("off", "ok"), ("may", REVOKED), ("must", REVOKED)): job("in the list", want, bad_list, how); job("not in the list", "ok", good_list, how)
job("kept", "ok", fresh("kept", crl(root, many)), "must", times=4); job("kept, revoked", REVOKED, fresh("kept2", lambda c: crl(root, [c.serial])), "may", times=3)
for path, why, d in (("gone", "its list from 127.0.0.1: the answer was 404", None), ("moved", "its list from 127.0.0.1: the answer was 302", Raw(b"HTTP/1.1 302 x\r\nLocation: /good\r\n\r\n")), ("half", "its list from 127.0.0.1: the answer is not whole", Raw(b"HTTP/1.1 200 x\r\nContent-Length: 5000\r\n\r\n", b"123")), ("long", "its list from 127.0.0.1: it is longer than 100 MB", Raw(b"HTTP/1.1 200 x\r\nContent-Length: 500000000\r\n\r\n")),
    ("html", "its list cannot be read", b"<html>"), ("late", "its list is out of date", crl(root, until=-9)), ("lie", "its list was not signed by its authority", crl(other)), ("sense", "its list from 127.0.0.1: the answer makes no sense", Raw(b"hello\r\n\r\n")), ("chunks", "its list from 127.0.0.1: the answer makes no sense", Raw(b"HTTP/1.1 200 x\r\nTransfer-Encoding: chunked\r\n\r\n", b"0\r\n\r\n"))):
    c = fresh(path, d); job(path, NOBODY + why, c, "must"); job(path, "ok", c, "may", times=3)
# 30 MB of the smallest pieces there are, for which nobody has signed: what is noted down about them must not take all the memory
tiny = b"\5\0" * 15_000_000
for what, d in (("pieces", tiny), ("pieces inside", seq(seq(tiny))), ("pieces as what it demands", seq(seq(num(1), root.key.how, root.name, when(NOW), when(NOW + DAY), der(0xA0, seq(tiny))), root.key.how, der(3, b"\0x")))):
    job(what, "ok", fresh(what.replace(" ", "-"), d), "may", env={"FANG_MEMORY": "200"})
job("no length", "ok", fresh("open", Raw(b"HTTP/1.1 200 x\r\n\r\n", crl(root))), "must"); job("somebody who dawdles", NOBODY + "its list from 127.0.0.1: no answer in time", fresh("slow", Raw(b"HTTP/1.1 200 x\r\n\r\n", b"", .1)), "must", slow=16)
job("nobody there", NOBODY + "its list: 127.0.0.1:1: nobody listens", leaf(root, lists("http://127.0.0.1:1/x")), "must"); job("the second address", "ok", leaf(root, lists(["ldap://x/", "http://127.0.0.1:1/x", here_url("good")])), "must"); job("the second point", "ok", leaf(root, lists("http://127.0.0.1:1/x", here_url("good"))), "must")
job("only ldap", NOBODY, leaf(root, lists("ldap://x/")), "must"); job("https", NOBODY, leaf(root, lists("https://127.0.0.1/x")), "must"); job("an address that makes no sense", NOBODY + "its list has an address", leaf(root, lists("http://a b/\r\nx")), "must"); job("through a proxy", "ok", leaf(root, lists("http://lists.invalid/x")), "must", env={"http_proxy": f"http://ann:x%21@127.0.0.1:{web.server_address[1]}"})
auth = []; pages["http://lists.invalid/x"] = lambda h: (auth.append(h.headers["Proxy-Authorization"]), raw(b"HTTP/1.1 200 x\r\n\r\n", crl(root))(h))
# authorities in between: good, revoked, and one whose list cannot be had
ends = put("ends", crl(mid, exts=[scope(at_urls(here_url("ends")))])); pages["/mid"] = crl(root, [3]); caught = Cert("caught", root, [*ca(), lists(f"{U}/caught")]); pages["/caught"] = crl(root, [caught.serial]); lost = Cert("lost", root, [*ca(), lists(f"{U}/lost")]); BETWEEN = "ERR localhost: the certificate of an authority in between was revoked"
job("in between, good", "ok", leaf(mid, lists(ends)), "must", chain=[mid]); job("in between, revoked", BETWEEN, leaf(caught, lists(put("c", crl(caught)))), "may", chain=[caught]); job("in between, revoked", "ok", leaf(caught), chain=[caught])
job("in between, lost", "ERR localhost: nobody can say whether the certificate of an authority in between was revoked", leaf(lost, lists(put("l", crl(lost)))), "must", chain=[lost]); job("in between, lost", "ok", leaf(lost, lists(put("l2", crl(lost)))), "may", chain=[lost])
# upki counts without being asked for
seen = leaf(root, stamp((3, 1000))); fine = leaf(root, stamp((3, 1000))); known = cache({"x.filter": (card(old, {spki(root): ([raw_num(seen.serial)], [raw_num(fine.serial)], 3, 0, [])}), old)})
locked = allow and "read" not in sys.argv[3]
for tls in ("-tls1_3", "-tls1_2"): job("upki, revoked", "ok" if locked else REVOKED, seen, env=known, tls=tls); job("upki, good", "ok", fine, env=known, tls=tls)
try:
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(lambda j: check(*j[0], **j[1]), jobs))
    ok("a list is fetched once", hits.get("/kept") == 1 and hits.get("/kept2") == 1, hits); ok("one that fails is asked for once a minute", all(hits.get(f"/{p}") == 2 for p in ("gone", "html", "late", "lie")), hits); ok("the proxy gets its password", auth == ["Basic YW5uOngh"], auth)
    # a list without end: no more than 100 MB of it, and a large one in little time
    big = [rnd.getrandbits(128) | 1 << 127 for _ in range(200000)]; c = fresh("big", lambda c: crl(root, [*big, c.serial], entry=REASON)); check("200000 entries", REVOKED, c, "must", times=3, slow=6)
finally:
    for p in servers: p.kill()
if bad: print("\n".join(bad)); os._exit(1)
print(f"{done} checks passed", flush=True); shutil.rmtree(tmp, ignore_errors=True); os._exit(0)
