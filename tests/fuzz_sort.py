#!/usr/bin/env python3
"""sort, sort_by, sort_by_key and sorted against Python: numbers, texts and structs of several sizes in many kinds of order, both backends.
usage: fuzz_sort.py FANG [COUNT] [SEED] [OLD FANG]      with an old one, keys that are not-a-number must give the order that it gives"""
import os, random, re, struct, subprocess, sys, tempfile, shutil, concurrent.futures as cf
fang, count, seed = os.path.abspath(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 120, int(sys.argv[3]) if len(sys.argv) > 3 else 1
old = os.path.abspath(sys.argv[4]) if len(sys.argv) > 4 else None
r = random.Random(seed); tmp = tempfile.mkdtemp(prefix="fang-sort-")
PROGRAM = r'''
struct A<K> { k: K, at: i32 }
struct B<K> { at: i64, k: K, more: i64 }
struct C<K> { more: [7]i64, k: K, at: i64 }
fn say(name: str, xs: List<i64>) {
    var b = List<u8>{}
    b.add(name)
    for x in xs { b.add(" {x}") }
    print(b.str())
}
// whatever it answers, sorting must end and lose nothing
fn mad(xs: List<i64>, how: i64) {
    var ys = xs
    ys.sort_by(|a, b| if how == 0 { ((a *% 31 ^ b *% 1103515245) >> 7) & 1 == 1 } else if how == 1 { true } else if how == 2 { a != b } else { (a *% b & 3) == 1 })
    ys.sort()
    say("mad", ys)
}
fn by_key<K>(ks: List<K>) {
    write_out("calls ")
    var a = List<A<K>>{}
    var b = List<B<K>>{}
    var c = List<C<K>>{}
    for i, k in ks {
        a.push(A{k: k, at: i as i32})
        b.push(B{k: k, at: i, more: -i})
        c.push(C{k: k, at: i, more: [i; 7]})
    }
    a.sort_by_key(|x| {
        write_out("#")
        return x.k
    })
    print("")
    b.sort_by_key(|x| x.k)
    c.sort_by_key(|x| x.k)
    for x in b { assert x.more == -x.at }
    for x in c { assert x.more[0] == x.at and x.more[6] == x.at }
    say("key", a.map(|x| x.at as i64))
    say("key", b.map(|x| x.at))
    say("key", c.map(|x| x.at))
}
fn by<K>(ks: List<K>) {
    var a = List<A<K>>{}
    var b = List<B<K>>{}
    var c = List<C<K>>{}
    for i, k in ks {
        a.push(A{k: k, at: i as i32})
        b.push(B{k: k, at: i, more: -i})
        c.push(C{k: k, at: i, more: [i; 7]})
    }
    a.sort_by(|x, y| x.k < y.k)
    b.sort_by(|x, y| x.k > y.k)
    c.sort_by(|x, y| x.k < y.k)
    say("by", a.map(|x| x.at as i64))
    say("down", b.map(|x| x.at))
    say("by", c.map(|x| x.at))
}
fn show_all<K>(ks: List<K>) {
    var b = List<u8>{}
    b.add("sort")
    for x in ks.sorted() { b.add(" {x}") }
    print(b.str())
}
fn hexed(s: str) -> str {
    var b = List<u8>{}
    for i in 0..s.len / 2 { b.push((digit(s[i * 2]) * 16 + digit(s[i * 2 + 1])) as u8) }
    return b.str()
}
fn digit(c: u8) -> i64 { return if c <= '9' { c as i64 - 48 } else { c as i64 - 87 } }
fn hex_of(s: str) -> str {
    var b = List<u8>{}
    for c in s {
        b.push("0123456789abcdef"[c as i64 >> 4])
        b.push("0123456789abcdef"[c as i64 & 15])
    }
    return b.str()
}
fn main() {
    while let line = read_line() {
        let p = line.split(' ')
        let v = p[2..].to_list()
        match p[0] {
            "i64" => {
                let ks = v.map(|x| x.parse_int()!)
                show_all(ks)
                by(ks)
                by_key(ks)
                for how in 0..4 { mad(ks, how) }
            }
            "i32" => {
                let ks = v.map(|x| x.parse_int()! as i32)
                show_all(ks)
                by(ks)
                by_key(ks)
            }
            "u8" => {
                let ks = v.map(|x| x.parse_int()! as u8)
                show_all(ks)
                by(ks)
                by_key(ks)
            }
            "u64" => {
                let ks = v.map(|x| x.parse_int()! as u64 *% 2)
                show_all(ks)
                by(ks)
                by_key(ks)
            }
            "f64" => {
                let ks = v.map(|x| bits_f64(x.parse_int()! as u64))
                show_all(ks.map(|x| f64_bits(x)).map(|x| bits_f64(x)))
                by(ks)
                by_key(ks)
            }
            "nan" => { by_key(v.map(|x| bits_f64(x.parse_int()! as u64))) }
            "f32" => {
                let ks = v.map(|x| bits_f64(x.parse_int()! as u64) as f32)
                by(ks)
                by_key(ks)
            }
            "str" => {
                let ks = v.map(|x| hexed(x))
                show_all(ks.sorted().map(|x| 1))
                say("lens", ks.sorted().map(|x| x.len))
                var b = List<u8>{}
                b.add("texts")
                for x in ks.sorted() { b.add(" x{hex_of(x)}") }
                print(b.str())
                by(ks)
                by_key(ks)
            }
            else => {
                let ks = v.map(|x| (x.parse_int()! % 7, "{x.len}"))
                by(ks)
                by_key(ks)
            }
        }
        print("end")
    }
}
'''
def signed(x): return x - 2**64 if x >= 2**63 else x
def bits(x): return signed(struct.unpack("<Q", struct.pack("<d", x))[0])
def number(kind, few):
    if few: return r.randrange(few)
    k = r.randrange(6)
    return r.randrange(-50, 50) if k == 0 else r.randrange(-2**63, 2**63) if k == 1 else r.choice([-2**63, 2**63 - 1, 0, -1, 1]) if k == 2 else r.randrange(10**6)
def floating(few):
    if few: return r.choice([-1.5, -0.0, 0.0, 2.5])
    return r.choice([lambda: r.uniform(-1e3, 1e3), lambda: r.randrange(1000) / 8, lambda: r.choice([float("inf"), float("-inf"), 5e-324, -5e-324, 0.0, -0.0]), lambda: 1 + r.random() * 1e-12, lambda: r.uniform(-1, 1) * 10.0**r.randrange(-300, 300)])()
words = [bytes(r.randrange(97, 101) for _ in range(r.randrange(1, 30))) for _ in range(12)]
def text(style, few):
    if few: return words[r.randrange(min(few, len(words)))]
    if style == 0: return bytes(r.randrange(256) for _ in range(r.randrange(12)))
    if style == 1: return b"common/prefix/%d" % r.randrange(10**6)
    if style == 2: return r.choice(words) * r.randrange(3) + r.choice(words)
    if style == 3: return b"\0" * r.randrange(20) + r.choice([b"", b"a"])
    if style == 4: return b"a" * r.randrange(300)
    return r.choice(words) + b"/" + bytes(r.choice(b"01\xff") for _ in range(r.randrange(20)))
def order(xs, key, how):
    n = len(xs)
    if how == 1: xs.sort(key=key)
    if how == 2: xs.sort(key=key, reverse=True)
    if how == 3: w = r.randrange(1, max(n // 3, 2)); xs = [x for i in range(0, n, w) for x in sorted(xs[i:i + w], key=key)]
    if how == 4:
        xs.sort(key=key)
        for _ in range(r.randrange(1, 6)):
            if n: i, j = r.randrange(n), r.randrange(n); xs[i], xs[j] = xs[j], xs[i]
    if how == 5: k = r.randrange(25); xs = sorted(xs[k:], key=key) + xs[:k]
    if how == 6: xs = sorted(xs[:n // 2], key=key) + sorted(xs[n // 2:], key=key, reverse=True)
    return xs
cases = []
for c in range(count):
    kind = r.choice(["i64", "i64", "i32", "u8", "u64", "f64", "f32", "str", "str", "str", "pair", "nan"])
    n = r.choice([r.randrange(4), r.randrange(70), r.randrange(400), r.randrange(400), r.randrange(3000), 30000 if c % 20 == 0 else 2048]); few = r.choice([0, 0, 0, 1, 2, 4, 16]); how = r.randrange(9); style = r.randrange(6)
    if kind == "str": xs = order([text(style, few) for _ in range(n)], lambda x: x, how); keys, words_ = xs, ["x"[:0] + x.hex() for x in xs]
    elif kind in ("f64", "f32", "nan"):
        xs = [floating(few) for _ in range(n)]
        if kind == "f32": xs = [x if abs(x) < 3e38 or x in (float("inf"), float("-inf")) else 1.0 for x in xs]; xs = [struct.unpack("<f", struct.pack("<f", x))[0] for x in xs]
        xs = order(xs, lambda x: x, how)
        if kind == "nan": xs = [x if r.random() < .95 else struct.unpack("<d", struct.pack("<Q", r.choice([0x7FF8000000000000, 0xFFF8000000000000, 0x7FF0000000000001, 0xFFFFFFFFFFFFFFFF])))[0] for x in xs]
        keys, words_ = xs, [str(bits(x)) for x in xs]
    else:
        xs = [number(kind, few) for _ in range(n)]
        if kind == "i32": xs = [(x + 2**31) % 2**32 - 2**31 for x in xs]
        if kind == "u8": xs = [x % 256 for x in xs]
        xs = order(xs, lambda x: x, how); words_ = [str(x) for x in xs]
        keys = [x % 2**63 * 2 for x in xs] if kind == "u64" else [(abs(x) % 7 * (1 if x >= 0 else -1), str(len(str(x)))) for x in xs] if kind == "pair" else xs
    cases.append((kind, keys, " ".join([kind, str(n)] + words_)))
bad = []
def run(how, compiler=fang):
    # one program for each kind of value, four at a time: clang takes long for all of them in one
    def one(kind):
        mine = [i for i, c in enumerate(cases) if c[0] == kind]
        arms = re.split(r"(?m)^(?=            (?:\"\w+\"|else) => )", PROGRAM); p = f"{tmp}/{kind}{how}{compiler != fang}"
        end = arms[-1].index("        }\n        print(\"end\")"); rest = arms[-1][end:]; arms[-1] = arms[-1][:end]
        keep = [a for a in arms[1:] if a.startswith(f'            "{kind}" =>') or kind == "pair" and a.startswith("            else")]
        open(p + ".fang", "w").write(arms[0] + "".join(keep) + ("" if kind == "pair" else "            else => {}\n") + rest)
        b = subprocess.run([compiler, "build", "--quiet", how, p + ".fang", "-o", p], capture_output=True, text=True)
        if b.returncode: return mine, [], b.stdout + b.stderr
        q = subprocess.run([p], input="".join(cases[i][2] + "\n" for i in mine), capture_output=True, text=True, timeout=300)
        return mine, [part.strip("\n").split("\n") for part in q.stdout.split("end\n")[:-1]], q.stderr[-600:] if q.returncode else ""
    got = {}
    with cf.ThreadPoolExecutor(4) as ex:
        for mine, parts, wrong in ex.map(one, sorted({c[0] for c in cases})):
            if wrong: bad.append(f"{how}: {wrong}")
            got.update(zip(mine, parts))
    return [got[i] for i in sorted(got)]
outs = {how: run(how) for how in ("--dev", "--release")}
if old:
    for (kind, _, _), a, b in zip(cases, outs["--release"], run("--release", old)):
        if kind == "nan" and a != b: bad.append("not-a-number as a key: another order than before")
for how, got in outs.items():
    if len(got) != len(cases): bad.append(f"{how}: {len(got)} of {len(cases)} answers"); continue
    for c, ((kind, keys, line), lines) in enumerate(zip(cases, got)):
        n = len(keys); up = sorted(range(n), key=lambda i: keys[i]); down = sorted(range(n), key=lambda i: keys[i], reverse=True)
        for l in lines:
            what, *v = l.split(" ")
            if what == "calls": ok = len("".join(v)) == n
            elif kind == "nan": ok = sorted(map(int, v)) == list(range(n))
            elif what in ("by", "key"): ok = list(map(int, v)) == up
            elif what == "down": ok = list(map(int, v)) == down
            elif what == "lens": ok = list(map(int, v)) == [len(keys[i]) for i in up]
            elif what == "texts": ok = v == ["x" + keys[i].hex() for i in up]
            elif what == "mad": ok = list(map(int, v)) == sorted(keys)
            elif kind == "str": ok = len(v) == n
            elif kind == "f64": ok = [float(x) for x in v] == [keys[i] for i in up]
            else: ok = list(map(int, v)) == [keys[i] for i in up]
            if not ok: bad.append(f"{how} case {c}, {kind}, {n} elements: wrong `{what}`\n  in: {line[:300]}\n  out: {l[:300]}"); break
if bad: print("\n".join(bad[:5])); print("kept:", tmp); sys.exit(1)
shutil.rmtree(tmp); print(f"sorting: {count} lists are in the order that Python gives them")
