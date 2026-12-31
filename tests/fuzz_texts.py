#!/usr/bin/env python3
"""Random programs that join texts in all ways and keep the old ones: a text that was joined last grows in its place (`__join2` in std/core), and nobody
may notice. Python works out what must come out; both backends must agree, also when every loop gives its memory back in every round.
usage: fuzz_texts.py FANG PROGRAMS [SEED]"""
import random, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-fuzzx-")
HEAD = """struct Box { s: str, all: List<str> }
fn glue(a: str, b: str) -> str { return a + b }
fn wrap(a: str) -> str {
    var t = a
    for i in 0..3 { t = t + "{i}" }
    return "<{t}>"
}
fn far(b: &mut Box, a: str) -> str {
    b.s = b.s + a
    b.all.push(b.s)
    return b.s
}
fn cut(s: str, i: i64, j: i64) -> str {
    let a = min(i, s.len)
    return s[a..max(a, min(j, s.len))]
}
"""
class P:
    def __init__(s, seed): s.r = random.Random(seed); s.n = 0; s.old = []; s.long = seed % 2 == 1     # (from 1024 bytes on a text gets room to grow)
    def lit(s): return "".join(s.r.choice("abcxyz.-") for _ in range(s.r.choice([0, 1, 1, 2, 5, 15, 16, 17, 40])))
    # an expression: Fang's text, and a function from the variables to its value
    def ex(s, vs, deep=0):
        r = s.r; z = r.random()
        if z < .45 or deep > 2: v = r.choice(vs); return v, lambda e: e[v]
        if z < .55: t = s.lit(); return f'"{t}"', lambda e: t
        a, fa = s.ex(vs, deep + 1)
        if z < .7: b, fb = s.ex(vs, deep + 1); return f"{a} + {b}" if a[0] != '"' else f"glue({a}, {b})", lambda e: fa(e) + fb(e)
        if z < .8:
            v, w = r.choice(vs), r.choice(vs); t = r.choice(["", "", "-", "~~"]); k = r.randrange(200); wide = r.choice(["", "", "", ":5"])
            return f'"{{{v}}}{t}{{{k}{wide}}}{{{w}}}"', lambda e: e[v] + t + (str(k).rjust(5) if wide else str(k)) + e[w]
        if z < .85: v, w = r.choice(vs), r.choice(vs); return f'"{{{v}}}{{{w}}}"', lambda e: e[v] + e[w]
        if z < .9: i, j = sorted((r.randrange(30), r.randrange(30))); return f"cut({a}, {i}, {j})", lambda e: fa(e)[i:j]
        if z < .95: return f"wrap({a})", lambda e: "<" + fa(e) + "012>"
        def go(e): t = fa(e); e["box"][0] += t; e["box"][1].append(e["box"][0]); return e["box"][0]
        return f"far(b, {a})", go
    # statements; the Python side is a list of functions
    def body(s, vs, depth, own):
        r = s.r; out = []; py = []; pad = "    " * (depth + 1); vs = list(vs); own = list(own)
        for _ in range(r.randrange(2, 8)):
            z = r.random()
            if z < .25:
                s.n += 1; v = f"v{s.n}"; x, f = s.ex(vs); out.append(f"{pad}var {v} = {x}"); vs.append(v); own.append(v)
                py.append(lambda e, v=v, f=f: e.__setitem__(v, f(e)))
            elif z < .55 and own:
                v = r.choice(own); y, g = s.ex(vs); out.append(f"{pad}{v} = {v} + {y}" if r.random() < .5 or "far(" in y else f"{pad}{v} += {y}")
                def go(e, v=v, g=g): a = e[v]; e[v] = a + g(e)
                py.append(go)
            elif z < .65 and own:
                v = r.choice(own); k = r.randrange(99); out.append(f'{pad}{v} = "{{{v}}}{{{k}}},"'); py.append(lambda e, v=v, k=k: e.__setitem__(v, f"{e[v]}{k},"))
            elif z < .75:
                x, f = s.ex(vs); out.append(f"{pad}keep.push({x})") if depth == 0 or not s.scr else out.append(f"{pad}print({x})")
                if depth == 0 or not s.scr: py.append(lambda e, f=f: e["keep"].append(f(e)))
                else: py.append(lambda e, f=f: e["out"].append(f(e)))
            elif z < .8:
                x, f = s.ex(vs); s.n += 1; l = f"l{s.n}"; t = s.lit(); v = f"v{s.n}"
                out += [f"{pad}var {l} = List<u8>{{}}", f"{pad}{l}.add({x})", f'{pad}let {v} = {l}.str() + "{t}"', f'{pad}{l}.add("later")', f'{pad}{l}[0] = 63', f"{pad}print({l}.str())"]; vs.append(v)
                def go(e, f=f, t=t, v=v): a = f(e); e[v] = a + t; e["out"].append("?" + (a + "later")[1:])
                py.append(go)
            elif depth < 2:
                kind = r.choice(["for", "for", "scratch"]); was = s.scr
                if kind == "scratch":
                    s.scr = True; o, p = s.body(vs, depth + 1, []); s.scr = was
                    if any("far(" in q for q in o): continue
                    out += [f"{pad}scratch {{"] + o + [f"{pad}}}"]
                    def go(e, p=p):
                        for q in p: q(e)
                    py.append(go)
                else:
                    n = r.randrange(1, 5); o, p = s.body(vs, depth + 1, own); out += [f"{pad}for i{depth} in 0..{n} {{"] + o + [f"{pad}}}"]
                    def go(e, p=p, n=n):
                        for _ in range(n):
                            if sum(len(x) for x in e["keep"]) + sum(len(x) for x in e["box"][1]) + sum(len(x) for x in e.values() if isinstance(x, str)) > (6000000 if s.long else 300000): raise OverflowError
                            for q in p: q(e)
                    py.append(go)
        return out, py
    def make(s):
        s.scr = False; o, p = s.body(["a", "k"], 0, ["a"])
        return HEAD + 'fn main() {\n    let k = "k"\n    var a = ' + ('"0123456789abcdef".repeat(70)' if s.long else '"a"') + ' + k\n    var keep: List<str> = []\n    let b = new Box{s: "", all: []}\n' + "\n".join(o) + '\n    for x in keep { print(x) }\n    for x in b.all { print(x) }\n    print(a + "|" + b.s)\n}\n', p
def one(seed):
    p = P(seed); src, py = p.make(); e = {"k": "k", "a": ("0123456789abcdef" * 70 if p.long else "a") + "k", "keep": [], "out": [], "box": ["", []]}
    try:
        for q in py: q(e)
    except OverflowError: return ("skipped", 0)
    want = "".join(x + "\n" for x in e["out"] + e["keep"] + e["box"][1] + [e["a"] + "|" + e["box"][0]]); f = f"{tmp}/p{seed}.fang"; open(f, "w", encoding="utf-8").write(src)
    for mode, tidy in [("--dev", "0" if len(want) < 20000 else "3000")] + ([("--release", "300"), ("--release", None)] if seed % 4 == 0 else []):
        env = {k: v for k, v in os.environ.items() if k != "FANG_TIDY"}
        if tidy: env["FANG_TIDY"] = tidy
        r = subprocess.run([fang, "build", "--quiet", mode, f, "-o", f + ".x"], capture_output=True, text=True, encoding="utf-8", env=env)
        if r.returncode: return ("REFUSED", f"{f}: {r.stderr[:700]}")
        r = subprocess.run([f + ".x"], capture_output=True, timeout=60, env=env); got = r.stdout.decode("utf-8", "replace"); os.unlink(f + ".x")
        if got != want:
            g, w = got.split("\n"), want.split("\n"); i = next((i for i, (x, y) in enumerate(zip(g + [""], w + [""])) if x != y), 0)
            return ("WRONG", f"{f} {mode} tidy {tidy} line {i}: {(g + ['-'])[min(i, len(g))][:100]!r} instead of {(w + ['-'])[min(i, len(w))][:100]!r} {r.stderr[:300]}")
    os.unlink(f); return ("ok", want.count("\n"))
with cf.ThreadPoolExecutor(min(8, os.cpu_count())) as ex: res = list(ex.map(one, range(seed0 * 100000, seed0 * 100000 + count)))
bad = [r for r in res if r[0] not in ("ok", "skipped")]
for r in bad[:4]: print(*r)
print(f"{sum(r[0] == 'ok' for r in res)} of {count} programs right, {sum(r[0] == 'skipped' for r in res)} too long, {sum(r[1] for r in res if r[0] == 'ok')} texts compared"); sys.exit(bool(bad))
