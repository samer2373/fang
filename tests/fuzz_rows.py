#!/usr/bin/env python3
"""Random matches on several values at once, or on one that may be missing (tuples, enums, numbers, texts, bools, optionals, in one another), against what Python says which arm
fits first. Whether something is left out is worked out here, too: such a match must be refused. Usage: fuzz_rows.py FANG [MATCHES [SEED]]"""
import sys, os, random, subprocess, tempfile, shutil, itertools
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 200; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
r = random.Random(seed)
DECL = '''enum C { Red, Blue, Green }
enum V { None_, One(i64), Two(C, bool), Pair((i64, C)), Opt(?C), Deep(&V, &V) }
'''
VAR = {"C": {"Red": [], "Blue": [], "Green": []}, "V": {"None_": [], "One": ["i64"], "Two": ["C", "bool"], "Pair": [("i64", "C")], "Opt": ["?C"], "Deep": ["V", "V"]}}
NAMES = ["i64", "str", "bool", "C", "C", "V", "V", "?i64", "?C", "?str", "tuple", "?tuple"]
def rtype(d=0):
    t = r.choice(NAMES if d < 2 else NAMES[:4])
    if t.endswith("tuple"): x = tuple(rtype(d + 1) for _ in range(r.choice([2, 2, 3]))); return ("?", x) if t[0] == "?" else x
    return t
def opt(t): return t[1:] if isinstance(t, str) and t[0] == "?" else t[1] if isinstance(t, tuple) and t[0] == "?" else None
def tname(t):
    if isinstance(t, str): return t
    return "?" + tname(t[1]) if t[0] == "?" else "(" + ", ".join(map(tname, t)) + ")"
# values: int, str, bool, None, ("v", name, parts), tuple of parts as ("t", parts)
def value(t, d=0):
    if opt(t) is not None: return None if r.random() < .4 else value(opt(t), d)
    if t == "i64": return r.randrange(-1, 3)
    if t == "str": return r.choice("xyz")
    if t == "bool": return r.random() < .5
    if t in VAR: k = r.choice([k for k in VAR[t] if d < 2 or k != "Deep"]); return ("v", k, [value(x, d + 1) for x in VAR[t][k]])
    return ("t", None, [value(x, d) for x in t])
def lit(v): return "none" if v is None else ("true" if v else "false") if isinstance(v, bool) else str(v) if isinstance(v, int) else f'"{v}"'
def code(v, boxed=False):
    if not isinstance(v, tuple): return lit(v)
    if v[0] == "t": return "(" + ", ".join(map(code, v[2])) + ")"
    return ("new V." if boxed else ".") + v[1] + ("(" + ", ".join(code(x, v[1] == "Deep") for x in v[2]) + ")" if v[2] else "")
def shown(v):
    if not isinstance(v, tuple): return "none" if v is None else ("true" if v else "false") if isinstance(v, bool) else str(v)
    return "(" + ", ".join(map(shown, v[2])) + ")" if v[0] == "t" else v[1] + ("(" + ", ".join(map(shown, v[2])) + ")" if v[2] else "")
# patterns: ("_",), ("n", name), ("=", literal), ("v", variant, parts), ("t", None, parts)
def pattern(t, names, d=0, top=False):
    x = r.random()
    if not top and x < .28: return ("_",)
    if not top and x < .45 and names is not None: names.append(f"n{len(names)}"); return ("n", names[-1])
    if opt(t) is not None: return ("=", None) if r.random() < .45 else pattern(opt(t), names, d, True)
    if t in ("i64", "str", "bool"): return ("=", value(t))
    if t in VAR: k = r.choice([k for k in VAR[t] if d < 3 or k != "Deep"]); return ("v", k, [pattern(x, names, d + 1) for x in VAR[t][k]])
    return ("t", None, [pattern(x, names, d) for x in t])
def ptext(p):
    if p[0] in "_n": return p[-1]
    if p[0] == "=": return lit(p[1])
    return ("." + p[1] if p[1] else "") + ("(" + ", ".join(map(ptext, p[2])) + ")" if p[2] else "")
def nones(p, path, out):        # where some arm says `none`
    if p == ("=", None): out.add(path)
    for i, q in enumerate(p[2] if len(p) > 2 else []): nones(q, (*path, p[1], i), out)
def fits(p, v, got, path, at):
    if p[0] == "_": return True
    if p == ("=", None): return v is None
    if p[0] == "n":
        if path in at and v is None: return False
        got[p[1]] = v; return True
    if v is None: return False
    if p[0] == "=": return type(p[1]) == type(v) and p[1] == v
    return p[1] == v[1] and all(fits(a, b, got, (*path, p[1], i), at) for i, (a, b) in enumerate(zip(p[2], v[2])))
def usable(p, t, path, at):     # an optional is only looked into where `none` stands in some arm
    if opt(t) is not None and p[0] not in "_n" and p != ("=", None):
        if path not in at and path != (): return False
        t = opt(t)
    if len(p) < 3: return True
    return all(usable(q, x, (*path, p[1], i), at) for i, (q, x) in enumerate(zip(p[2], VAR[t][p[1]] if p[0] == "v" else t)))
def size(t, d=0):               # how many values `every` gives
    if opt(t) is not None: return 1 + size(opt(t), d)
    if t in VAR: return sum(product(size(x, d + 1) for x in ts) for k, ts in VAR[t].items() if d < 1 or k != "Deep")
    return {"bool": 2, "i64": 5, "str": 4}[t] if isinstance(t, str) else product(size(x, d) for x in t)
def product(xs):
    n = 1
    for x in xs: n *= x
    return n
def every(t, d=0):              # a value for each way the patterns can tell apart
    if opt(t) is not None: return [None] + every(opt(t), d)
    if t == "bool": return [True, False]
    if t == "i64": return [-1, 0, 1, 2, 77]
    if t == "str": return ["x", "y", "z", "other"]
    if t in VAR: return [("v", k, list(c)) for k, ts in VAR[t].items() if d < 1 or k != "Deep" for c in itertools.product(*[every(x, d + 1) for x in ts])]
    return [("t", None, list(c)) for c in itertools.product(*[every(x, d) for x in t])]
def fitting(t, p, d=0):
    if p[0] in "_n": return value(t, d + 1)
    if p[0] == "=": return p[1]
    if opt(t) is not None: t = opt(t)
    return (p[0], p[1], [fitting(x, q, d + 1) for x, q in zip(VAR[t][p[1]] if p[0] == "v" else t, p[2])])
def first(arms, v, at):
    for i, (ps, names) in enumerate(arms):
        for p in ps:
            got = {}
            if fits(p, v, got, (), at): return " ".join([str(i)] + [shown(got[n]) for n in names])
src = [DECL]; main = []; want = []; refused = []; made = 0
while made < count:
    one = r.random() < .4       # one value, not a tuple
    t = r.choice(["?i64", "?str", "?bool", "?C", "?V", "?V", "bool", "V", "i64", "str", ("?", (rtype(1), rtype(1)))]) if one else tuple(rtype() for _ in range(r.choice([2, 2, 2, 3, 4]))); arms = []
    for _ in range(r.randrange(1, 9)):
        several = r.random() < .2; names = []; ps = [pattern(t, None if several else names, 0, not one or several) for _ in range(r.randrange(2, 4) if several else 1)]
        arms.append((ps, names))
    at = set()
    for ps, _ in arms:
        for p in ps: nones(p, (), at)
    if not all(usable(p, t, (), at) for ps, _ in arms for p in ps): continue
    # some values, for every row one that fits, to leave out the arms that never have a turn
    vals = [fitting(t, p) for ps, _ in arms for p in ps for _ in range(12)] + [value(t) for _ in range(30)]
    turn = set()
    for v in vals:
        for q in ((i, j) for i, (ps, _) in enumerate(arms) for j, p in enumerate(ps) if fits(p, v, {}, (), at)): turn.add(q); break
    arms = [([p for j, p in enumerate(ps) if (i, j) in turn], names) for i, (ps, names) in enumerate(arms)]; arms = [a for a in arms if a[0]]
    was = at; at = set()
    for ps, _ in arms:
        for p in ps: nones(p, (), at)
    if not arms or at != was: continue
    style = r.randrange(4); k = len(want); has_else = r.random() < .8
    if not has_else:
        if size(t) > 20000: has_else = True
        else: complete = all(first(arms, v, at) is not None for v in every(t))
    lines = []
    for i, (ps, names) in enumerate(arms):
        b = f'"{i}' + "".join(f" {{{n}}}" for n in names) + '"'
        lines.append(f"        {', '.join(map(ptext, ps))} => {[b, 'return ' + b, '{ print(' + b + ') }', '{ let q = ' + b + chr(10) + ' q }'][style]}")
    if one and size(t) <= 20000 and all(first(arms, v, at) is not None for v in every(t)): has_else = False; complete = True
    if has_else: lines.append(f"        {r.choice(['else', '_'])} => " + ['"else"', 'return "else"', 'print("else")', '"else"'][style])
    apart = not one and r.random() < .6; ps_ = "" if one else ", ".join(f"a{i}: {tname(x)}" for i, x in enumerate(t)); head = "" if one else "(" + ", ".join(f"a{i}" for i in range(len(t))) + ")"
    sig = f"fn f{made}({ps_ if apart else 't: ' + tname(t)}) {'' if style == 2 else '-> str '}{{\n    {['return ', '', '', 'let z = '][style]}match {head if apart else 't'} {{\n" + "\n".join(lines) + "\n    }\n" + ("    return z\n" if style == 3 else "") + "}"
    if not has_else and not complete: refused.append(DECL + sig + "\nfn main() {}\n"); made += 1; continue
    src.append(sig)
    for v in r.sample(vals, 14):
        call = f"f{made}({', '.join(map(code, v[2])) if apart else code(v)})"
        main.append(f"    {call}" if style == 2 else f"    print({call})"); want.append(first(arms, v, at) or "else")
    made += 1
src.append("fn main() {\n" + "\n".join(main) + "\n}")
tmp = tempfile.mkdtemp(prefix="fang-rows-"); f = f"{tmp}/p.fang"; open(f, "w").write("\n".join(src)); bad = 0
for mode in ("--dev", "--release"):
    b = subprocess.run([fang, "build", mode, f, "-o", f"{tmp}/p"], capture_output=True, text=True)
    if b.returncode: print(mode, (b.stdout + b.stderr)[-2500:]); bad += 1; break
    got = subprocess.run([f"{tmp}/p"], capture_output=True, text=True).stdout.splitlines()
    wrong = [(a, w, c) for a, w, c in zip(got, want, main) if a != w]
    if wrong or len(got) != len(want): bad += 1; print(mode, len(got), len(want), wrong[:5])
for i, s in enumerate(refused):
    open(f"{tmp}/r{i}.fang", "w").write(s); b = subprocess.run([fang, "check", f"{tmp}/r{i}.fang"], capture_output=True, text=True); o = b.stdout + b.stderr
    if b.returncode != 1 or "non-exhaustive" not in o: bad += 1; print(f"r{i}: something is left out, and nobody says so", o[-600:])
if bad: print("kept:", f); sys.exit(1)
shutil.rmtree(tmp); print(f"rows: {len(want)} values took the right arm of {len(src) - 2} matches, {len(refused)} that leave something out are refused")
