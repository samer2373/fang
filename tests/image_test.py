#!/usr/bin/env python3
"""Pictures: std/image against Pillow (libjpeg-turbo and libpng). usage: image_test.py FANG [ROUNDS] [SEED] [--release]"""
import io, os, random, subprocess, sys, tempfile
try:
    from PIL import Image, ImageFilter, ImageOps
except ImportError:
    print("image: left out, Pillow is not installed"); sys.exit(0)
rel = "--release" in sys.argv; a = [x for x in sys.argv[1:] if x != "--release"]
fang = os.path.abspath(a[0]); rounds = int(a[1]) if len(a) > 1 else 200; seed = int(a[2]) if len(a) > 2 else 1
R = random.Random(seed); T = tempfile.mkdtemp(); prog = f"{T}/p"; src = f"{T}/p.fang"
open(src, "w").write('''use "std/image"
use "std/fs"
fn raw(c: Canvas) -> str {
    var o: List<u8> = []
    for p in c.pixels { for k in [16, 8, 0, 24] { o.push((p >> k as u32 & 255) as u8) } }
    return o.str()
}
fn main() {
    // each line: what, file, two numbers. The answer goes to file.out
    while let line = read_line() {
        let a = line.split(' ')
        let data = read_file(a[1]) ?? ""
        scratch {
            match read_image(data, 4_000_000) {
                .Err(e) => { print("error {e}") }
                .Ok(c) => {
                    let s = image_size(data)!
                    let out = match a[0] {
                        "png" => c.png(),
                        "jpeg" => c.jpeg(a[2].parse_int()!),
                        "size" => raw(c.resized(a[2].parse_int()!, a[3].parse_int()!)),
                        else => raw(c)
                    }
                    if not write_file("{a[1]}.out", out) { panic("cannot write") }
                    print("{c.width} {c.height} {s.width == c.width and s.height == c.height}")
                }
            }
        }
        flush()
    }
}
''')
r = subprocess.run([fang, "build", *(["--release"] if rel else []), src, "-o", prog], capture_output=True, text=True)
if r.returncode: print(r.stdout + r.stderr); sys.exit(1)
p = subprocess.Popen([prog], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
bad = 0; n = 0; kinds = {}
def ask(what, data, *more):
    f = f"{T}/x"; open(f, "wb").write(data)
    p.stdin.write(" ".join([what, f, *map(str, more)]) + "\n"); p.stdin.flush(); s = p.stdout.readline().strip()
    if not s: print("the program died", what, more); keep(data); sys.exit(1)
    return s, (open(f + ".out", "rb").read() if not s.startswith("error") else b"")
def keep(data): open(f"{tempfile.gettempdir()}/fang-image-bad", "wb").write(data); print("   the file is", f"{tempfile.gettempdir()}/fang-image-bad")
def fail(why, data):
    global bad; bad += 1
    if bad < 8: print(why); keep(data)
def picture(mode, w, h):
    kind = R.randrange(4)
    im = Image.frombytes("RGBA", (w, h), R.randbytes(w * h * 4)) if kind == 0 else Image.effect_noise((w, h), 60).convert("RGBA")
    if kind == 2: im = Image.merge("RGBA", [Image.linear_gradient("L").resize((w, h)).rotate(90 * i) .resize((w, h)) for i in range(4)])
    if kind == 3:
        im = Image.new("RGBA", (w, h), tuple(R.randrange(256) for _ in range(4)))
        for _ in range(5): im.paste(tuple(R.randrange(256) for _ in range(4)), (R.randrange(w), R.randrange(h), w, h))
    return im if mode == "RGBA" else im.convert("RGB").convert(mode)
def shape(im):
    # what our program writes: red, green, blue, how see-through
    b = bytearray(im.convert("RGBA").tobytes()); b[3::4] = bytes(255 - x for x in b[3::4]); return bytes(b)
def seen(b):
    # colours that nobody sees do not count
    b = bytearray(b)
    for i in range(3, len(b), 4):
        if b[i] == 255: b[i - 3:i] = b"\0\0\0"
    return bytes(b)
for i in range(rounds):
    w, h = R.choice([(R.randrange(1, 40), R.randrange(1, 40)), (R.randrange(1, 200), R.randrange(1, 200))]); what = R.randrange(8); o = io.BytesIO(); n += 1
    if what < 3:
        mode = R.choice(["RGB", "RGB", "L", "CMYK"]); im = picture(mode, w, h); k = dict(quality=R.randrange(1, 101), progressive=R.random() < .5, optimize=R.random() < .5)
        if mode == "RGB": k["subsampling"] = R.choice([0, 1, 2])
        if R.random() < .3: k["restart_marker_blocks"] = R.randrange(1, 9)
        if R.random() < .2 and mode != "CMYK": e = Image.Exif(); e[0x112] = R.randrange(1, 9); k["exif"] = e
        im.save(o, "JPEG", **k); d = o.getvalue(); want = Image.open(io.BytesIO(d))
        want = ImageOps.exif_transpose(want); s, got = ask("raw", d)
        if mode == "CMYK": ok = len(got) == want.width * want.height * 4 and max(abs(x - y) for x, y in zip(got, shape(want.convert("RGB")))) <= 2
        else: ok = got == shape(want)
        if s != f"{want.width} {want.height} true" or not ok: fail(f"jpeg {mode} {w}x{h} {k}: {s}", d)
    elif what < 5:
        mode = R.choice(["RGB", "RGBA", "L", "LA", "P", "1", "I;16"]); im = picture("L" if mode == "I;16" else mode, w, h) if mode not in ("P", "LA") else (picture("RGB", w, h).quantize(R.choice([2, 3, 16, 200])) if mode == "P" else picture("RGBA", w, h).convert("LA"))
        k = {}
        if mode == "P" and R.random() < .5: k["transparency"] = R.randrange(2)
        if mode in ("RGB",) and R.random() < .3: k["transparency"] = im.getpixel((0, 0))
        if mode == "L" and R.random() < .3: k["transparency"] = im.getpixel((0, 0))
        if mode == "I;16": im = Image.frombytes("I;16", (w, h), R.randbytes(w * h * 2))
        im.save(o, "PNG", compress_level=R.randrange(10), **k); d = o.getvalue(); want = Image.open(io.BytesIO(d)); s, got = ask("raw", d)
        if mode == "I;16": g = bytes(im.tobytes()[1::2]); wish = b"".join(bytes([x, x, x, 0]) for x in g)
        else: wish = shape(want)
        if s != f"{w} {h} true" or seen(got) != seen(wish): fail(f"png {mode} {w}x{h} {k}: {s}", d)
    elif what == 5:
        im = picture(R.choice(["RGB", "RGBA"]), w, h); im.save(o, "PNG"); s, got = ask("png", o.getvalue()); back = Image.open(io.BytesIO(got)); back.load()
        if back.size != (w, h) or seen(shape(back)) != seen(shape(im)): fail(f"writing png {w}x{h}: {s}", o.getvalue())
    elif what == 6:
        im = picture("RGB", w, h).filter(ImageFilter.GaussianBlur(2)); im.save(o, "PNG"); q = R.randrange(1, 101); s, got = ask("jpeg", o.getvalue(), q); back = Image.open(io.BytesIO(got)); back.load()
        t = io.BytesIO(); im.save(t, "JPEG", quality=q, subsampling=0 if q >= 90 else 2, optimize=True); them = Image.open(io.BytesIO(t.getvalue()))
        def off(x): return sum((c - e) ** 2 for c, e in zip(x.convert("RGB").tobytes(), im.tobytes())) / len(im.tobytes())
        kinds["bytes"] = kinds.get("bytes", 0) + len(got); kinds["libjpeg bytes"] = kinds.get("libjpeg bytes", 0) + len(t.getvalue())
        if back.size != (w, h) or off(back) > off(them) * 1.15 + 15 or len(got) > len(t.getvalue()) * 1.05 + 40: fail(f"writing jpeg {w}x{h} quality {q}: {off(back):.1f} and {off(them):.1f}, {len(got)} and {len(t.getvalue())} bytes", o.getvalue())
    else:
        im = picture("RGBA", w, h); im.save(o, "PNG"); a, b = R.randrange(1, 90), R.randrange(1, 90); s, got = ask("size", o.getvalue(), a, b); want = im.resize((a, b), Image.BILINEAR)
        g = Image.frombytes("RGBA", (a, b), bytes(got)); far = max(abs(x - y) for x, y in zip(got[3::4], shape(want)[3::4]))
        if len(got) != a * b * 4 or far > 2: fail(f"size {w}x{h} to {a}x{b}: {s} {far}", o.getvalue())
        full = im.convert("RGB"); full.save(o := io.BytesIO(), "PNG"); s, got = ask("size", o.getvalue(), a, b)
        far = max(abs(x - y) for x, y in zip(got, shape(full.resize((a, b), Image.BILINEAR))))
        if far > 2: fail(f"size {w}x{h} to {a}x{b}: {far}", o.getvalue())
# damaged files: an answer, never a crash, and soon
for i in range(rounds):
    n += 1; o = io.BytesIO(); w, h = R.randrange(1, 90), R.randrange(1, 90)
    if R.random() < .6: picture(R.choice(["RGB", "L", "CMYK"]), w, h).save(o, "JPEG", quality=R.randrange(1, 100), progressive=R.random() < .6)
    else: picture(R.choice(["RGB", "RGBA", "L"]), w, h).save(o, "PNG")
    d = bytearray(o.getvalue())
    for _ in range(R.randrange(1, 6)):
        q = R.randrange(4)
        if len(d) < 4: break
        if q == 0: d[R.randrange(len(d))] = R.randrange(256)
        elif q == 1: del d[R.randrange(len(d)):]
        elif q == 2: k = R.randrange(len(d)); d[k:k + R.randrange(9)] = b""
        else: k = R.randrange(min(len(d), 700)); d[k] ^= 1 << R.randrange(8)
    ask("raw", bytes(d))
# made by hand: what no usual program writes
def seg(k, b): return bytes([255, k]) + (len(b) + 2).to_bytes(2, "big") + b
def size(kind, w, h, parts): return seg(kind, b"\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + bytes([parts]) + b"".join(bytes([i + 1, 17, 0]) for i in range(parts)))
def table(v): return seg(0xDB, b"\0" + bytes([v] * 64))
def one(c): return seg(0xDA, bytes([1, c, 0, 0, 63, 0])) + bytes([0b00100001])
codes = seg(0xC4, b"\0" + bytes([0, 1] + [0] * 14) + b"\3") + seg(0xC4, b"\x10" + bytes([0, 1] + [0] * 14) + b"\0")
# another quality for each colour, told in between; JFIF goes before what Adobe says; the turn told late
plain = table(8) + size(0xC0, 8, 8, 3) + codes + one(1) + table(80) + one(2) + table(8) + one(3) + b"\xff\xd9"
jfif = seg(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0"); adobe = seg(0xEE, b"Adobe\0\x64\0\0\0\0\0")
for d in (b"\xff\xd8" + plain, b"\xff\xd8" + jfif + adobe + plain, b"\xff\xd8" + adobe + plain):
    n += 1; s, got = ask("raw", d)
    if s != "8 8 true" or got != shape(Image.open(io.BytesIO(d))): fail(f"by hand: {s} {got[:4]} {shape(Image.open(io.BytesIO(d)))[:4]}", d)
turn = seg(0xE1, b"Exif\0\0MM\0\x2a\0\0\0\x08\0\1\x01\x12\0\3\0\0\0\1\0\6\0\0\0\0\0\0")
d = b"\xff\xd8" + table(8) + size(0xC0, 16, 8, 1) + turn + codes + seg(0xDA, bytes([1, 1, 0, 0, 63, 0])) + b"\x20\x43" + b"\xff\xd9"
n += 1; s, _ = ask("raw", d)
if s != "8 16 true": fail(f"turn told late: {s}", d)
# a small file that asks for all the pixels again and again
bits = "0" + "1" * 14; blocks = 250 * 200 * 3; often = "".join(bits for _ in range(50000 // 32767 + 1)); often += "1" * (-len(often) % 8); often = int(often, 2).to_bytes(len(often) // 8, "big").replace(b"\xff", b"\xff\0")
d = b"\xff\xd8" + table(1) + size(0xC2, 2000, 1600, 3) + seg(0xC4, b"\0" + bytes([1] + [0] * 15) + b"\0") + seg(0xC4, b"\x10" + bytes([1] + [0] * 15) + b"\xe0") + seg(0xDA, b"\3\1\0\2\0\3\0\0\0\0") + bytes(blocks // 8)
for i in range(199): d += seg(0xDA, bytes([1, i % 3 + 1, 0, 1, 63, 0x10])) + often
import time
t = time.time(); n += 1; s, _ = ask("raw", d + b"\xff\xd9")
if "more passes" not in s or time.time() - t > 5: fail(f"again and again: {s} {time.time() - t:.1f} s", d)
# something behind the pixels of a PNG
import zlib, struct
def chunk(k, b): return struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
n += 1; s, got = ask("raw", b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0\1\2\3") + b"more") + chunk(b"IEND", b""))
if got != b"\1\2\3\0": fail(f"png with something behind it: {s}", b"")
p.stdin.close(); p.wait()
print(f"image: {n - bad} of {n} fine" + (f" ({kinds['bytes']} bytes written, libjpeg {kinds['libjpeg bytes']})" if kinds else "")); sys.exit(bad > 0)
