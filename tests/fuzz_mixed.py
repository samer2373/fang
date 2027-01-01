#!/usr/bin/env python3
"""What the release build leaves out or moves, all in one program: indices looked at before the loop (src/ends.fang) where a list changes through another name or a
number through a `mut` argument, large values by address (src/lend.fang) that hold the list a loop runs over, numbers of known size (src/widths.fang) out of patterns,
closures and tables, loops and recursion that give memory back (src/tidy.fang) around lists that move, what goes from round to round (src/carry.fang), chains
without lists. Every kernel runs with the smallest lists that are large enough and those around that size. All builds must print the same, and stop at the same place.
Built as --dev, --release, with FANG_TIDY=1, and in turn with FANG_CHAINS=off, with --no-prove, or with the C compiler's checks for addresses and undefined behaviour.
usage: fuzz_mixed.py FANG COUNT [SEED] [--all] [--only=BUILD] [--first] [--seconds=N] [--like=OTHER_FANG]      (--all: every program in all six ways; --only: just this one beside --dev; --first: stop at the first difference;
--like: what --dev of this compiler prints is right. Both backends ask src/lend.fang what may go by address, and would be wrong together: one of before that, like 1.0, is not)"""
import random, subprocess, sys, os, tempfile, time, concurrent.futures as cf
every = "--all" in sys.argv; only = [a[7:] for a in sys.argv if a.startswith("--only=")]; argv = [a for a in sys.argv if a[0] != "-"]
fang, count = os.path.abspath(argv[1]), int(argv[2]); seed0 = int(argv[3]) if len(argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-mixed-"); KERNELS = 6
open(f"{tmp}/cc", "w").write('#!/bin/bash\na=(); for x in "$@"; do case "$x" in -fno-sanitize=undefined|-nostdlib|-static|-s|-O3) ;; *) a+=("$x");; esac; done\n'
    'exec clang -DFANG_C=1 "${a[@]}" -O1 -fsanitize=address,undefined -fno-sanitize=signed-integer-overflow,pointer-overflow,function,nonnull-attribute,alignment -fno-sanitize-recover=all\n'); os.chmod(f"{tmp}/cc", 0o755)
# name, flags, environment, whether the words must be the same too
BUILDS = [("dev", ["--dev"], {}, True), ("release", ["--release"], {}, True), ("tidy", ["--release"], {"FANG_TIDY": "1"}, True)]
like = [os.path.abspath(a[7:]) for a in sys.argv if a.startswith("--like=")]
if like: BUILDS.insert(1, ("like", ["--dev"], {}, False))
MORE = [("chains off", ["--release"], {"FANG_CHAINS": "off"}, False), ("no proofs", ["--release", "--no-prove"], {}, True), ("sanitized", ["--release"], {"FANG_CC": f"{tmp}/cc", "FANG_TRACE": "0"}, False)]
HEAD = """struct Q { step: i64, n: i64, pad: [PAD]i64, xs: List<i64>, rows: List<List<i64>>, name: str, u: u32 }
struct W { n: i64, pad: [12]i64 }
fn wide(n: i64) -> W { return W{n: n, pad: [n; 12]} }
fn seen(w: W, mut n: i64) -> i64 { n += 2
    return w.n * 10 +% n +% w.pad[3] }
fn seen_in(w: W, mut ws: List<W>, k: i64) -> i64 { ws[1].n = ws[1].n +% 1
    ws[1].pad[3] = k
    if ws.len < 9 { ws.push(w) } else { ws.truncate(3) }
    return w.n *% 7 +% w.pad[3] }
fn seen_far(w: W, r: &mut W, xs: List<i64>, n: i64) -> i64 { var s = 0
    for i in 0..n { r.n = r.n +% 1
        s = s +% w.n +% xs[i] +% w.pad[i % 12] }
    return s }
struct H { q: Q, k: i64 }
enum E { No, Num(i64), Has(i64, Q), Two(u32, u8) }
const TAB: [16]u32 = [TABLE]
fn bump(mut x: i64) { x += 1 }
fn far(mut x: i64) { x += 100 }
fn back(mut x: i64) { x -= 3 }
fn most(mut x: u32) { x = 4294967295 }
fn cut(mut x: List<i64>) { x.truncate(x.len / 2) }
fn shorter(mut g: List<List<i64>>) { for i in 0..g.len { cut(mut g[i]) } }
fn q_cut(mut q: Q) { cut(mut q.xs)
    cut(mut q.rows[0]) }
fn grow(mut q: Q, i: i64) { q.xs.push(i)
    q.rows[1].push(i) }
fn shrink(mut q: Q, i: i64) { if i % 5 == 3 { q.xs.truncate(q.xs.len - 1)
        q.rows[1].truncate(q.rows[1].len - 1) } }
fn mk(n: i64, v: i64) -> List<i64> { var out: List<i64> = []
    for i in 0..n { out.push(i * 3 +% v) }
    return out }
fn look(q: Q, i: i64) -> i64 { var s = q.n +% q.pad[3]
    for j in 0..q.xs.len { s = s +% q.xs[j] * (j & 3) }
    return s +% i +% q.rows[1].len }
fn along(q: Q, n: i64, from: i64) -> i64 { var s = 0
    for j in 0..n { s = s +% q.xs[from + j] +% q.rows[1][j] }
    return s }
fn look_change(q: Q, mut n: i64, mut xs: List<i64>) -> i64 { n += 2
    if xs.len > 20 { xs.pop() }
    return q.n * 1000 +% q.xs.len * 10 +% n +% q.pad[1] }
fn same(q: Q) -> Q { return q }
fn other(q: Q, i: i64) -> Q { var p = q
    p.n = i
    p.xs.push(i)
    p.pad[2] = i
    return p }
fn thin(q: Q, i: i64) -> i64 { var p = q
    p.xs = p.xs.filter(|x| x % 3 != i)
    p.rows[1] = p.rows[1].filter(|x| x > 2 and q.xs.len > 1)
    return sum(p.xs) +% sum(p.rows[1]) +% q.xs.len * 100 +% sum(q.xs) }
fn pick<T>(xs: []T, i: i64, no: T) -> T { return if i >= 0 and i < xs.len { xs[i] } else { no } }
fn walk(n: i64, mut o: List<i64>, q: Q) -> i64 { let t = mk(n + 3, q.n)
    if n > 0 { o.push(t[n])
        let d = walk(n - 1, mut o, q) +% walk(n - 2, mut o, q)
        return d +% t[1] }
    return o.len +% t.len }
fn split(x: u32) -> (u32, u8) { return (x, x as u8) }
fn sum(xs: []i64) -> i64 { var h = xs.len
    for x in xs { h = h *% 31 +% x }
    return h }
fn show(q: Q) -> str { return "{q.n} {q.step} {sum(q.pad_of())} {sum(q.xs)} {sum(q.rows[0])} {sum(q.rows[1])} {q.name.len} {q.u}" }
fn Q.pad_of(self) -> List<i64> { var out: List<i64> = []
    for x in self.pad { out.push(x) }
    return out }
fn fresh(size: i64) -> Q { var q = Q{step: 2, n: 3, name: "q", u: 7}
    for i in 0..size { q.xs.push(i * 7 % 11) }
    q.rows = [q.xs, q.xs, q.xs]
    for i in 0..PAD { q.pad[i] = i }
    return q }
"""
LISTS = ("xs", "o.xs", "r.xs", "g[1]", "g[y]", "o.rows[1]", "loc.xs", "loc.rows[y]", "qs[1].xs", "qs[y % 2].xs", "h.q.xs")
class G:
    def __init__(g, r): g.r = r; g.n = 0
    def new(g, p): g.n += 1; return f"{p}{g.n}"
    def some(g, *x): return g.r.choice(x)
    # a number that is the same in all rounds, mostly
    def still(g): return g.some("y", "off", "w", "m", "q.n", "o.n", "q.step", "r.n", "1", "2", "3", "0", "1")
    def index(g, d=2):
        r = g.r; v = r.choice(g.names); k = r.random()
        if k < .35: return v
        if k < .5: return f"{v} {r.choice('++-')} {g.still()}"
        if k < .58: return f"y * w + {v}"
        if k < .63: return f"{v} * {g.some('1', '2', 'off', 'q.step')}"
        if k < .67: return f"{v} {g.some('/ 2', '>> 1', '<< 1', '& 7', '% 5')}"
        if k < .71: return f"w - {v}"
        if k < .75: return f"({v} as u32) as i64"
        if k < .78: return f"({v} as u8) as i64"
        if k < .92 and d: return f"({g.index(d - 1)}) {r.choice('++-')} {g.some(g.still(), v)}"
        return f"TAB[{v} & 15] as i64 % 9"
    def place(g): return g.r.choice(g.to)
    def read(g):
        if g.r.random() < .08: return f"TAB[({g.index(0)}) & 15] as i64"
        return f"{g.r.choice(g.of)}[{g.index()}]"
    def big(g): return g.some("q", "o", "r", "qs[1]", "qs[y % 2]", "h.q", "same(q)", "loc")
    def value(g, d=1):
        k = g.r.random()
        if d == 0 or k < .55: return g.read()
        if k < .65: return str(g.r.randint(-3, 9))
        if k < .72: return g.r.choice(g.names)
        if k < .78: return f"min({g.value(0)}, {g.value(0)})"
        return f"({g.value(d - 1)} {g.some('+%', '+%', '-%', '*%', '+', '^')} {g.value(d - 1)})"
    def cond(g): return g.some(f"{g.read()} > {g.r.randint(0, 9)}", f"{g.r.choice(g.names)} > {g.still()}", f"{g.r.choice(g.names)} & 3 == {g.r.randint(0, 3)}", "t & 1 == 0")
    def body(g, n, d):
        keep = list(g.names); out = []
        for _ in range(n): out += g.line(d)
        g.names = keep; return " ".join(x if x.endswith("}") or i == 0 else x for i, x in enumerate(out)) if len(out) < 2 else "\n".join(out)
    # statements that leave a loop simple
    def plain(g, d):
        r = g.r; k = r.random()
        if k < .3: return [f"{g.place()}[{g.index()}] = {g.value()}"]
        if k < .42: return [f"{g.place()}[{g.index()}] {g.some('+=', '-=', '^=')} {g.value(0)}"]
        if k < .6: return [f"t = t {g.some('+%', '^')} {g.value()}"]
        if k < .66: return [f"small += {g.some('1', '200', 'TAB[' + r.choice(g.names) + ' & 15]', '(' + g.value(0) + ') as u8 as u32')}"]
        if k < .72: return [f"small = {g.some('(small >> 3)', 'small % 1000', '(' + g.value(0) + ') as u16 as u32')} + {g.some('1', '4294901761', '4294967', 'TAB[3]')}"]
        if k < .78 and g.calls:
            v = g.new("c"); i = g.index(); g.names.append(v); return [f"var {v} = {i}"] + ([f"{g.some('bump', 'bump', 'far', 'back')}(mut {v})"] if r.random() < .8 else [f"{v} += 1"]) + [f"t = t +% {r.choice(g.of)}[{v}]"]
        if k < .84: v = g.new("l"); i = g.index(); g.names.append(v); return [f"let {v} = {i}"]
        if k < .9 and d: return [f"if {g.cond()} {{ {g.body(1, 0)} }}" + (f" else {{ {g.body(1, 0)} }}" if r.random() < .3 else "")]
        if k < .96 and d:
            v = g.new("z"); g.names.append(v); b = g.body(g.some(1, 2), 0); g.names.remove(v); return [f"for {v} in {g.some('0..3', '1..4', '0..11', '-1..2', '0..1')} {{\n{b}\n}}"]
        if d: return [f"if {g.cond()} {{ {g.some('break', 'continue', 'return t')} }}"]
        return [f"t = t ^ {g.read()}"]
    def line(g, d=2):
        r = g.r
        i = g.index(); v = g.new("v")
        if g.calm < 1 and r.random() < .15:
            p = g.some("ws[1]", "ws[y % 2]", "wd", "wr")
            return [f"t = t +% " + g.some(f"seen({p}, mut {p}.n)", f"seen({p}, mut {p}.pad[3])", f"seen_in({p}, mut ws, {i})", f"seen_in(ws[1], mut ws, t)", f"seen_far(wr, wr, {g.some('xs', 'o.xs')}, 9)", f"seen_far({p}, wr, xs, {g.some('12', 'w')})")]
        if r.random() < g.calm: return g.plain(d)
        k = r.randrange(34)
        if k == 0: return [f"{g.some('o.xs', 'xs', 'r.xs', 'g[1]', 'o.rows[1]', 'qs[1].xs')}.{g.some('push(t)', 'pop()', 'truncate(6)', 'push(' + i + ')')}"]
        if k == 1: return [f"{g.some('grow', 'shrink')}(mut {g.some('o', 'r', 'qs[1]', 'h.q', 'loc')}, {i})"]
        if k == 2: return [f"cut(mut {g.some('o.xs', 'xs', 'r.xs', 'g[1]', 'o.rows[y % 2]')})"]
        if k == 3: return [f"t = t +% look({g.big()}, {i})"]
        if k == 4: return [f"t = t +% along({g.big()}, {g.some('12', 'w', 'm')}, {g.still()})"]
        if k == 5: p = g.some("o", "loc", "qs[1]"); return [f"t = t +% look_change({p}, mut {p}.n, mut {p}.xs)"]
        if k == 6: p = g.some("o", "loc", "qs[1]", "h.q"); return [f"{p} = {g.some('same', 'same')}({g.big()})"]
        if k == 7: p = g.some("o", "loc", "qs[y % 2]", "h.q"); return [f"{p} = other({g.some(p, g.big())}, {i})"]
        if k == 8: return [f"t = t +% walk({g.some('2', '4', 'y')}, mut {g.some('o.xs', 'xs', 'g[1]')}, {g.big()})"]
        if k == 9: p = g.some("xs", "o.xs", "g[1]", "r.xs"); return [f"{p} = {p}.{g.some('filter(|x| x != 3)', 'map(|x| x +% 1)', 'filter(|x| x > 1).map(|x| x ^ 1)')}"]
        if k == 10: p = g.some("xs", "o.xs", "q.xs", "g[0]", "r.xs"); return [f"t = t +% {p}.map(|x| x & 255).{g.some('sum()', 'filter(|x| x > 2).sum()', 'fold(1, |a, b| a ^ b)')}"]
        if k == 11: return [f"let {v} = mk({g.some('12', '20', 'w')}, {i})", f"{g.some('xs', 'o.xs', 'g[1]', 'o.rows[0]', 'r.rows[1]')} = {v}"]
        if k == 12: return [f"let {v} = mk({g.some('3', '20')}, t)", f"t = t ^ {v}[{r.choice(g.names)} & 1]"]
        if k == 13: p = g.some("o", "loc", "r"); return [f"{p}.name = \"{{{p}.name.len % 50}}{{{r.choice(g.names)}}}\""]
        if k == 14: w = g.new("v"); g.names.append(v); g.names.append(w); g.names.pop(); g.names.pop(); return [f"match e {{ .Num({v}) => {{ t = t +% xs[{v} & 7] }} .Has({v}, {w}) => {{ t = t +% look({w}, {v}) }} .Two({v}, {w}) => {{ small = {v} {g.some('>> 1', '% 9')} + {w} as u32 }} .No => {{}} }}"]
        if k == 15: return [f"let .Num({v}) = e else {{ {g.some('continue', 'break', 'return t')} }}", f"t = t +% {v} * {g.some('1', '3')}"]
        if k == 16: return [f"e = {g.some('.No', '.Num(' + i + ')', '.Has(' + i + ', ' + g.big() + ')', '.Two(4294967295, 255)', '.Two(small, 9)')}"]
        if k == 17: return [f"if let {v} = {g.some('xs', 'q.xs', 'o.rows[1]')}.get({i}) {{ t = t ^ {v} }}"]
        if k == 18: w = g.new("v"); return [f"var ({v}, {w}) = split({g.some('small', '4294967295')})", f"{v} = {v} / 2 + {w} as u32", f"small = {v} {g.some('+ 2147483392', '+ 2147483393', '>> 4')}"]
        if k == 19: return [f"let {v} = |x: u32| {{\n var a: u32 = {g.some('2', '9')}\n for c in 0..3 {{ a += x }}\n a }}", f"small = {v}({g.some('small', '1431655761', '1431655765', 'small % 99')})"]
        if k == 20: return [f"if {g.cond()} {{ most(mut small) }}"]
        if k > 29:
            # a number that just fits its type, or just does not
            if r.random() < .4: return [f"var {v}: u32 = {g.some('0', '7')}", g.some(f"most(mut {v})", f"if {g.cond()} {{ most(mut {v}) }}", f"if {g.cond()} {{ {v} = small }}"), f"small = {v} {g.some('+ 3', '* 9', '+ 1')}"]
            n = g.some(2, 3, 9, 15); a = (2**32 - 1) // n; rest = 2**32 - 1 - a * n
            return [f"var {v}: u32 = 0", f"for c in 0..{n} {{ {v} += {a} }}", f"small = {v} + {rest + g.some(0, 0, 0, 1)}"]
        if k == 28: return [f"t = t +% thin({g.big()}, {g.some('1', '2')})"]
        if k == 21: p = g.some("xs", "o.xs", "loc.xs"); return [f"par for {v} in 0..{p}.len {{ {p}[{v}] = {p}[{v}] +% {g.some(v, 'off', 'y')} +% q.xs.len }}"]
        if k == 22: return [f"par for {v} in 0..{g.some('40', 'w', 'xs.len')} {{ small += {g.some('1', 'TAB[' + v + ' & 15]')} }}"]
        if k == 23: return [f"t = t +% pick<i64>({g.some('xs', 'q.xs', 'o.xs')}, {i}, 5)"]
        if k == 24: return [f"{g.some('bump', 'far', 'back')}(mut {g.some('off', 'o.n', 'loc.n', 'm', 'r.n')})"]
        if k == 25: return [g.some("off += 1", "o.n += 1", "o.step = 1", "w -= 1", "r.n -= 1", "loc = q", "h.q = o", "o.rows = g", "g = o.rows", "xs = o.xs", "g[1] = xs", "o.xs = xs")]
        if k == 26 and d: return [f"scratch {{ let {v} = mk(9, {i})\n t = t +% {v}[3] +% {g.some('sum(xs)', 'look(o, 1)')} }}"]
        if k == 27 and d: return g.loop(d - 1)
        return [f"g.swap({g.some('0, 1', '1, 2', '0, 0')})"]
    def loop(g, d):
        r = g.r; keep = list(g.names); pre = []; j = g.new("j"); calm = g.calm; g.calm = g.some(1, .9, .6, .35); g.calls = r.random() < .7
        of = g.of, g.to
        if r.random() < .6: x = r.choice(g.of); g.of = [x, x, r.choice(g.of)]; g.to = [x if x in g.to else r.choice(g.to)]
        k = r.random(); step = g.some("1", "1", "1", "2", "3", "q.step", "off", "-1"); g.names = [j] + ([r.choice(keep)] if keep and r.random() < .3 else [])
        other = None
        if r.random() < .35: other = g.new("p"); pre.append(f"var {other} = {g.still()}"); g.names.append(other)
        body = [x for _ in range(g.some(1, 1, 2, 3)) for x in g.line(d)]
        # what the loop goes by changes in one of its rounds
        if r.random() < .4:
            x = r.choice([p for p in g.of if p in LISTS] or ["xs"]); row = x[:-3] + "[1]" if x.endswith("[y]") else x
            if r.random() < .6: keep2, g.names = g.names, [j]; body = [f"t = t +% {g.read()}"]; g.names = keep2       # (little enough to be looked at ahead)
            if x.endswith("s") or x.endswith("]"): body.append(f"t = t +% {x}[{g.some(j, j, f'{j} + {g.still()}')}]")
            body.insert(0, f"if {j} == {g.some('1', '5', '9', 'w - 2')} {{ " + g.some(*[f"cut(mut {row})"] * 4, f"{row}.truncate(4)", f"{row} = [t, t, t]", "let was = g[0]\n g[0] = g[1]\n g[1] = was", *["let was = qs[1]\n qs[1] = loc\n loc = was"] * (6 if x[:2] == "qs" else 1), "shorter(mut g)", "shorter(mut o.rows)", "far(mut off)", "far(mut o.n)", "bump(mut w)", "far(mut r.n)", "q_cut(mut o)", "q_cut(mut r)", "q_cut(mut loc)") + " }")
        if other: body.insert(g.some(0, len(body)), f"{other} {g.some('+=', '+=', '-=')} {g.some('1', '1', '2', 'off', 'q.step')}")
        hi = g.some("w", "w", "m", "xs.len", "q.xs.len", "o.xs.len", "w + off", "11", "12", "13", "r.n + w", "q.rows[1].len")
        g.names = [j] + ([other] if other else [])          # (the others begin inside the loop)
        # the same number goes from round to round
        if r.random() < .22: p = r.choice(g.to); body = [f"{p}[{j} + {g.some('1', '2')}] = {g.some('min', 'max')}({p}[{j}] +% 1, {g.read()})"] + [x for x in body if r.random() < .5 and "return" not in x and "\n" not in x and not x.endswith("{") and x != "}"][:1]
        if k < .55: loop = [f"for {j} in {g.some('0', '0', '1', 'off', '-1', 'y')}..{hi} {{"] + body + ["}"]
        else:
            n = g.new("n"); pre.append(f"var {n} = 0"); up = k < .85
            pre.append(f"var {j} = {g.some('0', '0', '1', 'off', 'y') if up else g.some('w - 1', 'w', 'm', 'xs.len - 1', 'w - 2')}")
            head = g.some(f"{j} < {hi}", f"{j} < {hi}", f"{j} <= {hi}", f"{j} + off < {hi}", f"{j} < {hi} and {g.read()} < 9") if up else g.some(f"{j} >= 0", f"{j} > 0", f"{j} >= off", f"{j} > q.n")
            body.insert(len(body) if r.random() < .75 else 0, f"{j} {'+=' if up else '-='} {step}")
            loop = [f"while {head} {{"] + ([f"{n} += 1", f"if {n} > 90 {{ break }}"] if r.random() < .5 or step in ("off", "-1") or any("continue" in x for x in body) else []) + body + ["}"]
        g.names = keep; g.calm = calm; g.of, g.to = of; return pre + loop
    def kernel(g, n):
        r = g.r; g.calm = .5; g.names = ["y"]; g.calls = True
        g.to = ["o.xs", "xs", "r.xs", "g[1]", "g[y]", "o.rows[1]", "arr", "loc.xs", "loc.rows[y]", "o.pad", "qs[1].xs", "qs[y % 2].xs", "h.q.xs"]; g.of = g.to + ["q.xs", "q.xs", "q.rows[1]", "v", "v", "sub", "q.pad", "q.rows[y]"]
        body = []
        for _ in range(g.some(1, 2, 3)): body += g.loop(g.some(1, 1, 2)) + ['print("{y} {t} {small} {sum(xs)} {sum(g[0])} {sum(g[1])} {show(o)} {show(r)} {show(loc)}")']
        src = "\n".join(body)
        return f"""fn k{n}(q: Q, mut o: Q, r: &mut Q, v: []i64, w0: i64, off0: i64, m0: i64, rounds: i64) -> i64 {{
var t = 1
var small: u32 = 5
var w = w0
var off = off0
var m = m0
var xs = q.xs
var g = q.rows
var arr = [1; {r.choice([12, 33, 40])}]
var loc = q
var h = H{{q: o, k: 1}}
var qs = [q, o]
var ws = [wide(1), wide(2), wide(3)]
var wd = wide(4)
let wr = new wide(5)
var e: E = {g.some('.No', '.Num(5)', '.Num(off0)', '.Has(2, q)', '.Two(4294967295, 255)')}
let sub = v[{g.some('0', '1')}..v.len][0..v.len - 1]
for y in 0..rounds {{
{src}
}}
return t +% sum(xs) +% small as i64 +% sum(sub) +% sum(arr) +% h.k +% qs.len +% m +% w +% ws[1].n +% wd.n +% wr.n
}}
"""
def program(seed):
    r = random.Random(seed); head = HEAD.replace("PAD", str(r.choice([4, 4, 12, 40]))).replace("TABLE", ", ".join(str(r.choice([0, 1, 9, 255, 65535, 3, 4294967295 if r.random() < .2 else 7])) for _ in range(16)))
    g = G(r); src = head + "".join(g.kernel(i) for i in range(KERNELS))
    return src + "fn main() {\nlet n = args()[1..].map(|x| x.parse_int()!)\nlet a = fresh(n[5])\nvar b = a\nlet r = new fresh(n[5])\nlet v = mk(n[5] + 1, 2)\n" + "".join(f"if n[0] == {i} {{ print(k{i}(a, mut b, r, v, n[1], n[2], n[3], n[4])) }}\n" for i in range(KERNELS)) + "}\n"
until = time.time() + int(([a[10:] for a in sys.argv if a.startswith("--seconds=")] or ["1000000"])[0])
def one(seed):
    if time.time() > until: return "left", "", ""
    r = random.Random(seed * 7 + 1); p = f"{tmp}/m{seed}.fang"; builds = [BUILDS[0]] + [b for b in BUILDS + MORE if b[0] in only or b[0] == "like"] if only else BUILDS + (MORE if every else [MORE[seed % 3]]); open(p, "w").write(program(seed)); exe = []
    try:
        for j, (name, flags, env, _) in enumerate(builds):
            x = f"{tmp}/{seed}-{j}"; q = subprocess.run([like[0] if name == "like" else fang, "build", *flags, p, "-o", x], capture_output=True, text=True, env={**os.environ, **env}, timeout=120)
            if q.returncode: return ("refused" if j == 0 and "error" in q.stderr else "crash"), p, name + ": " + (q.stdout + q.stderr)[-900:]
            exe.append(x)
        res = [0, 0]
        for i in range(KERNELS):
            for _ in range(6):
                w = r.choice([0, 7, 10, 11, 12, 13, 14, 20, 33]); off = r.choice([0, 0, 1, 1, 2, 3, -1]); m = r.choice([w, 1, 12, 13, 30]); big = r.random(); rounds = r.choice([1, 2, 3])
                if big < .08: off = r.choice([2**63 - 1, 2**63 - 9, -2**63, 2**62, 2**32 - 2, 2**31 - 5])
                elif big < .12: m = r.choice([2**63 - 1, 2**62 + 1])
                def run(x, size, most=15):
                    q = subprocess.run([x, *map(str, (i, w, off, m, rounds, size))], capture_output=True, text=True, timeout=most, env={**os.environ, "FANG_MEMORY": "300"}, errors="replace"); return q.returncode, q.stdout, q.stderr
                try:
                    lo, hi = 0, 200; fits = run(exe[0], hi, .2)[0] == 0
                    while fits and hi - lo > 1:
                        mid = (lo + hi) // 2; lo, hi = (lo, mid) if run(exe[0], mid, .2)[0] == 0 else (mid, hi)
                    for size in ([hi, hi - 1, hi - 2, hi + 1] if fits else [w * 3, 40, 200]):
                        if size < 1: continue
                        want = run(exe[0], size, .3); res[want[0] != 0] += 1
                        for (name, _, _, words), x in zip(builds[1:], exe[1:]):
                            got = run(x, size)
                            if got[:2] != want[:2] or words and got[2] != want[2] or got[0] not in (0, 101): return "diff", p, f"{name}, kernel {i}: {w} {off} {m} {rounds} {size}\n{str(want)[-500:]}\n{str(got)[-900:]}"
                except subprocess.TimeoutExpired: continue
        os.unlink(p); return "ok", res, ""
    except subprocess.TimeoutExpired: return "slow", p, "a build took too long"
    finally:
        for f in exe: os.unlink(f)
if __name__ == "__main__":
    stat = {}; runs = [0, 0]; shown = {}
    with cf.ThreadPoolExecutor(int(os.environ.get("FUZZ_JOBS", min(8, os.cpu_count() or 1)))) as ex:
        for kind, p, msg in ex.map(one, range(seed0, seed0 + count)):
            stat[kind] = stat.get(kind, 0) + 1
            if kind == "ok": runs = [runs[0] + p[0], runs[1] + p[1]]
            elif kind != "left":
                shown[kind] = shown.get(kind, 0) + 1
                if shown[kind] <= (4 if kind != "refused" else 1) or "-v" in sys.argv: print(kind, p, msg, flush=True)
                if kind in ("diff", "crash") and "--first" in sys.argv: ex.shutdown(wait=False, cancel_futures=True); break
    bad = stat.get("diff", 0) + stat.get("crash", 0)
    if not bad: subprocess.run(["rm", "-rf", tmp])
    count -= stat.get("left", 0); print(f"{stat.get('ok', 0)} of {count} mixed programs agree in all builds, {stat.get('refused', 0)} refused, {stat.get('slow', 0)} too slow, {bad} differ; {runs[0]} runs gave a result, {runs[1]} stopped"); sys.exit(bad != 0 or stat.get("refused", 0) > count // 4)
