#!/usr/bin/env python3
"""Order of tuples, sets, maps with entries and the functions of lists against Python: random values, both backends.
usage: fuzz_lists.py FANG [COUNT] [SEED]"""
import os, random, subprocess, sys, tempfile
fang, count, seed = os.path.abspath(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 60, int(sys.argv[3]) if len(sys.argv) > 3 else 1
r = random.Random(seed); tmp = tempfile.mkdtemp(prefix="fang-lists-")
BASE = {"i64": lambda: r.choice([-2, -1, 0, 1, 2, 2**63 - 1, -2**63]), "u8": lambda: r.choice([0, 1, 255]), "f64": lambda: r.choice([-1.5, 0.0, 0.25, 2.0]), "str": lambda: r.choice(["", "a", "ab", "b", "é"])}
def typ(deep=0):
    if deep < 2 and r.random() < (.8 if deep == 0 else .25): return tuple(typ(deep + 1) for _ in range(r.randint(2, 4)))
    return r.choice(list(BASE))
def name(t): return t if isinstance(t, str) else "(" + ", ".join(map(name, t)) + ")"
def val(t): return BASE[t]() if isinstance(t, str) else tuple(map(val, t))
def key(v): return v.encode() if isinstance(v, str) else tuple(map(key, v)) if isinstance(v, tuple) else v
def lit(v):
    if isinstance(v, tuple): return "(" + ", ".join(map(lit, v)) + ")"
    return f'"{v}"' if isinstance(v, str) else "i64.min" if v == -2**63 else str(v)
def many(vs): return "[" + ", ".join(map(lit, vs)) + "]"
def b(x): return "true" if x else "false"
def uniq(vs): return list(dict.fromkeys(vs))
out = []
for i in range(count):
    t = typ(); n = name(t); xs = [val(t) for _ in range(r.randint(1, 9))]; ys = [val(t) for _ in range(r.randint(1, 6))]; k = typ(1); ks = [val(k) for _ in xs]
    x, y = r.choice(xs), r.choice(ys); at = r.randint(-2, 10); L = f"List<{n}>"; a = []
    for op, f in (("<", lambda p, q: p < q), (">", lambda p, q: p > q), ("<=", lambda p, q: p <= q), (">=", lambda p, q: p >= q)): a.append(f"({lit(x)} as_ {op} y) == {b(f(key(x), key(y)))}".replace(lit(x) + " as_", "x"))
    srt = sorted(xs, key=key); a.append(f"xs.sorted() == {many(srt)}")
    a.append(f"xs.largest()! == {lit(max(xs, key=key))} and xs.smallest()! == {lit(min(xs, key=key))}")
    a.append(f"xs.get({at}) == " + (lit(xs[at]) if 0 <= at < len(xs) else "none"))
    s, u = uniq(xs), uniq(ys)
    a.append(f"set_of(xs).items() == {many(s)} and set_of(xs).union(set_of(ys)).items() == {many(uniq(xs + ys))}")
    for f, w in (("common", [v for v in s if v in u]), ("without", [v for v in s if v not in u])): a.append(f"set_of(xs).{f}(set_of(ys)).len() == {len(w)}" + (f" and set_of(xs).{f}(set_of(ys)).items() == {many(w)}" if w else ""))
    a.append(f"set_of(xs).within(set_of(ys)) == {b(set(s) <= set(u))} and set_of(xs).has(y) == {b(y in s)}")
    yes, no = [v for v in xs if key(v) < key(y)], [v for v in xs if not key(v) < key(y)]
    a.append(f"xs.partition(|v| v < y).0.len == {len(yes)} and xs.partition(|v| v < y).1 == xs.filter(|v| not (v < y))")
    a.append(f"xs.filter_map(|v| if v < y {{ some_{i}(v) }} else {{ none }}).len == {len(yes)}")
    a.append(f"xs.zip(ks).len == {len(xs)} and xs.zip(ks)[{len(xs) - 1}] == ({lit(xs[-1])}, {lit(ks[-1])})")
    d = dict(zip(xs, ks)); a.append(f"map_({i}, xs, ks) == {len(d)}".replace(f"map_({i}, ", f"map_{i}("))
    by = [p[1] for p in sorted(zip(ks, range(len(xs))), key=lambda p: key(p[0]))]
    body = "\n".join(f"    assert {q}" for q in a)
    entries = ", ".join(f"{lit(p)}: {lit(q)}" for p, q in zip(xs, ks)); pairs = "[" + ", ".join(f"({lit(p)}, {lit(q)})" for p, q in d.items()) + "]"
    out.append(f"""fn some_{i}(v: {n}) -> ?{n} {{ return v }}
fn map_{i}(xs: {L}, ks: List<{name(k)}>) -> i64 {{
    let m: Map<{n}, {name(k)}> = {{{entries}}}
    let pairs: List<({n}, {name(k)})> = {pairs}
    assert m.pairs() == pairs
    for p, q in m {{ assert m[p] == q and (m[p] ?? ks[0]) == q }}
    return m.len()
}}
test "{i}" {{
    let xs: {L} = {many(xs)}
    let ys: {L} = {many(ys)}
    let ks: List<{name(k)}> = {many(ks)}
    let x: {n} = {lit(x)}
    let y: {n} = {lit(y)}
{body}
    var order: List<({name(k)}, i64)> = []
    for i, k in ks {{ order.push((k, i)) }}
    order.sort_by_key(|p| p.0)
    assert order.map(|p| p.1) == {by}
}}
""")
p = f"{tmp}/p.fang"; open(p, "w").write("\n".join(out)); bad = 0
for m in ("--dev", "--release"):
    q = subprocess.run([fang, "test", m, p], capture_output=True, text=True, timeout=600)
    if q.returncode: bad += 1; print(m, (q.stdout + q.stderr)[-2500:])
if bad: print("kept:", p); sys.exit(1)
import shutil; shutil.rmtree(tmp); print(f"lists: {count} programs with random types do what Python does")
