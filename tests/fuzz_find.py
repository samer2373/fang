#!/usr/bin/env python3
"""find, find_from, index, index_from, contains, split, replace and lines against Python: texts of 0 to 200 bytes (and some long ones) from few
letters, cut out at every offset, both backends.        usage: fuzz_find.py FANG [COUNT] [SEED]"""
import os, random, shutil, subprocess, sys, tempfile
fang, count, seed = os.path.abspath(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 4000, int(sys.argv[3]) if len(sys.argv) > 3 else 1
r = random.Random(seed); tmp = tempfile.mkdtemp(prefix="fang-find-")
SOURCE = '''
fn joined(xs: List<str>) -> str { return "{xs.len}:{xs.join("|")}" }
fn main() {
    for line in read_stdin().lines() {
        let p = line.split('\\t')
        // (the text stands between others, as most do that are looked at)
        let a = p[0].parse_int()!
        let s = p[1][a..p[1].len - p[2].parse_int()!]
        let w = p[3]
        let from = p[4].parse_int()!
        let c = p[5][0]
        write_out("{s.rfind(w) ?? -1} {s.find(w) ?? -1} {s.find_from(w, from) ?? -1} {s.contains(w)} {s.index(c) ?? -1} {s.index_from(c, from) ?? -1} ")
        print("{joined(s.split(c))} {joined(s.split(w))} {s.replace(w, "<>")} {s.replace(w, "")}")
    }
}
'''
ins, want = [], []
for i in range(count):
    letters = r.choice(["ab", "ab", "abcdefgh", "a", "abcdefghijklmnopqrstuvwxyz ", "ab\x7f\x01\x02", "\u00e9\u00e8a"])
    def some(n): return "".join(r.choice(letters) for _ in range(n))
    n = r.randrange(200) if i % 50 else r.randrange(5000)
    s = some(n)
    if r.random() < .5: s = "".join(x if r.random() < .05 else "z" for x in s)
    w = some(r.choice([1, 1, 2, 2, 3, 4, 8, 9, 17, 40]))
    if s and r.random() < .5: k = r.randrange(len(s)); w = s[k:k + r.choice([1, 2, 3, 7, 8, 9, 33, 70])]
    # much of it is there at every place: then the search goes another way
    if i % 10 == 0: q = some(r.randrange(1, 12)); s = q * r.randrange(60, 900); w = q * r.randrange(5, 50); k = r.randrange(len(w)); w = r.choice([w[:k] + 'z' + w[k:], w[:k] + w[k + 1:] or 'a', w]); k = r.randrange(len(s)); s = r.choice([s, s + w, s[:k] + w + s[k:]])
    c = r.choice([x for x in letters + "z" if x < "\x80"]); before, after = some(r.randrange(40)), some(r.randrange(40)); b = s.encode(); e = w.encode(); at = r.randrange(-3, len(b) + 4)
    ins.append("\t".join([str(len(before.encode())), before + s + after, str(len(after.encode())), w, str(at), c]))
    def find(x, at): return -1 if at > len(b) else b.find(x, max(at, 0))
    def joined(xs): return f"{len(xs)}:" + "|".join(x.decode() for x in xs)
    want.append(f"{b.rfind(e)} {b.find(e)} {find(e, at)} {'true' if e in b else 'false'} {b.find(c.encode())} {find(c.encode(), at)} {joined(b.split(c.encode()))} {joined(b.split(e))} {s.replace(w, '<>')} {s.replace(w, '')}")
open(f"{tmp}/p.fang", "w").write(SOURCE); bad = []
for m in ("--dev", "--release"):
    b = subprocess.run([fang, "build", "--quiet", m, f"{tmp}/p.fang", "-o", f"{tmp}/p"], capture_output=True, text=True)
    if b.returncode: sys.exit(b.stdout + b.stderr)
    q = subprocess.run([f"{tmp}/p"], input="\n".join(ins).encode(), capture_output=True, timeout=120); got = q.stdout.decode().split("\n")[:-1]
    if q.returncode or len(got) != count: bad.append(f"{m}: exit {q.returncode}, {len(got)} answers {q.stderr.decode()[-300:]}")
    for a, x, y in zip(ins, got, want):
        if x != y: bad.append(f"{m}: {a!r}\n  Fang:   {x!r}\n  Python: {y!r}"); break
if bad: print("\n".join(bad)[:4000]); print("kept:", tmp); sys.exit(1)
shutil.rmtree(tmp); print(f"searching: {count} texts give what Python gives")
