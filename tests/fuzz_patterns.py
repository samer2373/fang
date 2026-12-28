#!/usr/bin/env python3
"""Random patterns within patterns, against what Python says which arm fits first. Usage: fuzz_patterns.py FANG [MATCHES [SEED]]"""
import sys, os, random, subprocess, tempfile, shutil
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 300; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
r = random.Random(seed)
# every level: no value, a number, a text, the next level alone, and before or behind a number
T = "enum T0 { A, B(i64), C(str), Z(str, i64) }\n" + "".join(f"enum T{l} {{ A, B(i64), C(str), D(T{l-1}), E(T{l-1}, i64), F(i64, T{l-1}) }}\n" for l in (1, 2))
kinds = lambda l: "ABCZ" if l == 0 else "ABCDEF"
parts = {"A": "", "B": "i", "C": "s", "Z": "si", "D": "t", "E": "ti", "F": "it"}
def value(l):
    k = r.choice(kinds(l) + ("DEF" if l else ""))
    return (k, [r.randrange(4) if p == "i" else r.choice("xyz") if p == "s" else value(l - 1) for p in parts[k]])
def text(v):
    return "." + v[0] + (f"({', '.join(text(x) if isinstance(x, tuple) else str(x) if isinstance(x, int) else chr(34) + x + chr(34) for x in v[1])})" if v[1] else "")
def pattern(l, names, bind):
    k = r.choice(kinds(l) + ("DEF" if l else "")); ps = []
    # Z looks into its text only, E and F into their enum: one value of a variant
    for p in parts[k]:
        if p == "t" and r.random() < .75: ps.append(pattern(l - 1, names, bind))
        elif (p == "s" or p == "i" and k == "B") and r.random() < .4: ps.append(("=", r.randrange(4) if p == "i" else r.choice("xyz")))
        elif bind and r.random() < .7: names.append(f"v{len(names)}"); ps.append(("n", names[-1]))
        else: ps.append(("n", "_"))
    return (k, ps)
def ptext(p):
    if p[0] == "=": return str(p[1]) if isinstance(p[1], int) else f'"{p[1]}"'
    if p[0] == "n": return p[1]
    return "." + p[0] + (f"({', '.join(map(ptext, p[1]))})" if p[1] else "")
def fits(p, v, got):
    if p[0] == "=": return p[1] == v
    if p[0] == "n":
        if p[1] != "_": got[p[1]] = v
        return True
    return p[0] == v[0] and all(fits(a, b, got) for a, b in zip(p[1], v[1]))
def fitting(l, p):      # a value for the pattern
    return (p[0], [q[1] if q[0] == "=" else fitting(l - 1, q) if q[0] != "n" else r.randrange(4) if k == "i" else r.choice("xyz") if k == "s" else value(l - 1) for k, q in zip(parts[p[0]], p[1])])
def covers(a, b):       # everything that `b` fits, `a` fits
    if a[0] == "n": return True
    if a[0] == "=" or b[0] in "=n": return a[:2] == b[:2]
    return a[0] == b[0] and all(covers(x, y) for x, y in zip(a[1], b[1]))
def show(v): return f"{v[0]}" + (f"({', '.join(show(x) if isinstance(x, tuple) else str(x) for x in v[1])})" if v[1] else "")
src = [T]; want = []; main = []
for m in range(count):
    l = r.choice((1, 2, 2)); arms = []; seen = []
    for a in range(r.randrange(1, 9)):
        names = []; several = r.random() < .3
        ps = [pattern(l, names, not several) for _ in range(r.randrange(2, 4) if several else 1)]
        # one that is covered already would be refused
        ps = [p for i, p in enumerate(ps) if not any(covers(q, p) for q in seen + ps[:i])]
        if not ps: continue
        # all of an arm's patterns at one place, so none may cover part of another
        if any(covers(p, q) for p in ps for q in ps if p is not q): continue
        seen += ps; arms.append((ps, names))
    if not arms: continue
    body = lambda i, names: f'"{i}' + "".join(f" {{{n}}}" for n in names) + '"'
    lines = []
    style = r.randrange(3)
    for i, (ps, names) in enumerate(arms):
        b = body(i, names); lines.append(f"        {', '.join(map(ptext, ps))} => {[b, 'return ' + b, '{ print(' + b + ') }'][style]}")
    lines.append(f"        else => {[body('else', []), 'return ' + body('else', []), 'print(' + body('else', []) + ')'][style]}")
    head = [f"    return match t {{", "    match t {", "    match t {"][style]
    src.append(f"fn f{m}(t: T{l}) {'' if style == 2 else '-> str '}{{\n{head}\n" + "\n".join(lines) + "\n    }\n}")
    for _ in range(12):
        v = fitting(l, r.choice(seen)) if r.random() < .7 else value(l); out = "else"
        for i, (ps, names) in enumerate(arms):
            got = {}
            if any(fits(p, v, got) for p in ps): out = " ".join([str(i)] + [show(got[n]) if isinstance(got[n], tuple) else str(got[n]) for n in names]); break
        want.append(out); main.append(f"    f{m}({text(v)})" if style == 2 else f"    print(f{m}({text(v)}))")
src.append("fn main() {\n" + "\n".join(main) + "\n}")
tmp = tempfile.mkdtemp(prefix="fang-patterns-"); f = f"{tmp}/p.fang"; open(f, "w").write("\n".join(src)); bad = 0
for mode in ("--dev", "--release"):
    b = subprocess.run([fang, "build", mode, f, "-o", f"{tmp}/p"], capture_output=True, text=True)
    if b.returncode: print(mode, b.stdout[-3000:], b.stderr[-3000:]); bad += 1; break
    got = subprocess.run([f"{tmp}/p"], capture_output=True, text=True).stdout.splitlines()
    wrong = [(a, w, c) for a, w, c in zip(got, want, main) if a != w]
    if wrong or len(got) != len(want): bad += 1; print(mode, len(got), len(want), wrong[:5])
if bad: print("kept:", f); sys.exit(1)
shutil.rmtree(tmp); print(f"patterns: {len(want)} values took the right arm of {len(src) - 2} matches")
