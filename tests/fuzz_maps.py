#!/usr/bin/env python3
"""Random programs that let maps of numbers grow while something else still holds them or parts of them: copies, lists of keys, arguments beside a call that changes
the map, structs, lists, references, closures, loops. A map that grows writes over its old slots, and nobody may see that. --dev, --release and FANG_TIDY=1 must print
the same, and so must another compiler, if one is given (then without maps written as their two lists: up to 1.2.0 nothing was found in those).
usage: fuzz_maps.py FANG COUNT [SEED] [OTHER_FANG]"""
import concurrent.futures as cf, os, random, shutil, subprocess, sys, tempfile
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
other = os.path.abspath(sys.argv[4]) if len(sys.argv) > 4 else None
tmp = tempfile.mkdtemp(prefix="fang-maps-")
HEAD = """struct Box { m: Map<K, V> = {}, n: i64 = 0 }
struct Far { b: Box, all: List<Map<K, V>> }
fn grow(mut m: Map<K, V>, n: i64, back: i64) -> i64 {
    for i in 0..n { m[(1000 + m.len() * 3) as K] = i as V }
    return back
}
fn grow_box(mut b: Box, n: i64, back: i64) -> i64 { return grow(mut b.m, n, back) }
fn grow_far(f: &mut Far, n: i64, back: i64) -> i64 { return grow(mut f.b.m, n, back) }
fn cut(mut m: Map<K, V>, k: i64) -> i64 {
    m.remove(k as K)
    return k + 1
}
fn sum(m: Map<K, V>, n: i64) -> i64 {
    var s = n * 7 + m.len()
    for k in m.keys { s = (s * 31 + (m.get(k) ?? 77 as V) as i64 + k as i64) % 1000003 }
    for k, v in m { s = (s * 31 + m.index_of(k) + v as i64) % 1000003 }
    return s
}
fn sum_box(b: Box, n: i64) -> i64 { return sum(b.m, n) + b.n }
fn sum_all(all: List<Map<K, V>>, n: i64) -> i64 {
    var s = n
    for m in all { s = (s * 31 + sum(m, n)) % 1000003 }
    return s
}
fn grown(m: Map<K, V>, n: i64) -> Map<K, V> {
    var x = m
    grow(mut x, n, 0)
    return x
}
fn take(m: Map<K, V>, ks: List<K>, vs: List<V>) -> i64 {
    var s = sum(m, ks.len)
    for k in ks { s = (s * 31 + k as i64) % 1000003 }
    for v in vs { s = (s * 31 + v as i64) % 1000003 }
    return s
}
fn some(n: i64, by: i64) -> Set<K> {
    var s = Set<K>{}
    for i in 0..n { s.add((i * by) as K) }
    return s
}
fn add(mut s: Set<K>, n: i64) -> i64 {
    for i in 0..n { s.add((300 + s.len() * 2) as K) }
    return n
}
fn see(s: Set<K>, n: i64) -> i64 {
    var t = n * 31 + s.len()
    for x in s.items() { t = (t * 31 + x as i64) % 1000003 }
    for i in 0..60 { t = (t * 2 + if s.has((i * 7) as K) { 1 } else { 0 }) % 1000003 }
    return t
}
fn fresh(n: i64) -> Map<K, V> {
    var m: Map<K, V> = {}
    for i in 0..n { m[i as K] = (i * 5) as V }
    return m
}
"""
class G:
    def __init__(g, seed): g.r = random.Random(seed); g.n = 0
    def size(g): return g.r.choice([0, 1, 3, 7, 8, 9, 15, 16, 17, 40, 130])
    def place(g): return g.r.choice(["a", "b", "x.m", "l[0]", "l[1]", "f.b.m", "f.all[0]", "mm[1]", "o!"][: 8])
    def call(g, p, back=None):
        r = g.r; n = g.size(); back = back if back is not None else r.randint(0, 9)
        if p == "x.m" and r.random() < .5: return f"grow_box(mut x, {n}, {back})"
        if p == "f.b.m" and r.random() < .6: return f"grow_far(f, {n}, {back})"
        return f"cut(mut {p}, {back})" if r.random() < .15 else f"grow(mut {p}, {n}, {back})"
    def val(g, d=0):
        r = g.r; p = g.place(); q = p if r.random() < .7 else g.place(); c = g.call(q); k = r.randint(0, 11)
        if k == 0: return f"sum({p}, {c})"
        if k == 1: return f"(({p}.get({c} as K) ?? 3 as V) as i64)"
        if k == 2: return f"{p}.index_of({c} as K)"
        if k == 3: return f"take({p}, {p}.keys, if {c} > 4 {{ {p}.vals }} else {{ [] }})"
        if k == 4: return f"(sum({p}, 1) + {c} + sum({p}, 2))"
        if k == 5: return f"sum_box(Box{{m: {p}, n: {c}}}, 2)"
        if k == 6: return f"sum_all([{p}, grown({p}, {g.size()}), fresh({c})], 3)"
        if k == 7: return f"(if {p} == grown({q}, {r.choice([0, 1, 9])}) {{ {c} }} else {{ 0 }})"
        if k == 8: return f"(if {p}.has({r.randint(0, 9)} as K) {{ {p}[({c} * 0 + {r.randint(0, 9)}) as K] as i64 }} else {{ 1 }})"
        if k == 9: return f"sum_all(l, {g.call(r.choice(['l[0]', 'l[1]']))})"
        if k == 10: return f"sum_box(x, {g.call('x.m')})"
        return f"{p}.keys.map(|k| k as i64 + {c if r.random() < .0 else r.randint(0, 9)}).len"
    def stmt(g, d):
        r = g.r; p = g.place(); q = g.place(); g.n += 1; i = g.n; k = r.randint(0, 21); deep = lambda m: "".join(g.stmt(d + 1) for _ in range(r.randint(1, m)))
        if k < 4: return f"s = (s * 31 + {g.val()}) % 1000003\n"
        if k == 4: return f"{p} = {q}\n"
        if k == 5: return f"let c{i} = {p}\nlet k{i} = {p}.keys\nlet v{i} = {p}.vals\n{deep(2)}{g.call(p)}\ns += take(c{i}, k{i}, v{i})\n"
        if k == 6 and not other: return f"{p} = Map<K, V>{{keys: {q}.keys, vals: {q}.vals}}\n"
        if k == 7 and d < 3: return f"for k, v in {p} {{\n if k as i64 > 40 {{ break }}\n {g.call(p)}\n s += k as i64 * 3 + v as i64 + {p}.len()\n}}\n"
        if k == 8 and d < 3: return f"for k in {p}.keys {{\n if k as i64 > 30 {{ break }}\n {p}[(2000 + k as i64 + s % 50) as K] = k as V\n s += {p}.len() + (({p}.get(k) ?? 9 as V) as i64)\n}}\n"
        if k == 9: return f"let g{i} = |n: i64| sum({r.choice(['a', 'b', 'x.m'])}, n)\n{deep(2)}s += g{i}(3)\n"
        if k == 10: return f"scratch {{\n var t = {p}\n grow(mut t, {g.size()}, 0)\n s += sum(t, 1) + sum({p}, 2)\n}}\n"
        if k == 11 and d < 2: return f"for i{i} in 0..{r.choice([2, 5, 60])} {{\n var t = {p}\n {g.call('t')}\n let u{i} = t\n {g.call('t')}\n s = (s + sum(t, i{i}) + sum(u{i}, 2)) % 1000003\n {deep(1)}if {p}.len() > 400 {{ {p} = fresh(i{i} % 20) }}\n}}\n"
        if k == 12: return f"{p}[{g.call(p)} as K] = ({g.call(p)}) as V\n"
        if k == 13: return f"var h{i} = {p}\n{p} = fresh({g.size()})\n{g.call(f'h{i}')}\ns += sum(h{i}, 1)\n{p} = h{i}\n"
        if k == 14: return f"{p}[{r.randint(0, 9)} as K, 0 as V] += {g.call(p)} as V\n"
        if k == 15: return f"{p}.clear()\n{g.call(p)}\n"
        if k == 16: return f"({p}, {q}) = ({q}, {p})\n" if p != q else f"let t{i} = ({p}, {g.call(p)}, {p})\ns += sum(t{i}.0, t{i}.1) + sum(t{i}.2, 1)\n"
        if k > 17:
            a, b = r.choice([("p", "q"), ("q", "p"), ("p", "p")]); c = f"add(mut {a}, {g.size()})"      # (up to 1.2.0 `union` changed the set that it was called on)
            return (f"{a} = {b}\n" if k == 18 else f"let c{i} = {a}\n{c}\ns += see(c{i}, {c})\n" if k == 19 else f"s += see({a}, {c}) + see({a}.{r.choice(['common', 'without'] if other else ['common', 'without', 'union', 'union'])}({b}), 1)\n"
                if k == 20 else f"for x in {a}.items() {{\n if x as i64 > 20 {{ {b}.remove(x) }} else {{ {c} }}\n if {a}.len() > 900 {{ {a} = some(3, 7) }}\n}}\n")
        return f"{g.call(p)}\n"
    def program(g):
        r = g.r; K = r.choice(["i64", "i64", "u64", "i32", "u16", "f64", "f32"]); V = r.choice(["i64", "i64", "f64", "i32", "u16", "f32"])
        body = f"var a = fresh({g.size()})\nvar b = fresh({g.size()})\nvar x = Box{{m: a}}\nvar l = [fresh({g.size()}), b]\nlet f = new Far{{b: x, all: [b]}}\nvar mm: Map<i64, Map<K, V>> = {{}}\nmm[1] = a\nvar s = 0\nvar p = some({g.size()}, 7)\nvar q = some({g.size()}, 3)\n"
        for _ in range(r.randint(3, 9)): body += g.stmt(0) + "print(\"{s}\")\ns = s % 1000003\n"
        body += "print(\"{sum(a, 1)} {sum(b, 1)} {sum(x.m, 1)} {sum_all(l, 1)} {sum(f.b.m, 1)} {sum_all(f.all, 1)} {sum(mm[1], 1)} {see(p, 1)} {see(q, 1)}\")\n"
        import re
        return re.sub(r"\bK\b", K, re.sub(r"\bV\b", V, HEAD + "fn main() {\n" + body + "}\n"))
def one(i):
    src = f"{tmp}/p{i}.fang"; open(src, "w").write(G(seed0 * 100003 + i).program()); said = []
    for c, mode, tidy in [(fang, "--dev", 0), (fang, "--release", 0), (fang, "--dev", 1), (fang, "--release", 1)] + ([(other, "--dev", 0)] if other else []):
        out = f"{tmp}/p{i}.out"; env = dict(os.environ, **({"FANG_TIDY": "1"} if tidy else {}))
        b = subprocess.run([c, "build", mode, src, "-o", out], capture_output=True, text=True, env=env)
        if b.returncode: said.append(("refused", b.stdout + b.stderr)); break
        try: q = subprocess.run([out], capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired: said.append(("slow", "")); break
        said.append((q.returncode, q.stdout + "".join(l + "\n" for l in q.stderr.split("\n") if l.startswith("fang:"))))
    for f in (f"{tmp}/p{i}.out",):
        if os.path.exists(f): os.remove(f)
    if said[-1][0] in ("refused", "slow"): return said[-1][0], src, said[-1][1]
    if any(x != said[0] for x in said): return "bad", src, "\n".join(map(repr, said))
    os.remove(src); return ("fine" if said[0][0] == 0 else "stops"), src, said[0][1]
n = {}
with cf.ThreadPoolExecutor(4) as ex:
    for kind, src, msg in ex.map(one, range(count)):
        n[kind] = n.get(kind, 0) + 1
        if kind == "bad" or "-v" in sys.argv and kind != "fine": print(kind, src, msg[:1500], flush=True)
        elif kind == "refused" and n[kind] <= 2: print("for example:", src, msg[:700])
print(", ".join(f"{v} {k}" for k, v in sorted(n.items())), "of", count, "programs with maps that grow")
if not n.get("bad"): shutil.rmtree(tmp)
sys.exit(1 if n.get("bad") else 0)
