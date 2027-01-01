#!/usr/bin/env python3
"""Chains such as `xs.filter(..).map(..).sum()` become one loop where nobody can notice (src/chains.fang). Random chains over random lists, with lambdas
that only look, that fail for some elements, that print, that hold chains of their own, in loops that change what the lambdas look at. Each program is
built with the rewrite, by both backends, and without it (FANG_CHAINS=off): all print the same and end the same way.
(If two lambdas of a chain fail, the message may name the other one; how often that is so is counted.)
usage: fuzz_chains.py FANG COUNT [SEED]"""
import random, shutil, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-fuzzc-")
PRE = """struct P { n: i64, s: str, t: List<i64> }
struct Q { v: i64 }
fn Q.show(self) -> str {
    write("[q{self.v}]")
    return "Q"
}
struct C { at: i64, __k: i64 }
fn C.items(self) -> List<i64> { return [self.at, self.__k] }
enum E { A, B(i64) }
fn P.old(self) -> bool { return self.n > 2 }
fn P.loud(self) -> i64 {
    print("loud {self.n}")
    return self.n
}
fn P.risky(self) -> i64 { return 100 / (self.n - 4) }
fn even(x: i64) -> bool { return x % 2 == 0 }
fn twice(x: i64) -> i64 { return x * 2 }
fn say(x: i64) -> i64 {
    print("say {x}")
    return x
}
fn quiet_say(x: i64) -> i64 { return if x > 5 { say(x) } else { x } }
fn risky(x: i64) -> i64 { return 60 / (x - 3) }
fn deep(x: i64) -> i64 { return if x <= 0 { 0 } else { 1 + deep(x - 2) } }
fn all_of<T>(xs: []T, f: fn(T) -> bool) -> i64 { return xs.filter(f).len }
fn big<T>(xs: []T, lo: T) -> List<T> { return xs.filter(|x| x > lo).map(|x| x + lo) }
fn slow(xs: []i64, k: i64) -> ?i64 {
    for x in xs.map(|x| x + k).filter(|x| x % 2 == 0) { if x > 4 { return x } }
    return none
}
"""
class G:
    def __init__(g, r): g.r = r; g.names = 0
    def name(g): g.names += 1; return g.r.choice(["x", "y", "a", "e", f"v{g.names}", "k", "i"])
    def num(g, x, d=1):
        """a number made from the number x"""
        r = g.r; k = r.random()
        if k < .3: return f"{x} + {r.choice(['1', 'k', '3', 'm', 'x0'])}"
        if k < .45: return f"{x} * {r.choice(['2', 'k', '3'])}"
        if k < .5: return f"{x} % 4"
        if k < .55: return f"{x} +% m"
        if k < .6: return f"{x} & 3"
        if k < .65: return f"100 / ({x} - {r.randrange(0, 12)})"
        if k < .7: return f"bs[{x}]"
        if k < .74: return f"{x} * 1000000000000000000"
        if k < .78: return f"if {g.test(x, 0)} {{ {x} }} else {{ k }}"
        if k < .82: return f"{r.choice(['twice', 'risky', 'deep', 'quiet_say', 'say'])}({x})"
        if k < .86: return f"(seen.get({x}) ?? m)"
        if k < .89: return f"\"{{{x}}}\".len"
        if k < .91: return f"seen[{x}]"
        if k < .94: return f"bs.index_of({x})!"
        if d and k < .98: return g.ends("i64", "bs", "i64", d - 1, x)
        return f"max({x}, k)"
    def test(g, x, d=1):
        r = g.r; k = r.random()
        if k < .35: return f"{x} {r.choice(['>', '<', '!=', '==', '>='])} {r.choice(['2', 'k', '5', 'm'])}"
        if k < .55: return f"{x} % {r.choice(['2', '3', '2', '(' + x + ' - 4)'])} == {r.choice('01')}"
        if k < .65: return f"bs.has({x})"
        if k < .7: return f"even({x})"
        if k < .75: return f"seen.has({x})"
        if k < .8 and d: return f"{g.num(x, 0)} > 3"
        if k < .84: return f"C{{at: {x}}} == C{{at: k}}"
        if k < .88: return f"not ({x} > 1 and {x} < k)"
        if d: return g.ends("i64", "bs", "bool", d - 1, x)
        return f"{x} > 0"
    def text(g, x):
        r = g.r; return r.choice([f"\"{{{x}}}\"", f"\"a{{{x}}}b\"", f"\"{{Q{{v: {x}}}}}\"", f"\"n\".repeat({x} & 3)", f"(\"p\" + \"{{{x}}}\")", f"ws[{x} & 3]", f"ws[{x}]"])
    def expr(g, t, u, x, d=1):
        """an expression of type u from x of type t"""
        r = g.r
        if t == "str": n = r.choice([f"{x}.len", f"({x}.parse_int() ?? 7)", f"{x}.len", f"{x}[0] as i64", f"{x}.parse_int()!"])
        elif t == "P": n = r.choice([f"{x}.n", f"{x}.n", f"{x}.t.len", f"{x}.loud()", f"{x}.risky()", f"{x}.t[0]", f"{x}.t.sum()"])
        elif t == "f64": n = f"({x} as i64)"
        elif t == "pair": n = r.choice([f"{x}.0", f"{x}.1.len", f"{x}.0"])
        elif t == "list": n = r.choice([f"{x}.len", f"{x}.sum()", f"{x}[1]", f"({x}.first() ?? 9)"])
        else: n = x
        if u == "i64": return g.num(n, d) if t == "i64" or r.random() < .4 else n
        if u == "bool":
            if t == "str" and r.random() < .6: return r.choice([f"{x}.len > {r.choice('123')}", f"{x}.starts_with(\"1\")", f"{x}.contains(\"a\")", f"{x} != ws[0]", f"{x} > \"b\""])
            if t == "P" and r.random() < .6: return r.choice([f"{x}.old()", f"{x}.t.has(k)", f"{x}.s == \"b\"", f"{x}.n > k"])
            return g.test(n, d)
        if u == "str": return r.choice([x, f"{x}.upper()", f"({x} + \"!\")", f"{x}.trim()", f"{x}[1..]"]) if t == "str" else f"{x}.s" if t == "P" else g.text(n)
        if u == "f64": return f"({n} as f64) * 0.5"
        if u == "P": return f"P{{n: {n}, s: \"{{{n}}}\", t: [{n}, k]}}" if r.random() < .8 or t == "P" else f"ps[{n} & 1]"
        if u == "pair": return f"({n}, \"{{{n}}}\")"
        if u == "list": return r.choice([f"[{n}, k]", f"{x}.t" if t == "P" else f"[{n}]"])
        raise KeyError(u)
    def lam(g, t, u, d=1):
        r = g.r; x = g.name(); k = r.random()
        if t == "i64" and u == "i64" and k < .06: return r.choice(["twice", "say", "risky"])
        if t == "i64" and u == "bool" and k < .05: return "even"
        e = g.expr(t, u, x, d)
        if k < .7: return f"|{x}| {e}"
        if k < .76: return f"|{x}| {{\n        let w = {e}\n        w\n    }}"
        if k < .8: return f"|{x}| {{\n        if {g.expr(t, 'bool', x, 0)} {{ return {e} }}\n        return {g.expr(t, u, x, 0)}\n    }}"
        if k < .9: return f"|{x}| {{\n        print(\"{r.choice('abc')} {{{x if t != 'P' else x + '.n'}}}\")\n        {e}\n    }}"
        return f"|{x}| {{\n        var w = 0\n        for q in 0..2 {{ w += q }}\n        {e}\n    }}"
    def maybe(g, t, u):
        x = g.name(); return f"|{x}| if {g.expr(t, 'bool', x)} {{ {g.expr(t, u, x)} }} else {{ none }}"
    TYPES = ["i64", "i64", "i64", "i64", "str", "str", "f64", "P", "pair", "list"]
    def steps(g, t, s, n, d=1):
        r = g.r
        for _ in range(n):
            k = r.random()
            if k < .5: s += f".filter({g.lam(t, 'bool', d)})"
            else:
                u = r.choice(g.TYPES)
                if k < .9: s += f".map({g.lam(t, u, d)})"
                else:
                    if u in ("list", "P"): u = "i64"
                    s += f".filter_map({g.maybe(t, u)})"
                t = u
        return s, t
    def source(g):
        r = g.r
        return r.choice([("xs", "i64"), ("xs", "i64"), ("xs", "i64"), ("xs[1..]", "i64"), ("ws", "str"), ("ps", "P"), ("line.split(',')", "str"), ("text.lines()", "str"), ("[3, k, 1]", "i64"), ("bs", "i64"), ("seen.keys", "i64"), ("seen.vals", "i64"), ("bs[1..]", "i64"), ("bs[0..3]", "i64"), ("mv", "i64"), ("vs", "i64"), ("zs[0..]", "i64"), ("mv[1..]", "i64"), ("ps[0..]", "P"), ("zs", "i64"), ("made(k)", "i64"), ("xs.sorted()", "i64"), ("ps[0].t", "i64")])
    def ends(g, t, s, want, d=1, x=None):
        """a chain over s, a list of t, that gives `want`, or anything"""
        r = g.r; s, t = g.steps(t, s, r.choice([0, 1, 1, 2] if d == 0 else [1, 1, 2, 2, 3, 4]), d)
        if want == "i64":
            if r.random() < .3: return f"{s}.count({g.lam(t, 'bool', d)})"
            if r.random() < .3: return f"{s}.len"
            if t != "i64": s += f".map({g.lam(t, 'i64', d)})"
            return r.choice([f"{s}.sum()", f"({s}.largest() ?? 0)", f"({s}.first() ?? 1)", f"({s}.last() ?? 1)", f"{s}.fold(k, |q, w| q +% w)"])
        if want == "bool": return f"{s}.{r.choice(['any', 'all'])}({g.lam(t, 'bool', d)})"
        L = ["", "", "", ".len", f".any({g.lam(t, 'bool')})", f".all({g.lam(t, 'bool')})", f".count({g.lam(t, 'bool')})", f".find({g.lam(t, 'bool')})", ".first()", ".last()", f".fold({r.choice(['0', 'k'])}, |q, w| q +% {g.expr(t, 'i64', 'w')})", ".first()", ".last()", f".partition({g.lam(t, 'bool')})"]
        if t in ("i64", "f64"): L += [".sum()", ".sum()", ".sum()"]
        if t in ("i64", "str", "f64"): L += [".largest()", ".smallest()", ".sorted()", ".join(\"-\")", ".join(ws[0])"]
        if t == "i64": L += [".has(k)", ".index_of(k)", ".has(5)", ".has(say(5))", ".fold(say(1), |q, w| q * 2 + w)", ".index_of(ps[0].n)"]
        if t == "str": L += [".has(\"1\")", ".index_of(ws[1])", ".fold(\"\", |q, w| q + w)"]
        return s + r.choice(L)
    def loop(g):
        r = g.r; s, t = g.source(); s, t = g.steps(t, s, r.choice([1, 1, 2, 3])); v = g.name(); w = f"{v}.n" if t == "P" else v; body = []
        L = ["m += 1", f"bs.push({g.expr(t, 'i64', v, 0)})", "bs[0] = 9", "bs.clear()", "if bs.len > 0 { bs[bs.len - 1] = m }", "if xs.len > 0 { xs[xs.len - 1] = m + 1 }", "if xs.len > 2 { xs[2] = 50 }", "mv[4] = 8", "mv[2] = m", "ws[3] = \"y\"", "ps[2].n = 9", "if ps.len > 2 { ps[2] = P{n: m, s: \"n\", t: [m]} }", "seen[5] = 7", "seen.remove(1)", f"seen[{g.expr(t, 'i64', v, 0)}] = 1", "xs.push(m)", "xs[0] = m", "ws.push(\"z\")", f"ps[0].n += 1", f"print(\"body {{{w}}}\")", f"print(\"body {{{v}}}\")", f"if {g.expr(t, 'bool', v, 0)} {{ continue }}", f"if {g.expr(t, 'bool', v, 0)} {{ break }}", f"if {g.expr(t, 'bool', v, 0)} {{ return }}", f"m = m +% {g.expr(t, 'i64', v, 0)}", f"m = m +% {g.ends(t, '[' + v + ']', 'i64', 0)}"]
        for _ in range(r.choice([1, 1, 2, 3])): body.append(r.choice(L))
        ix = ""
        if r.random() < .25: ix = "j, "; body.append("m = m +% j * 3")
        return f"for {ix}{v} in {s} {{\n        " + "\n        ".join(body) + "\n    }"
    def kernel(g, i):
        r = g.r; out = []
        for _ in range(r.choice([1, 1, 2])):
            k = r.random()
            if k < .35: out.append(g.loop())
            elif k < .42: s, t = g.source(); out.append(f"scratch {{ print({g.ends(t, s, None)}) }}")
            elif k < .47: out.append("var o = [0; 4]\n    par for j in 0..4 { let x0 = j; o[j] = " + G.pure(g.ends("i64", "zs", "i64", 0)) + " }\n    print(o)")
            elif k < .52: out.append(f"let f = |z: i64| {g.ends('i64', 'xs', 'i64', 0)}\n    print(f(1))")
            elif k < .55: out.append(r.choice(["print(all_of(xs, |x| x > k))", "print(all_of(ws, |w| w.len > 1))", "print(big(xs, k))", "print(big(xs, 1).map(|x| x * 2).sum())", "print(slow(xs, k))"]))
            elif k < .6: s, t = g.source(); out.append(f"print(({g.ends(t, s, 'i64')}) + ({g.ends(t, s, 'i64')}))")
            elif k < .65: s, t = g.source(); c, t = g.steps(t, s, 2); out.append(f"var h = {c}\n    h.push(h[0])\n    print(h)\n    print(xs)\n    print(ps)")
            elif k < .7: s, t = g.source(); out.append(f"if {g.ends(t, s, 'bool')} {{ print(1) }}\n    while {g.ends(t, s, 'bool')} {{\n        m += 1\n        if m > 20 {{ break }}\n    }}")
            else: s, t = g.source(); out.append(f"print({g.ends(t, s, None)})")
        return f"fn k{i}(xs0: List<i64>, zs: []i64, k: i64) {{\n    var xs = xs0\n    var m = k + 1\n    let x0 = 2\n    var bs = [5, 1, 4, 0, 2, 3]\n    var ms = [6, 1, 4, 0, 2, 3]\n    let mv = ms.view_mut()\n    let vs = bs[1..]\n    var ws = [\"a\", \"1\", \"bb\", \"12\"]\n    var ps = [P{{n: 1, s: \"a\", t: [1, 2]}}, P{{n: 4, s: \"b\", t: []}}, P{{n: 5, s: \"c\", t: [3]}}]\n    var seen: Map<i64, i64> = {{1: 2, 5: 0}}\n    let line = \"1,22,x,,4\"\n    let text = \"a b\\n12\\r\\n\\n7\"\n    " + "\n    ".join(out) + "\n    print(\"{m} {bs} {seen} {ws} {xs} {ps}\")\n}\n"
    @staticmethod
    def pure(s):
        for a in ("quiet_say", "say"): s = s.replace(a + "(", "twice(").replace(f"({a})", "(twice)")
        return s if "print" not in s and "Q{" not in s else "j"
def first(e): return next((l for l in e.split("\n") if l.startswith("fang: ")), "")
def build(p, exe, mode, **env): return subprocess.run([fang, "build", mode, p, "-o", exe], capture_output=True, text=True, env={**os.environ, **env})
def one(seed):
    r = random.Random(seed); g = G(r); ks = []
    made = "fn made(n: i64) -> List<i64> {\n    print(\"made\")\n    return [n, 4, 2]\n}\n"
    def text(ks): return PRE + made + "".join(ks) + "fn main() {\n    let which = args()[1].parse_int()!\n    let k = args()[2].parse_int()!\n    let xs = args()[3].split(',').filter_map(|s| s.parse_int())\n" + "".join(f"    if which == {i} {{ k{i}(xs, xs, k) }}\n" for i in range(len(ks))) + "}\n"
    p = f"{tmp}/c{seed}.fang"; refused = 0
    # (what does not fit together is left out; what is fine without the rewrite has to be so with it. In a `par for` it is the other way round for some:
    # a lambda that is called in the loop itself is not taken for another one of its type, which prints)
    for i in range(40):
        if len(ks) == 8: break
        k = g.kernel(len(ks)); open(p, "w").write(text(ks + [k]))
        if subprocess.run([fang, "check", p], capture_output=True, env={**os.environ, "FANG_CHAINS": "off"}).returncode: refused += 1
        else: ks.append(k)
    open(p, "w").write(text(ks)); ways = [("--dev", "off"), ("--dev", "on"), ("--release", "on")]; exe = []
    for m, c in ways:
        exe.append(f"{tmp}/{seed}{m}{c}"); q = build(p, exe[-1], m, FANG_CHAINS=c)
        if q.returncode: return "refused" if c == "on" else "crash", p, q.stderr[-800:]
    res = [0, 0, 0, os.path.getsize(exe[0]) != os.path.getsize(exe[1]), refused]
    for i in range(len(ks)):
        for _ in range(4):
            xs = ",".join(str(r.choice([0, 1, 2, 3, 4, 5, 6, 7, 11, -2])) for _ in range(r.choice([0, 1, 3, 5, 9]))); a = [str(i), str(r.choice([0, 1, 2, 3, 5])), xs]
            out = [subprocess.run([x, *a], capture_output=True, text=True, timeout=20) for x in exe]
            for o in out[1:]:
                if (o.returncode, o.stdout) != (out[0].returncode, out[0].stdout) or o.returncode not in (0, 101): return "diff", p, f"{ways[out.index(o)]} {' '.join(a)}\n--- without\n{out[0].stdout[-600:]}{out[0].stderr[:300]}\n--- with\n{o.stdout[-600:]}{o.stderr[:300]}"
            res[out[0].returncode != 0] += 1; res[2] += first(out[0].stderr) != first(out[1].stderr)
    for f in (p, *exe): os.unlink(f)
    return "ok", res, ""
stat = {}; runs = [0] * 5; shown = 0
with cf.ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as ex:
    for kind, p, msg in ex.map(one, range(seed0, seed0 + count)):
        stat[kind] = stat.get(kind, 0) + 1
        if kind == "ok": runs = [a + b for a, b in zip(runs, p)]
        elif shown < 5: shown += 1; print(kind, p, msg, flush=True)
print(f"{stat.get('ok', 0)} of {count} programs with chains agree, {runs[3]} of them changed by the rewrite; {runs[0]} runs gave a result, {runs[1]} stopped, {runs[2]} of these with another message ({runs[4]} tries did not fit together)")
if stat.get("ok", 0) == count: shutil.rmtree(tmp, ignore_errors=True)
sys.exit(stat.get("ok", 0) != count)
