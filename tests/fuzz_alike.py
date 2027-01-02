#!/usr/bin/env python3
"""Random `match` statements whose arms do nearly the same (src/alike.fang): release builds look up what differs, and must print what a dev build prints and stop
where it stops, with the same message. usage: fuzz_alike.py FANG [COUNT] [SEED]"""
import os, random, re, subprocess, sys, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 60; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-alike-")
TYPES = {"i64": (-2**63, 2**63 - 1), "i32": (-2**31, 2**31 - 1), "u8": (0, 255), "i8": (-128, 127), "u16": (0, 65535), "u32": (0, 2**32 - 1), "u64": (0, 2**64 - 1)}
WAYS = ["A", "B", "C", "D", "E"]
def program(r):
    t = r.choice(list(TYPES)); lo, hi = TYPES[t]; out = []
    small = lambda: str(r.choice([0, 1, 1, 1, 2, 3] if r.random() < .97 else [7, 10, 64, 100, hi, hi - 1, hi // 2 + 1]))      # the last three: for `u64` too large for a signed entry of the table
    edge = lambda: str(r.choice([lo, lo + 1, hi, hi - 1, hi - 2, hi // 2, 0, 1, 2, 5]) if r.random() < .02 else r.randrange(20, 60))
    out.append(f"struct P {{ x: {t}, y: {t}, z: {t}, n: i64, in_: Q }}\nstruct Q {{ u: {t}, v: {t} }}\nenum Way {{ {', '.join(WAYS)} }}\nenum Big {{ One, Two, Three(str), Four(i64) }}")
    def value(p, q, shape, same):
        k = [small() if same is None or r.random() < .7 else same[i] for i in range(3)]
        a = p if r.random() < .99 else q
        e = {0: f"{a} + {k[0]}", 1: f"{a} - {k[0]}", 2: f"{a} + {k[0]} - {k[1]}", 3: f"{a} * {k[0]}", 4: k[0], 5: f"{a} ^ {k[0]}", 6: f"{a} + {k[0]} + {k[1]} - {k[2]}"}[r.choice(shape)]
        return e
    calls = []
    for f in range(8):
        where = r.choice(["list", "list", "list", "slice", "ref", "self", "vars", "vars", "rows"]); over = r.choice(["int", "int", "u8", "way", "big"]); n = r.randrange(3, 6)
        base = {"list": "ps[i]", "slice": "ps[i]", "ref": "p", "self": "p", "vars": "p", "rows": "rs[i].ps[j]"}[where]
        fields = r.sample(["x", "y", "z", "in_.u", "in_.v"], r.randrange(1, 4)) if where != "rows" and r.random() < .9 else ["x", "y"]
        place = lambda: r.choice(["a", "b", "c"]) if where == "vars" and r.random() < .6 else f"{base}.{r.choice(fields)}"
        shape = r.choice([[0, 1, 2], [0, 1], [0, 1, 2, 6], [3], [4], [5], [0], list(range(7))]); plus = r.random() < .4; rest = r.choice([None, None, "%", "/", "&"]); m = r.choice(["7", "64", "100", "3"]); same = [small() for _ in range(3)]
        def sets(p):
            if plus:
                return f"{p} {r.choice(['+=', '-=', '+=', '-=', '*=' if r.random() < .02 else '+='])} {small()}"
            v = value(p, place(), shape, same); return f"{p} = ({v}) {rest} {m if r.random() < .99 else '9'}" if rest else f"{p} = {v}"
        arms = []
        def body():
            c = r.random(); k = 0 if c < (.15 if where in ('vars', 'self') else .01) else 1 if c < .8 or where not in ("vars", "self") else 2
            return [sets(place()) for _ in range(k)]
        labels = {"int": [str(k) for k in range(n)], "u8": [f"'{c}'" for c in "abcde"[:n]], "way": ["." + w for w in WAYS], "big": [".One", ".Two", ".Three(s)", ".Four(k)"]}[over]
        if over in ("int", "u8") and r.random() < .2: labels[0] += ", " + {"int": "77", "u8": "'x'"}[over]
        if over in ("way", "big") and r.random() < .4: labels[-1] = "else"
        if over in ("int", "u8"): labels.append("else")
        text = "\n".join(f"        {l} => {{ {'; '.join(body())} }}" for l in labels)
        want = {"int": "w % 7", "u8": "\"abcdex\"[w % 6]", "way": "way(w)", "big": "big(w)"}[over]
        pre = f"    var a: {t} = {edge()}\n    var b: {t} = {edge()}\n    var c: {t} = 3\n" if where == "vars" else ""
        if where == "vars": pre += "    var p = ps[0]\n"
        sig = {"list": "mut ps: List<P>, i: i64, w: i64", "slice": "ps: [mut]P, i: i64, w: i64", "ref": "p: &mut P, i: i64, w: i64", "self": "mut p: P, i: i64, w: i64", "vars": "ps: List<P>, i: i64, w: i64", "rows": "mut rs: List<R>, i: i64, j: i64, w: i64"}[where]
        ret = ""; end = ""
        if where == "vars": ret = " -> str"; end = '\n    return "{a} {b} {c} {p.x} {p.y} {p.z} {p.in_.u} {p.in_.v}"'
        out.append(f"fn f{f}({sig}){ret} {{\n{pre}    match {want} {{\n{text}\n    }}{end}\n}}")
        at = lambda: r.choice(["0", "1", "2"] if where != "rows" else ["0"]) if r.random() < .992 else r.choice(["3", "-1", "9"])
        for _ in range(10):
            w = r.randrange(0, 12)
            calls.append({"list": f"f{f}(mut ps, {at()}, {w})", "slice": f"f{f}(ps.view_mut(), {at()}, {w})", "ref": f"f{f}(one, 0, {w})", "self": f"f{f}(mut ps[{r.randrange(3)}], 0, {w})", "vars": f"print(f{f}(ps, 0, {w}))", "rows": f"f{f}(mut rs, {at()}, {at()}, {w})"}[where])
    out.append('struct R { ps: List<P> }\nfn way(w: i64) -> Way { return match w % 5 { 0 => .A, 1 => .B, 2 => .C, 3 => .D, else => .E } }\nfn big(w: i64) -> Big { return match w % 4 { 0 => .One, 1 => .Two, 2 => .Three("s{w}"), else => .Four(w) } }')
    out.append("fn show(p: P) { print(\"{p.x} {p.y} {p.z} {p.n} {p.in_.u} {p.in_.v}\") }")
    one = lambda: f"P{{x: {edge()}, y: {edge()}, z: {edge()}, n: 5, in_: Q{{u: {edge()}, v: {edge()}}}}}"
    r.shuffle(calls)
    out.append(f"fn main() {{\n    var ps = [{one()}, {one()}, {one()}]\n    var rs = [R{{ps: [{one()}, {one()}]}}, R{{ps: [{one()}]}}, R{{ps: [{one()}, {one()}, {one()}]}}]\n    let one = new {one()}")
    for i, c in enumerate(calls):
        out.append("    " + c)
        if i % 3 == 0: out.append("    for p in ps { show(p) }\n    for q in rs { for p in q.ps { show(p) } }\n    show(one)" if i % 9 == 0 else f"    show(ps[{i % 3}])\n    show(one)")
    out.append("}"); return "\n".join(out) + "\n"
def one(k):
    src = program(random.Random(seed * 1000003 + k)); p = f"{tmp}/{k}.fang"; open(p, "w").write(src); got = []
    for mode in ("--dev", "--release"):
        x = f"{tmp}/{k}x"; b = subprocess.run([fang, "build", mode, "--quiet", p, "-o", x], capture_output=True, text=True, timeout=120)
        if b.returncode: return ("refused" if mode == "--dev" else "bad"), b.stdout + b.stderr, src, 0
        q = subprocess.run([x], capture_output=True, text=True, timeout=20, env={**os.environ, "FANG_TRACE": "0"})
        got.append((q.returncode, q.stdout, q.stderr.split("\n")[0]))
    c = subprocess.run([fang, "emit-c", p], capture_output=True, text=True).stdout
    return ("ok" if got[0] == got[1] else "bad"), f"{got[0][0]} {got[0][2]}\n{got[1][0]} {got[1][2]}\n{got[0][1][-300:]}\n---\n{got[1][1][-300:]}", src, (len(re.findall(r"b8 o=0; u64 j", c)), got[0][0] != 0)
bad = refused = tables = stops = 0
with ThreadPoolExecutor(int(os.environ.get("FUZZ_JOBS", "4"))) as ex:
    for k, (s, m, src, n) in enumerate(ex.map(one, range(count))):
        if n: tables += n[0]; stops += n[1]
        if s == "refused":
            refused += 1
            if "-v" in sys.argv: print(m[:400])
        if s == "bad":
            bad += 1
            if bad <= 3: open(f"{tmp}/../fang-alike-bad{k}.fang", "w").write(src); print(f"### {seed}/{k} (kept as {tempfile.gettempdir()}/fang-alike-bad{k}.fang)\n{m}")
shutil.rmtree(tmp, ignore_errors=True)
if refused * 2 > count or tables < count: bad += 1; print("the generator does not fit any more")
print(f"{count - refused - bad} of {count - refused} programs do the same with what differs looked up, {tables} times in all; {stops} stop with a mistake, {refused} refused")
sys.exit(1 if bad else 0)
