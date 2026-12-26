#!/usr/bin/env python3
"""std/zip against zlib and Python's zipfile: both ways, and with damaged data. usage: zip_test.py FANG [ROUNDS] [SEED] [--release]"""
import gzip, io, os, random, subprocess, sys, tempfile, zipfile, zlib
a = [x for x in sys.argv[1:] if not x.startswith("--")]; fang = os.path.abspath(a[0]); rounds = int(a[1]) if len(a) > 1 else 300; R = random.Random(int(a[2]) if len(a) > 2 else 1)
here = os.path.dirname(os.path.abspath(__file__)); exe = tempfile.mkdtemp(prefix="fang-zip-") + "/probe" + (".exe" if os.name == "nt" else "")
b = subprocess.run([fang, "build", "--release" if "--release" in sys.argv else "--dev", f"{here}/zip_probe.fang", "-o", exe], capture_output=True, text=True)
if b.returncode: print(b.stdout + b.stderr); sys.exit(1)
sources = [open(f"{here}/../std/{f}", "rb").read() for f in ("core.fang", "tls.fang", "json.fang")]
def text():
    k = R.randrange(9); n = R.choice([0, 1, 2, 3, 5, 50, 300, 5000, 40000, 70000, 200000])
    if k == 0: return R.randbytes(n)
    if k == 1: return bytes([R.randrange(256)]) * n
    if k == 2: return bytes(R.choices(range(4), k=n))
    if k == 3: return bytes(R.choices(range(256), [2.0 ** -i for i in range(256)], k=n))          # very unequal: codes as long as they get
    if k == 4: s = R.choice(sources); at = R.randrange(len(s)); return s[at:at + n]
    if k == 5:
        p = R.randbytes(R.randrange(1, 300)); return (p * (n // len(p) + 1))[:n]
    if k == 6:                                                                                     # like something far back
        p = R.randbytes(R.choice([10, 1000, 32767, 32768, 32769])); return p + bytes(R.choices(b"ab", k=R.randrange(500))) + p
    out = bytearray()
    while len(out) < n:
        if out and R.random() < .5: d = R.randrange(1, min(len(out), 40000) + 1); m = R.choice([3, 4, 10, 258, 259, 1000]); out += (out[-d:] * (m // d + 1))[:m]
        else: out += R.randbytes(R.randrange(1, 20))
    return bytes(out)
def pack(t, w):
    z = zlib.compressobj(R.randrange(10), zlib.DEFLATED, w, R.randrange(1, 10), R.randrange(5)); o = b""; at = 0
    while at < len(t): n = R.choice([1, 100, 10000, 100000]) if len(t) < 5000 else 50000; o += z.compress(t[at:at + n]); at += n; o += z.flush(R.choice([zlib.Z_NO_FLUSH, zlib.Z_SYNC_FLUSH, zlib.Z_FULL_FLUSH]))
    return o + z.flush()
def unpack(s, w):
    z = zlib.decompressobj(w)
    try: t = z.decompress(s, 1 << 24)
    except zlib.error: return None
    return t if z.eof and not z.unused_data else None
def run(lines):
    o = subprocess.run([exe], input="".join(f"{k} {t.hex()}\n" for k, t in lines), capture_output=True, text=True, errors="replace")
    got = o.stdout.splitlines()
    if o.returncode or len(got) != len(lines): print("FAILED: ended early", o.returncode, len(got), len(lines), o.stderr[-800:], lines[min(len(got), len(lines) - 1)][0]); open(exe + ".bad", "w").write(str(lines[min(len(got), len(lines) - 1)])); sys.exit(1)
    return got
bad = n = 0; ours = theirs = 0
def check(ok, what):
    global bad, n; n += 1
    if not ok: bad += 1; print("FAILED", what) if bad < 12 else None
W = {"deflate": -15, "zlib": 15, "gzip": 31}; UN = {"deflate": "inflate", "zlib": "unzlib", "gzip": "gunzip"}
ts = [(R.choice(list(W)), text()) for _ in range(rounds)]
got = run(ts)
for (k, t), g in zip(ts, got): s = bytes.fromhex(g); check(unpack(s, W[k]) == t, f"{k} of {len(t)} bytes {t[:40]}"); ours += len(s); theirs += len(zlib.compress(t))
lines = [(UN[k], pack(t, W[k])) for k, t in ts] + [(UN[k], bytes.fromhex(g)) for (k, t), g in zip(ts, got)]
for (k, _), t, g in zip(lines, [t for _, t in ts] * 2, run(lines)): check(g == "ok " + t.hex(), f"{k} of {len(t)} bytes: {g[:60]}")
# damaged: never a crash, and the same verdict as zlib
lines = []
for k, t in ts * 4:
    if len(t) > 6000: t = t[:R.randrange(6000)]
    s = bytearray(pack(t, W[k])); how = R.randrange(3)
    if how == 0: s = s[:R.randrange(len(s) + 1)]
    elif how == 1:
        for _ in range(R.randrange(1, 4)): s[R.randrange(len(s))] ^= 1 << R.randrange(8)
    else: at = R.randrange(len(s)); s[at:at + R.randrange(4)] = R.randbytes(R.randrange(4))
    lines.append((UN[k], bytes(s)))
lines += [("inflate", R.randbytes(R.randrange(200))) for _ in range(rounds * 4)]
for (k, s), g in zip(lines, run(lines)):
    w = unpack(s, {"inflate": -15, "unzlib": 15, "gunzip": 31}[k])
    if k == "gunzip" and (s[3:4] and s[3] & 2 or w is None and g[:2] == "ok"): continue      # we do not check the checksum of the header, and take several parts
    check(g == "ok " + w.hex() if w is not None else g[:3] == "err", f"damaged {k} {s.hex()[:300]}: {g[:80]}, zlib {None if w is None else w.hex()[:60]}")
# archives both ways
lines = []; want = []
for i in range(max(rounds // 10, 5)):
    names = [R.choice(["a", "ordner/", "x/y/z.txt", "é€😀.txt", "empty"]) + str(j) for j in range(R.randrange(6))]; files = [(x, text()[:20000]) for x in names]
    f = io.BytesIO(); z = zipfile.ZipFile(f, "w", R.choice([zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED]))
    for x, t in files:
        if R.random() < .3:
            with z.open(zipfile.ZipInfo(x, (2024, 2, 3, 4, 5, 6)), "w", force_zip64=True) as g: g.write(t)
        else: z.writestr(zipfile.ZipInfo(x, (2024, 2, 3, 4, 5, 6)), t, R.choice([zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED]))
    if R.random() < .3: z.comment = b"a remark"
    z.close(); lines.append(("unzip", f.getvalue())); want.append("".join(f"{x.encode().hex()}:{t.hex()}:1706933106 " for x, t in files) + "ok")
    if files: lines.append(("zip", "\n".join(f"{x}:{t.hex()}" for x, t in files).encode())); want.append(files)
for (k, _), w, g in zip(lines, want, run(lines)):
    if k == "unzip": check(g == w, f"unzip {g[:100]} {w[:100]}"); continue
    z = zipfile.ZipFile(io.BytesIO(bytes.fromhex(g[3:]))); check(z.testzip() is None and [(i.filename, z.read(i)) for i in z.infolist()] == w and all(i.date_time == (2023, 11, 14, 22, 13, 20) for i in z.infolist()), "zip")
back = [("unzip", bytes.fromhex(g[3:])) for (k, _), g in zip(lines, run(lines)) if k == "zip"]
for g in run(back): check(g.endswith("ok"), "unzip of zip " + g[:100])
hurt = []
for k, s in [x for x in lines if x[0] == "unzip"] * 20:
    s = bytearray(s)
    for _ in range(R.randrange(1, 4)): s[-R.randrange(1, min(len(s), 400) + 1)] = R.randrange(256)
    hurt.append((k, bytes(s)))
run(hurt)
print(f"{n - bad} of {n} right; packed to {ours} bytes, zlib to {theirs}"); sys.exit(bad > 0)
