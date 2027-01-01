#!/usr/bin/env python3
"""Random programs whose loops change what lies outside of them: they must print the same whether loops give memory back never, now and then,
or in every round (and overwrite it). usage: fuzz_tidy.py FANG [COUNT] [SEED]"""
import os, random, subprocess, sys, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 200; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-tidy-")
HEAD = '''struct P { name: str, tags: List<str>, n: i64, more: ?str }
struct Box { ps: List<P>, by: Map<str, List<str>>, last: E, two: (str, List<i64>) }
enum E { None_, Text(str), Many(List<str>, i64), Deep(P), Kids(List<E>) }
fn mark(i: i64) -> str { return "m{i % 97}" }
fn change(mut p: P, i: i64) { p.name = "c{i}{p.name.len}"
    p.tags.push(mark(i)) }
fn changed(p: P, i: i64) -> P { var q = p
    q.tags.push("q{i}")
    return q }
fn same(p: P) -> P { return p }
fn fill(mut xs: List<str>, i: i64) { for k in 0..i % 5 { xs.push("f{k}{i}") } }
fn grown(mut p: P, mut m: Map<str, List<str>>, mut e: E, i: i64) -> str { var all = ""
    for k in 0..i % 6 { all = "{all}{k}{p.name.len}"
        p.tags.push(all)
        m[mark(k), []].push("g{all}")
        if k % 3 == 1 { e = .Many(p.tags, k) }
        if p.tags.len > 8 { p.tags = [all, p.name] } }
    return all }
fn tree(mut n: i64, deep: i64, mut said: List<str>) -> E { var kids: List<E> = []
    while n > 0 and deep < 4 { n -= 1
        kids.push(if n % 3 == 0 { E.Text("k{n}") } else { tree(mut n, deep + 1, mut said) })
        said.push("d{deep}n{n}")
        if said.len > 9 { said.remove(0) } }
    return .Kids(kids) }
fn joined(xs: []str) -> str { return "{xs.len}:{xs.join(",")}" }
fn code(s: str) -> i64 { var h = 7
    for c in s { h = (h * 31 + c as i64) % 1000003 }
    return h }
fn at(xs: List<str>, i: i64) -> str { return if i < xs.len { xs[i] } else { "no" } }
fn one(xs: List<P>, i: i64) -> P { return if i < xs.len { xs[i] } else { P{name: "z"} } }
fn all(b: Box) -> i64 { var t = 0
    for p in b.ps { t += p.name.len + p.tags.len }
    for k, v in b.by { t += k.len * v.len }
    return t }
fn worked(mut b: Box, i: i64) { for k in 0..3 { b.ps.push(P{name: "w{k}", tags: [mark(i + k)]})
        if b.ps.len > 6 { b.ps.remove(0) } } }
'''
ELEM = {"str": "str", "strs": "List<str>", "nums": "List<List<i64>>", "map": "Map<str, List<str>>", "opt": "?str", "P": "P", "Ps": "List<P>", "E": "E", "Box": "Box", "two": "(str, List<i64>)", "buf": "List<u8>", "count": "Map<str, i64>", "Es": "List<E>"}
class Gen:
    def __init__(g, r): g.r = r; g.n = 0; g.out = []; g.scope = []; g.budget = 70; g.recs = []
    def new(g, p="v"): g.n += 1; return f"{p}{g.n}"
    def pick(g, t, mutable=False):
        xs = [v for v, ty, m in g.scope if ty == t and (m or not mutable)]
        return g.r.choice(xs) if xs else None
    def num(g): return g.r.choice([v for v, t, m in g.scope if t == "i"] or ["7"])
    def text(g, d=0):
        r = g.r; c = r.randrange(9); i = g.num()
        if c == 0 and (v := g.pick("str")): return v
        if c == 1 and (v := g.pick("strs")): return f"at({v}, {i} % 5)"
        if c == 2 and (v := g.pick("P")): return f"{v}.name"
        if c == 3 and (v := g.pick("opt")): return f'({v} ?? "none")'
        if c == 4 and (v := g.pick("buf")): return f"{v}.str()"
        if c == 5 and (v := g.pick("two")): return f"{v}.0"
        if c == 6 and d < 2: return f"cut({g.text(d + 1)}, {i})"
        if c == 7: return f"mark({i})"
        return f'"t{{{i}}}{r.choice("abc")}"'
    def value(g, t, d=0):
        r = g.r
        if d < 3 and r.random() < .3 and (v := g.pick(t)): return v
        i = g.num()
        if t == "str": return g.text()
        if t == "strs":
            c = r.randrange(6)
            if c == 0: return f'"a{{{i}}} b c{{{i} % 3}}".split(\' \')'
            if c == 1 and (v := g.pick("P")): return f"{v}.tags"
            if c == 2 and (v := g.pick("map")): return f'({v}.get({g.text()}) ?? [{g.text()}])'
            if c == 3 and (v := g.pick("strs")): return f"{v}.map(|x| \"{{x}}!\")"
            return "[" + ", ".join(g.text() for _ in range(r.randrange(1, 4))) + "]"
        if t == "nums": return f"[[{i}], [{i}, {i} + 1]]"
        if t == "map": return f"[{g.text()}: {g.value('strs', d + 1)}]" if False else "Map<str, List<str>>{}"
        if t == "count": return "Map<str, i64>{}"
        if t == "opt": return r.choice(["none", g.text()])
        if t == "P":
            c = r.randrange(6)
            if c == 0 and (v := g.pick("Ps")): return f"one({v}, {i} % 4)"
            if c == 1 and (v := g.pick("P")): return f"changed({v}, {i})"
            if c == 2 and (v := g.pick("P")): return f"same({v})"
            return f"P{{name: {g.text()}, tags: {g.value('strs', d + 1)}, n: {i}, more: {g.value('opt', d + 1)}}}"
        if t == "Ps": return "[" + ", ".join(g.value("P", d + 1) for _ in range(r.randrange(1, 3))) + "]"
        if t == "E":
            c = r.randrange(5)
            return [".None_", f".Text({g.text()})", f".Many({g.value('strs', d + 1)}, {i})", f".Deep({g.value('P', d + 1)})", f".Kids([.Text({g.text()}), .None_])"][c]
        if t == "Es": return f"[E.Text({g.text()}), .None_]"
        if t == "Box": return f"Box{{ps: {g.value('Ps', d + 1)}, last: {g.value('E', d + 1)}, two: {g.value('two', d + 1)}}}"
        if t == "two": return f"({g.text()}, [{i}, {i} * 2])"
        if t == "buf": return "List<u8>{}"
    def line(g, ind, s): g.out.append("    " * ind + s)
    # a function that calls itself and changes what it was given: it gives memory back at its end
    def again(g):
        r = g.r; outer = g.scope, g.budget, g.out; g.out = []; g.budget = 14; name = f"again{len(g.recs)}"
        muts = r.sample(list(ELEM), r.randrange(1, 4)); reads = r.sample(list(ELEM), r.randrange(0, 3)); gives = r.random() < .6
        g.scope = [("n", "i", False)] + [(f"m{i}", t, True) for i, t in enumerate(muts)] + [(f"r{i}", t, False) for i, t in enumerate(reads)]
        g.line(0, f"fn {name}(n: i64, {', '.join([f'mut m{i}: {ELEM[t]}' for i, t in enumerate(muts)] + [f'r{i}: {ELEM[t]}' for i, t in enumerate(reads)])}){' -> i64' if gives else ''} {{"); g.line(1, "var sum = n")
        for _ in range(r.randrange(1, 5)): g.stmt(1, 2, False)
        if r.random() < .5: g.line(1, f"if n < 2 {{ return{' sum' if gives else ''} }}")
        for _ in range(r.randrange(1, 4)):
            own = {t: [v for v, u, m in g.scope if u == t and m] for t in muts}; args = [r.choice(own[t]) for t in muts]
            call = f"{name}(n - {r.randrange(1, 3)}, {', '.join(['mut ' + a for a in args] + [g.value(t, 1) if r.random() < .6 else f'r{i}' for i, t in enumerate(reads)])})"
            if any(a in x for a in args for x in [call.split("mut " + args[-1], 1)[1]]): call = f"{name}(n - 1, {', '.join([f'mut m{i}' for i in range(len(muts))] + [f'r{i}' for i in range(len(reads))])})"
            g.line(1, f"if n > 0 {{ {'sum += ' if gives else ''}{call} }}")
            for _ in range(r.randrange(0, 3)): g.stmt(1, 2, False)
        if gives: g.line(1, r.choice(["return sum % 1000", "return sum % 1000 + n", "return if sum > 99 { sum % 99 } else { n }"]))
        else: g.line(1, "sum += 1")
        g.line(0, "}"); text = g.out; g.scope, g.budget, g.out = outer; g.recs.append((name, muts, reads, gives)); return text
    def call_again(g, ind):
        name, muts, reads, gives = g.r.choice(g.recs); args = [g.pick(t, True) for t in muts]
        if None in args: return
        vals = []
        for t in reads:
            v = g.value(t, 1); n = g.new("a"); g.line(ind, f"let {n}: {ELEM[t]} = {v}"); vals.append(n)
        g.line(ind, f"{'sum += ' if gives else ''}{name}({g.r.randrange(1, 6)}, {', '.join(['mut ' + a for a in args] + vals)})")
    def stmt(g, ind, depth, loop):
        r = g.r; g.budget -= 1; i = g.num(); c = r.randrange(27)
        if g.recs and r.random() < .12: return g.call_again(ind)
        if c < 4 and depth < 4 and g.budget > 0: return g.loop(ind, depth)
        if c == 4:
            t = r.choice(list(ELEM)); x = g.value(t); v = g.new(); g.line(ind, f"var {v}: {ELEM[t]} = {x}"); g.scope.append((v, t, True)); return
        if c in (5, 6):
            t = r.choice(list(ELEM)); src = g.pick(t)
            if src: v = g.new("l"); g.line(ind, f"let {v} = {src}"); g.scope.append((v, t, False)); return
        if c in (7, 8, 9, 10):
            t = r.choice(list(ELEM)); v = g.pick(t, True)
            if v: g.line(ind, f"{v} = {g.value(t)}"); return
        if c == 11 and (v := g.pick("strs", True)):
            g.line(ind, r.choice([f"{v}.push({g.text()})", f"fill(mut {v}, {i})", f"if {v}.len > 9 {{ {v}.truncate(2) }}", f"if {v}.len > 0 {{ {v}[{i} % {v}.len] = {g.text()} }}", f"{v}.reverse()", f"{v}.sort()", f"if {v}.len > 4 {{ {v}.remove(1) }}"])); return
        if c == 12 and (v := g.pick("nums", True)):
            g.line(ind, r.choice([f"{v}.push([{i}])", f"if {v}.len > 0 {{ {v}[{i} % {v}.len].push({i}) }}", f"if {v}.len > 6 {{ {v}.clear() }}"])); return
        if c == 13 and (v := g.pick("map", True)):
            g.line(ind, r.choice([f"{v}[mark({i} % 7), []].push({g.text()})", f"{v}[{g.text()}] = {g.value('strs')}", f"if {v}.len > 8 {{ {v}.remove({v}.keys[0]) }}"])); return
        if c == 14 and (v := g.pick("count", True)): g.line(ind, r.choice([f"{v}.bump({g.text()}, 1)", f"if {v}.len > 12 {{ {v} = Map<str, i64>{{}} }}"])); return
        if c == 15 and (v := g.pick("P", True)): g.line(ind, r.choice([f"change(mut {v}, {i})", f"{v}.tags.push({g.text()})", f"{v}.name = {g.text()}", f"{v}.more = {g.value('opt')}", f"{v}.tags = {g.value('strs')}", f"{v}.n += 1"])); return
        if c == 16 and (v := g.pick("Ps", True)): g.line(ind, r.choice([f"{v}.push({g.value('P')})", f"if {v}.len > 5 {{ {v}.remove(0) }}", f"if {v}.len > 0 {{ change(mut {v}[{i} % {v}.len], {i}) }}", f"if {v}.len > 1 {{ {v}[0].tags = {v}[1].tags }}", f"if {v}.len > 0 {{ {v}[0].tags.push({g.text()}) }}"])); return
        if c == 17 and (v := g.pick("Box", True)): g.line(ind, r.choice([f"{v}.ps.push({g.value('P')})", f"worked(mut {v}, {i})", f"{v}.last = {g.value('E')}", f"{v}.by[mark({i} % 5), []].push({g.text()})", f"{v}.two = {g.value('two')}", f"{v}.two.1.push({i})", f"if {v}.ps.len > 7 {{ {v}.ps.truncate(3) }}"])); return
        if c == 18 and (v := g.pick("buf", True)): g.line(ind, r.choice([f"{v}.add({g.text()})", f"if {v}.len > 200 {{ {v}.clear() }}", f"if {v}.len > 90 {{ {v} = [] }}"])); return
        if c == 19 and (v := g.pick("strs")):
            s = g.new("s"); g.line(ind, f"let {s} = {v}[0..min({v}.len, 2)]"); g.scope.append((s, "slice", False)); return
        if c == 20 and (v := g.pick("slice")): g.line(ind, f"sum += joined({v}).len"); return
        if c == 21 and (v := g.pick("Box")): g.line(ind, f"sum += all({v})"); return
        if c == 22 and (v := g.pick("E")):
            g.line(ind, f"match {v} {{"); g.line(ind + 1, ".Text(a) => { sum += a.len }"); w = g.pick("strs", True)
            g.line(ind + 1, f".Many(a, b) => {{ {f'{w} = a' if w else 'sum += a.len'} }}"); p = g.pick("P", True)
            g.line(ind + 1, f".Deep(p) => {{ {f'{p} = p' if p else 'sum += p.n'} }}"); g.line(ind + 1, "else => {}"); g.line(ind, "}"); return
        if c == 23 and loop: g.line(ind, f"if {i} % {r.randrange(3, 9)} == 2 {{ {r.choice(['continue', 'break', 'continue'])} }}"); return
        if c == 24 and (v := g.pick("P", True)) and (b := g.pick("Box", True)):       # hands over and takes back
            x = g.new("h"); g.line(ind, f"var {x} = Box{{last: .None_, ps: [{v}], by: {b}.by, two: {b}.two}}"); g.line(ind, f"{x}.by[mark({i})] = [{g.text()}]"); g.line(ind, f"{x}.ps[0].tags.push({g.text()})"); g.line(ind, f"{b}.by = {x}.by"); g.line(ind, f"{v} = {x}.ps[0]"); return
        if c == 25 and r.random() < .7:
            p, m, e, w = (g.pick(t, True) for t in ("P", "map", "E", "strs")); x = g.new("c")
            if e and w and r.random() < .5: g.line(ind, f"var {x} = {i} % 9"); g.line(ind, f"{e} = tree(mut {x}, 0, mut {w})")
            elif p and m and e: g.line(ind, f"sum += grown(mut {p}, mut {m}, mut {e}, {i}).len")
            return
        if c == 25: g.line(ind, f"scratch {{ sum += {g.text()}.len }}"); return
        t = r.choice(list(ELEM)); v = g.pick(t)
        if v: g.line(ind, f'sum = (sum * 31 + code("{{{v}}}")) % 1000003' if t != "buf" else f"sum += {v}.len")
    def body(g, ind, depth, loop, n):
        keep = len(g.scope)
        for _ in range(n): g.stmt(ind, depth, loop)
        if len(g.out) and g.out[-1].endswith("{"): g.line(ind, "sum += 1")
        del g.scope[keep:]
    # a branch inside the branch makes something, and a text that the round holds is looked at after it
    def inside(g, ind, depth, loop, n):
        r = g.r; i = g.num(); w = g.pick("str", True)
        if not w or r.random() < .4: return g.body(ind, depth, loop, n)
        g.line(ind, f"if {i} % 2 == 0 {{")
        if r.random() < .6: g.line(ind + 1, f"{w} = {g.text()}")
        g.body(ind + 1, depth + 1, loop, r.randrange(0, 2) + (g.out[-1].endswith("{")))
        g.line(ind, "}"); g.line(ind, f"sum = (sum * 31 + code({g.pick('str')})) % 1000003")
    # something is made on some ways through the round only, and mostly nothing of this round is looked at after that
    def ways(g, ind, depth, loop):
        r = g.r; i = g.num(); keep = len(g.scope); c = r.randrange(5); many = r.randrange(1, 4)
        if r.random() < .3: g.stmt(ind, depth, loop)
        if r.random() < .6: n = g.new("n"); g.line(ind, f"let {n} = {i} * 3 % 7"); g.scope.append((n, "i", False))
        # (a text of this round that costs nothing to have)
        if r.random() < .5: w = g.new("w"); g.line(ind, f"var {w} = {g.pick('str') or g.pick('opt') and '(' + g.pick('opt') + ' ?? \"none\")' or '\"w\"'}"); g.scope.append((w, "str", True))
        if c < 2:
            g.line(ind, f"match {g.num()} % 5 {{")
            for k in range(many): g.line(ind + 1, f"{k} => {{"); g.inside(ind + 2, depth + 1, loop, r.randrange(1, 4)); g.line(ind + 1, "}")
            g.line(ind + 1, "4 => {}"); g.line(ind + 1, f"else => {{ sum += {i} }}"); g.line(ind, "}")
        elif c == 2 and (v := g.pick("opt")): x = g.new("o"); g.line(ind, f"if let {x} = {v} {{"); g.scope.append((x, "str", False)); g.inside(ind + 1, depth + 1, loop, many); g.line(ind, "}"); del g.scope[-1]
        else:
            g.line(ind, f"if {i} % 3 == 1 {{"); g.inside(ind + 1, depth + 1, loop, many)
            if r.random() < .5: g.line(ind, f"}} else if {i} % 3 == 0 {{"); g.inside(ind + 1, depth + 1, loop, r.randrange(1, 3))
            g.line(ind, "}")
        if r.random() < .4: g.line(ind, f"sum += {i} % 11")
        elif r.random() < .3: g.stmt(ind, depth, loop)
        del g.scope[keep:]
    def loop(g, ind, depth):
        r = g.r; c = r.randrange(5); times = r.choice([3, 7, 20, 60] if depth == 1 else [2, 3, 5]); i = g.new("i")
        if c < 2: g.line(ind, f"for {i} in 0..{times} {{"); more = [(i, "i", False)]
        elif c == 2 and (v := g.pick("strs")): x = g.new("x"); g.line(ind, f"for {i}, {x} in {v} {{"); more = [(i, "i", False), (x, "str", False)]
        elif c == 3 and (v := g.pick("Ps")): x = g.new("x"); g.line(ind, f"for {i}, {x} in {v} {{"); more = [(i, "i", False), (x, "P", False)]
        else: g.line(ind, f"var {i} = 0"); g.line(ind, f"while {i} < {times} {{"); g.line(ind + 1, f"{i} += 1"); more = [(i, "i", False)]
        keep = len(g.scope); g.scope += more; n = len(g.out)
        if r.random() < .4: g.ways(ind + 1, depth + 1, True)
        else: g.body(ind + 1, depth + 1, True, r.randrange(2, 9))
        if len(g.out) == n: g.line(ind + 1, "sum += 1")
        del g.scope[keep:]; g.line(ind, "}")
    def program(g):
        r = g.r; g.line(0, "fn cut(s: str, i: i64) -> str { return s[0..min(s.len, i % 9)] }"); 
        recs = [g.again() for _ in range(r.randrange(0, 3))]
        for t in recs: g.out += t
        g.line(0, "fn main() {"); g.line(1, "var sum = 0")
        for t in r.sample(list(ELEM), r.randrange(4, 10)): x = g.value(t); v = g.new(); g.line(1, f"var {v}: {ELEM[t]} = {x}"); g.scope.append((v, t, True))
        for _ in range(r.randrange(2, 5)): g.loop(1, 1); g.stmt(1, 1, False)
        for v, t, m in list(g.scope):
            if t not in ("buf", "slice", "i"): g.line(1, f'print("{v} {{{v}}}")')
            elif t == "buf": g.line(1, f"print({v}.str())")
        g.line(1, "print(sum)"); g.line(0, "}"); return HEAD + "\n".join(g.out) + "\n"
# written by hand: whoever called still looks into the list that a loop of the called function changes
FIXED = [x.split("\n", 1)[1] for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tidy_views.txt")).read().split("//// ")[1:]]
def one(k):
    src = FIXED[-k - 1] if k < 0 else Gen(random.Random(seed * 1000003 + k)).program(); p = f"{tmp}/{k}.fang"; open(p, "w").write(src); outs = []
    for tidy, mode in (("off", "--dev"), ("0", "--dev"), ("1", "--release" if k % 4 == 0 else "--dev"), ("0", "--release") if k % 4 == 1 else ("5000", "--release") if k % 8 == 3 else ("5000", "--dev") if k % 4 == 2 else ("300", "--dev")):
        env = {**os.environ, "FANG_TIDY": tidy, "FANG_MEMORY": "60"}; x = f"{tmp}/{k}x"
        b = subprocess.run([fang, "build", mode, "--quiet", p, "-o", x], capture_output=True, text=True, errors="replace", env=env, timeout=120)
        if b.returncode:
            if tidy == "off": return "refused", b.stdout + b.stderr, src
            return "bad", b.stdout + b.stderr, src
        try: q = subprocess.run(["prlimit", "--as=8000000000", x] if shutil.which("prlimit") else [x], capture_output=True, text=True, errors="replace", env=env, timeout=20)
        except subprocess.TimeoutExpired:
            if tidy == "off": return "refused", "slow", src
            return "bad", f"{tidy} {mode}: too slow", src
        if tidy == "off" and "out of memory" in q.stderr: return "refused", "needs too much memory", src
        outs.append((q.returncode, q.stdout, q.stderr if q.returncode not in (0, 101) else ""))
        if outs[-1] != outs[0]: return "bad", f"{tidy} {mode}: exit {q.returncode}\n{q.stderr[:600]}\n--- wanted\n{outs[0][1][-600:]}\n--- got\n{q.stdout[-600:]}", src
    return "ok", "", src
bad = refused = 0; why = {}
with ThreadPoolExecutor(int(os.environ.get("FUZZ_JOBS", "6"))) as ex:
    ks = [*range(-len(FIXED), count)]
    for k, (s, m, src) in zip(ks, ex.map(one, ks)):
        if k < 0 and s == "refused": s = "bad"
        if s == "refused":
            refused += 1; e = next((l for l in m.split("\n") if "error" in l), m[:80]); why[e[:110]] = why.get(e[:110], 0) + 1
        elif s == "bad":
            bad += 1
            if bad <= 3: open(f"{tmp}/../fang-tidy-bad{k}.fang", "w").write(src); print(f"### {seed}/{k} (kept as {tempfile.gettempdir()}/fang-tidy-bad{k}.fang)\n{m}")
shutil.rmtree(tmp, ignore_errors=True)
if count >= 50 and refused * 2 > count:
    bad += 1; print("too many programs are refused: the generator does not fit the language any more")
if bad or "-v" in sys.argv:
    for e, n in sorted(why.items(), key=lambda x: -x[1])[:12]: print(n, e)
count += len(FIXED)
print(f"{count - refused - bad} of {count - refused} programs do the same with and without giving memory back, {refused} refused")
sys.exit(1 if bad else 0)
