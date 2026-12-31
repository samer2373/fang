#!/usr/bin/env python3
"""Random programs whose loops change objects behind references, while whoever called them holds references, places in lists and slices: they
must print the same whether loops give memory back never, now and then, or in every round (and overwrite it).
usage: fuzz_refs.py FANG [COUNT] [SEED]"""
import os, random, subprocess, sys, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 200; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-refs-")
HEAD = '''struct Node { name: str, n: i64, tags: List<str>, next: ?&mut Node, kids: List<&mut Node>, by: Map<str, &mut Node>, val: Val = .Nil, rows: List<Row>, told: ?str }
struct Row { text: str, words: List<str>, to: ?&mut Node }
enum Val { Nil, Num(i64), Text(str), One(&mut Node), Many(List<Val>), Kept(&Label), Pair(str, &mut Node) }
struct Label { text: str, inner: ?&Label, of: ?&mut Node }
struct Ctx { steps: i64, sum: i64, last: str, spare: List<&mut Node>, log: List<str> }
fn code(s: str) -> i64 { var h = 7
    for c in s { h = (h * 31 + c as i64) % 1000003 }
    return h }
fn Ctx.add(self: &mut Ctx, v: i64) { self.sum = (self.sum * 31 + v) % 1000003 }
fn note(c: &mut Ctx, v: i64) { c.sum = (c.sum * 31 + v) % 1000003 }
fn look(o: &Node, deep: i64) -> i64 { var t = code(o.name) + o.n
    for s in o.tags { t = (t * 7 + code(s)) % 1000003 }
    for r in o.rows { t = (t * 5 + row(r, deep)) % 1000003 }
    if let s = o.told { t += code(s) }
    if deep > 0 {
        if let x = o.next { t = (t * 3 + look(x, deep - 1)) % 1000003 }
        for k in o.kids { t = (t * 11 + look(k, deep - 1)) % 1000003 }
        for k, v in o.by { t = (t * 13 + code(k) + look(v, deep - 1)) % 1000003 }
        t += value(o.val, deep - 1) }
    return t % 1000003 }
fn row(r: Row, deep: i64) -> i64 { var t = code(r.text)
    for w in r.words { t = (t * 3 + code(w)) % 1000003 }
    if deep > 0 { if let x = r.to { t += look(x, deep - 1) } }
    return t }
fn value(v: Val, deep: i64) -> i64 {
    match v { .Nil => { return 1 }, .Num(n) => { return n % 1000 }, .Text(s) => { return code(s) }
        .One(x) => { return if deep > 0 { look(x, deep - 1) } else { 2 } }
        .Many(vs) => { var t = 3
            for x in vs { if deep > 0 { t = (t * 7 + value(x, deep - 1)) % 1000003 } }
            return t }
        .Kept(l) => { return label(l, deep) }
        .Pair(s, x) => { return code(s) + (if deep > 0 { look(x, deep - 1) } else { 4 }) } } }
fn label(l: &Label, deep: i64) -> i64 { var t = code(l.text)
    if deep > 0 { if let x = l.inner { t += label(x, deep - 1) }
        if let x = l.of { t += look(x, deep - 1) } }
    return t }
fn words(xs: []str) -> i64 { var t = xs.len
    for x in xs { t = (t * 31 + code(x)) % 1000003 }
    return t }
fn rows(xs: []Row) -> i64 { var t = xs.len
    for x in xs { t = (t * 31 + row(x, 1)) % 1000003 }
    return t }
fn made(i: i64) -> &mut Node { return new Node{name: "m{i}", n: i} }
fn trim(o: &mut Node) { if o.kids.len > 5 { o.kids.truncate(2) }
    if o.tags.len > 6 { o.tags.remove(0) }
    if o.rows.len > 4 { o.rows = [] }
    if o.by.len > 5 { o.by.remove(o.by.keys[0]) } }
fn fill(mut xs: List<str>, i: i64) { for k in 0..i % 7 { xs.push("f{k}{i}")
        if xs.len > 6 { xs.truncate(3) } } }
// `r` lies in a list of an object that `r` itself may lead to
fn turn(mut r: Row, i: i64) {
    for k in 0..i % 9 + 2 {
        r.words.push("w{k}{i}")
        if let x = r.to {
            for j in 0..x.rows.len { x.rows[j].text = "x{k}{j}" }
            x.told = "t{k}"
            if k % 4 == 3 { x.rows = [] }
            for y in x.kids { y.rows = []
                y.name = "y{k}" }
            if k % 5 == 4 { x.rows.push(Row{text: "again{k}", to: x}) }
        } else { r.to = made(k) }
        if r.words.len > 5 { r.words = [r.text] } } }
'''
class Gen:
    def __init__(g, r): g.r = r; g.n = 0; g.out = []; g.scope = []; g.budget = 0; g.fns = r.randrange(2, 5); g.at = 0; g.inside = 0; g.res = False
    def new(g, p="v"): g.n += 1; return f"{p}{g.n}"
    def pick(g, t, mutable=False):
        xs = [v for v, ty, m in g.scope if ty == t and (m or not mutable)]
        return g.r.choice(xs) if xs else None
    def num(g): return g.r.choice([v for v, t, m in g.scope if t == "i"] or ["7"])
    def node(g, d=0):
        """something that gives a `&mut Node`"""
        r = g.r; c = r.randrange(12); i = g.num(); v = g.pick("n") or "o"
        if c < 5: return v
        if c == 5: return f"({v}.next ?? {g.pick('n') or 'o'})"
        if c == 6: return f"(if {v}.kids.len > 0 {{ {v}.kids[{i} % {v}.kids.len] }} else {{ made({i}) }})"
        if c == 7: return f"({v}.by.get({g.text(2)}) ?? {v})"
        if c == 8: return f"made({i})"
        if c == 9 and d < 2: return f"new Node{{name: {g.text(1)}, n: {i}, next: {g.node(d + 1)}, tags: {g.strs(1)}}}"
        if c == 10: return f"(if c.spare.len > 0 {{ c.spare[{i} % c.spare.len] }} else {{ {v} }})"
        return v
    def text(g, d=0):
        r = g.r; c = r.randrange(9); i = g.num()
        if c == 0 and (v := g.pick("str")): return v
        if c == 1: return f"{g.pick('n') or 'o'}.name"
        if c == 2 and (v := g.pick("row")): return f"{v}.text"
        if c == 3: return f'({g.pick("n") or "o"}.told ?? "none")'
        if c == 4 and d < 2: return f'"{{{i} % 9}}{{c.last.len}}"'
        if c == 5 and (v := g.pick("strs")): return f'(if {v}.len > 0 {{ {v}[{i} % {v}.len] }} else {{ "z" }})'
        return f'"{r.choice("kmtw")}{{{i} % 13}}"'
    def strs(g, d=0):
        r = g.r; c = r.randrange(5); i = g.num()
        if c == 0 and (v := g.pick("strs")): return v
        if c == 1: return f"{g.pick('n') or 'o'}.tags"
        if c == 2: return f'"a{{{i}}} b c{{{i} % 3}}".split(\' \')'
        return "[" + ", ".join(g.text(d + 1) for _ in range(r.randrange(1, 4))) + "]"
    def row(g):
        r = g.r
        if r.random() < .3 and (v := g.pick("row")): return v
        return f"Row{{text: {g.text()}, words: {g.strs()}, to: {r.choice(['none', g.node(1)])}}}"
    def val(g, d=0):
        c = g.r.randrange(8); i = g.num()
        if c == 0: return "Val.Nil"
        if c == 1: return f"Val.Num({i})"
        if c == 2: return f"Val.Text({g.text()})"
        if c == 3: return f"Val.One({g.node(1)})"
        if c == 4 and d < 2: return f"Val.Many([{g.val(d + 1)}, {g.val(d + 1)}])"
        if c == 5: return f"Val.Kept({g.lab()})"
        if c == 6: return f"Val.Pair({g.text()}, {g.node(1)})"
        return f"{g.pick('n') or 'o'}.val"
    def lab(g):
        if g.r.random() < .4 and (v := g.pick("lab")): return v
        return f"new Label{{text: {g.text()}, inner: {g.pick('lab') or 'none'}, of: {g.r.choice(['none', g.node(1)])}}}"
    def line(g, ind, s): g.out.append("    " * ind + s)
    def leave(g):
        return g.r.choice([f"return .Err({g.text()})", f"return .Ok({g.text()})"]) if g.res else "return"
    def stmt(g, ind, depth, loop):
        r = g.r; g.budget -= 1; i = g.num(); c = r.randrange(39); o = g.pick("n") or "o"
        if c < 5 and depth < 3 and g.budget > 0: return g.loop(ind, depth)
        if c == 5: x = g.node(); v = g.new("n"); g.line(ind, f"{r.choice(['let', 'var'])} {v} = {x}"); return g.scope.append((v, "n", g.out[-1].lstrip().startswith("var")))
        if c == 6 and (v := g.pick("n", True)): return g.line(ind, f"{v} = {g.node()}")
        if c in (7, 8): return g.line(ind, f"{o}.name = {g.text()}")
        if c == 9: return g.line(ind, f"{o}.next = {r.choice(['none', g.node(), g.node()])}")
        if c == 10: g.line(ind, f"{o}.kids.push({g.node()})"); return g.line(ind, f"trim({o})")
        if c == 11: return g.line(ind, r.choice([f"{o}.kids = []", f"{o}.tags = {g.strs()}", f"{o}.rows = []", f"{o}.kids = {g.node()}.kids", f"{o}.rows = {g.node()}.rows", f"{o}.tags = []", f"{o}.by = {g.node()}.by"]))
        if c == 12: g.line(ind, f"{o}.by[{g.text()}] = {g.node()}"); return g.line(ind, f"trim({o})")
        if c == 13: return g.line(ind, f"{o}.val = {g.val()}")
        if c == 14: g.line(ind, f"{o}.rows.push({g.row()})"); return g.line(ind, f"trim({o})")
        if c == 15: return g.line(ind, f"if {o}.rows.len > 0 {{ {o}.rows[{i} % {o}.rows.len].{r.choice([f'text = {g.text()}', f'words.push({g.text()})', f'to = {g.node()}', f'words = {g.strs()}'])} }}")
        if c == 16: g.line(ind, f"{o}.tags.push({g.text()})"); return g.line(ind, f"trim({o})")
        if c == 17: return g.line(ind, f"if {o}.tags.len > 0 {{ {o}.tags[{i} % {o}.tags.len] = {g.text()} }}")
        if c == 18: return g.line(ind, f"{o}.told = {r.choice(['none', g.text()])}")
        if c == 19: return g.line(ind, r.choice([f"c.last = {g.text()}", f"c.last = c.last + {g.text()}", 'if c.last.len > 60 { c.last = "" }', f"c.log.push({g.text()})", "if c.log.len > 9 { c.log = [] }"]))
        if c == 20: g.line(ind, f"c.spare.push({g.node()})"); return g.line(ind, r.choice(["if c.spare.len > 5 { c.spare.remove(0) }", "if c.spare.len > 4 { c.spare = [] }", "if c.spare.len > 6 { c.spare.truncate(3) }"]))
        if c in (21, 22): return g.line(ind, f"note(c, look({o}, 2))")
        if c == 23:
            t = r.choice(["str", "strs", "row", "val", "lab"]); x = dict(str=g.text, strs=g.strs, row=g.row, val=g.val, lab=g.lab)[t](); v = g.new(t[0])
            var = r.random() < .6 and t != "lab"
            if t == "row" and r.random() < .5: x = f"(if {o}.rows.len > 0 {{ {o}.rows[0] }} else {{ {x} }})"
            g.line(ind, f"{'var' if var else 'let'} {v} = {x}"); return g.scope.append((v, t, var))
        if c == 24 and (v := g.pick("row", True)): return g.line(ind, r.choice([f"{v} = {g.row()}", f"{v}.words.push({g.text()})", f"{v}.text = {g.text()}", f"{v}.to = {g.node()}", f"fill(mut {v}.words, {i})"]))
        if c == 25 and (v := g.pick("strs", True)): return g.line(ind, r.choice([f"{v} = {g.strs()}", f"{v}.push({g.text()})", f"fill(mut {v}, {i})", f"if {v}.len > 5 {{ {v}.truncate(1) }}"]))
        if c == 26:
            t = r.choice(["row", "strs", "val", "str", "lab"]); v = g.pick(t)
            if v: return g.line(ind, f"note(c, {dict(row=f'row({v}, 2)', strs=f'words({v}[..])', val=f'value({v}, 2)', str=f'code({v})', lab=f'label({v}, 2)')[t]})")
        if c in (27, 28, 29) and g.at + 1 < g.fns: return g.call(ind)
        if c == 30 and loop: return g.line(ind, f"if {i} % {r.randrange(4, 9)} == 3 {{ {r.choice(['continue', 'break', 'continue', g.leave()])} }}")
        if c == 31:
            v = g.new("p"); g.line(ind, f"match {o}.val {{"); g.line(ind + 1, f".One({v}) => {{"); g.scope.append((v, "n", False)); g.body(ind + 2, depth + 1, loop, 2); g.scope.pop(); g.line(ind + 1, "}")
            g.line(ind + 1, f".Kept({v}) => {{ note(c, label({v}, 2)) }}"); g.line(ind + 1, f".Many({v}) => {{ note(c, {v}.len) }}"); g.line(ind + 1, "else => {}"); return g.line(ind, "}")
        if c == 32:
            v = g.new("q"); g.line(ind, f"if let {v} = {o}.next {{"); g.scope.append((v, "n", False)); g.body(ind + 1, depth + 1, loop, 3); g.scope.pop(); return g.line(ind, "}")
        if c == 33:
            v = g.new("s"); g.line(ind, f"let {v} = {o}.tags[..]"); return g.line(ind, f"note(c, words({v}))")
        if c == 34: return g.line(ind, f"fill(mut {o}.tags, {i})")
        if c == 35: v = g.new("z"); g.line(ind, f"var {v} = 0"); g.line(ind, f"scratch {{ {v} = code({g.text()} + {g.text()}) + look({o}, 1) }}"); return g.line(ind, f"note(c, {v})")
        if c == 36: return g.line(ind, f"if {o}.rows.len > 0 {{ turn(mut {o}.rows[{i} % {o}.rows.len], {i}) }}")
        g.line(ind, f"c.add({i} + {o}.kids.len + {o}.tags.len)")
    def call(g, ind):
        """hands on references, places in lists and slices, and looks at its own afterwards"""
        r = g.r; k = r.randrange(g.at + 1, g.fns); a, b = g.node(), g.pick("n") or "o"; kind = r.randrange(5); m = g.fn[k]
        rowv, strv = g.pick("row", True), g.pick("strs", True)
        if not rowv: rowv = g.new("r"); g.line(ind, f"var {rowv} = {g.row()}")
        if not strv: strv = g.new("s"); g.line(ind, f"var {strv} = {g.strs()}")
        pre, p = "", f"mut {rowv}"
        s = r.choice([f"{b}.tags[..]", f"{a}.tags[..]", f"[{g.text()}]", f"{b}.tags[0..min({b}.tags.len, 2)]"]) if r.random() < .7 else "[]"
        x = f"mut {strv}"
        f = f"f{k}(c, {a}, {p}, {x}, {s})"
        if m: v = g.new("w"); f = r.choice([f"match {f} {{ .Ok({v}) => {{ note(c, code({v})) }}, .Err({v}) => {{ note(c, {v}.len) }} }}", f"note(c, code(try {f}))" if g.res else f"let _ = {f}"])
        g.line(ind, pre + f + (" }" if pre else "")); g.line(ind, f"note(c, look({b}, 2))")
    def body(g, ind, depth, loop, n):
        keep = len(g.scope); a = len(g.out)
        for _ in range(n): g.stmt(ind, depth, loop)
        if len(g.out) == a: g.line(ind, "c.add(1)")
        del g.scope[keep:]
    def loop(g, ind, depth):
        r = g.r; c = r.randrange(7); times = r.choice([5, 12, 40] if depth == 0 else [2, 3, 5]); i = g.new("i"); o = g.pick("n") or "o"; more = [(i, "i", False)]
        if c < 3: g.line(ind, f"for {i} in 0..{times} {{")
        elif c == 3: x = g.new("k"); g.line(ind, f"for {i}, {x} in {o}.kids {{"); more.append((x, "n", False))
        elif c == 4: x = g.new("r"); g.line(ind, f"for {i}, {x} in {o}.rows {{"); more.append((x, "row", False))
        elif c == 5: x = g.new("t"); g.line(ind, f"for {i}, {x} in {o}.tags {{"); more.append((x, "str", False))
        else: g.line(ind, f"var {i} = 0"); g.line(ind, f"while {i} < {times} {{"); g.line(ind + 1, f"{i} += 1")
        g.line(ind + 1, "c.steps += 1"); g.line(ind + 1, "if c.steps > 1500 { break }")
        keep = len(g.scope); g.scope += more; g.body(ind + 1, depth + 1, True, r.randrange(2, 8)); del g.scope[keep:]; g.line(ind, "}")
    def text_of(g):
        g.fn = [g.r.random() < .4 for _ in range(g.fns)]; g.fn[0] = False
        for k in range(g.fns):
            g.at = k; g.res = g.fn[k]; g.budget = 30 if k == 0 else 18
            if k == 0:
                g.line(0, "fn main() {"); g.line(1, 'let c = new Ctx{steps: 0, sum: 1, last: ""}'); g.line(1, 'let o = new Node{name: "root", tags: ["x", "y"], rows: [Row{text: "r", to: none}]}'); g.line(1, 'let hold = made(3)'); g.line(1, "o.next = hold"); g.line(1, "o.kids.push(hold)")
                g.scope = [("o", "n", False), ("hold", "n", False)]; g.body(1, 0, False, g.r.randrange(6, 14))
                g.line(1, 'print("{c.sum} {look(o, 3)} {look(hold, 3)} {c.log.len} {c.last.len}")'); g.line(0, "}")
            else:
                g.line(0, f"fn f{k}(c: &mut Ctx, o: &mut Node, mut r: Row, mut xs: List<str>, sl: []str){' -> Result<str, str>' if g.res else ''} {{")
                g.line(1, "c.steps += 5"); g.line(1, f"if c.steps > 1500 {{ {'return .Ok(o.name)' if g.res else 'return'} }}")
                g.scope = [("o", "n", False), ("r", "row", True), ("xs", "strs", True)]; g.body(1, 0, False, g.r.randrange(3, 9)); g.line(1, "note(c, look(o, 2) + row(r, 1) + words(xs[..]) + words(sl))")
                if g.res: g.line(1, "return .Ok(o.name)")
                g.line(0, "}")
        return HEAD + "\n".join(g.out) + "\n"
FIXED = [x.split("\n", 1)[1] for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref_loops.txt")).read().split("//// ")[1:]]
def one(k):
    src = FIXED[-k - 1] if k < 0 else Gen(random.Random(f"refs{k}")).text_of(); p = f"{tmp}/r{k}.fang"; open(p, "w").write(src); want = None
    for mode, tidy in (("--dev", "off"), ("--dev", "0"), ("--release", "0"), ("--dev", "700"), ("--release", "5000")):
        if k > 0 and k % 3 and mode == "--release": continue
        x = f"{tmp}/r{k}"
        b = subprocess.run([fang, "build", mode, p, "-o", x], capture_output=True, text=True, env={**os.environ, "FANG_TIDY": tidy})
        if b.returncode: return k, "refused" if want is None else "refused only with " + tidy, b.stdout + b.stderr, src
        try: r = subprocess.run([x], capture_output=True, text=True, errors="replace", timeout=20, env={**os.environ, "FANG_MEMORY": "400"})
        except subprocess.TimeoutExpired: return k, f"slow {mode} {tidy}", "", src
        got = (r.returncode, r.stdout, r.stderr[:300] if r.returncode else "")
        if want is None: want = got
        elif got[:2] != want[:2]: return k, f"DIFFERS {mode} FANG_TIDY={tidy}", f"{want}\n{got}", src
    return k, "ok" if want[0] == 0 else "stops", want[2], src
bad = refused = stops = 0; said = {}
with ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for k, how, more, src in ex.map(one, [*range(-len(FIXED), 0), *range(seed * 100000, seed * 100000 + count)]):
        if k < 0 and how in ("refused", "stops"): how = "by hand: " + how
        if how == "refused":
            refused += 1; w = more.split("[")[2].split("]")[0] if more.count("[") > 1 else more[:80]; said.setdefault(more.split("\n")[0][:110], k)
        elif how == "stops": stops += 1; said.setdefault(more[:110], k)
        elif how != "ok":
            bad += 1; f = os.path.join(tempfile.gettempdir(), f"fang-refs-{k}.fang"); open(f, "w").write(src); print(f"{how}: {f}\n{more[:600]}")
shutil.rmtree(tmp, ignore_errors=True)
print(f"{count} programs, {refused} refused, {stops} stop early, {bad} bad")
if os.environ.get("SAY"): print("\n".join(f"{v}: {k}" for k, v in said.items()))
sys.exit(bad > 0 or refused * 3 > count)
