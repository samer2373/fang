#!/usr/bin/env python3
# Slices of lists that grow. Usage: fuzz_views.py FANG [PROGRAMS] [SEED]
# Random programs keep slices (in variables, structs, lists, lambdas, behind references), let the lists grow and write to them.
# A program that is accepted must print the same however much room its lists had when they were made.
import random, subprocess, sys, os, tempfile, re
from concurrent.futures import ThreadPoolExecutor
FANG = os.path.abspath(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 300; SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 1
HEAD = """struct V { v: []i64, n: i64 = 0 }
struct In { items: List<i64> }
struct Box { items: List<i64>, other: List<i64>, deep: In, n: i64 = 0 }
struct Holder { s: []i64 }
fn mk(n: i64, room: i64) -> List<i64> {
    var xs = [10, 11, 12, 13]             // no room at all
    if room > 0 { xs = [] }
    for i in xs.len..n + room { xs.push(i + 10) }
    xs.truncate(n)
    let after = [n; 3]          // so that it cannot grow where it is
    return if after.len == 3 { xs } else { [] }
}
fn head(xs: List<i64>) -> []i64 { return xs[0..2] }
fn same(v: []i64) -> []i64 { return v }
fn pick(a: []i64, b: []i64, first: bool) -> []i64 { if first { return a }; return b }
fn fresh(xs: List<i64>) -> []i64 { return copy(xs[0..2]) }
fn grow(mut xs: List<i64>) { xs.push(1) }
fn put(mut xs: List<i64>, x: i64) { xs[0] = x }
fn both(mut xs: List<i64>, x: i64) { xs.push(x); xs[0] = x }
fn early(mut xs: List<i64>, x: i64) { xs[0] = x; xs.push(x) }
fn sum(v: []i64) -> i64 { var t = 0; for x in v { t = t * 3 + x }; return t }
fn grow_sum(mut xs: List<i64>, v: []i64) -> i64 { xs.push(5); xs[1] = 77; return sum(v) }
fn grow_v(mut xs: List<i64>, h: V) -> i64 { xs.push(5); xs[1] = 78; return sum(h.v) }
fn set0(v: [mut]i64, x: i64) { v[0] = x }
fn keep(mut h: V, xs: List<i64>) { h.v = xs[0..2] }
fn Box.add(mut self, x: i64) { self.items.push(x); self.items[0] = x }
fn Box.more(mut self, x: i64) { self.other.push(x); self.other[0] = x }
fn Box.look(self) -> []i64 { return self.items[0..2] }
fn far_deep(b: &mut Box, x: i64) { b.deep.items.push(x); b.deep.items[1] = x }
fn Box.deeper(mut self, x: i64) { both(mut self.deep.items, x) }
fn outer(mut n: List<List<i64>>, x: i64) { n[1].push(x); n[1][1] = x }
fn far(b: &mut Box, x: i64) { b.items.push(x); b.items[0] = x }
fn far_look(b: &mut Box) -> []i64 { return b.items[0..2] }
fn far_keep(h: &mut Holder, v: []i64) { h.s = v }
struct Both { xs: List<i64>, v: []i64 }
fn mk_both(n: i64, room: i64) -> Both { let xs = mk(n, room); return Both{xs: xs, v: xs[0..2]} }
fn wrap(xs: List<i64>) -> Both { return Both{xs: xs, v: xs.view()} }
fn unwrap(b: Both) -> List<i64> { return b.xs }
fn refill(mut b: Both, room: i64) { let xs = mk(4, room); b.v = xs[0..2]; b.xs = xs }
fn lend(mut h: V, room: i64) -> List<i64> { let xs = mk(4, room); h.v = xs[0..2]; return xs }
fn mv(mut from: List<i64>, mut to: List<i64>) { to = from; from = [1, 2] }
fn trade(mut a: List<i64>, mut b: List<i64>) { let t = a; a = b; b = t }
fn Box.take(mut self) -> List<i64> { let old = self.items; self.items = [3, 4]; return old }
fn Box.give(mut self, xs: List<i64>) { self.other = xs }
fn Box.shift(mut self) { self.other = self.items; self.items = [5, 6] }
fn Box.out(mut self) -> In { let d = self.deep; self.deep = In{items: [7, 8]}; return d }
fn far_take(b: &mut Box) -> List<i64> { let old = b.items; b.items = [3, 4]; return old }
fn far_give(b: &mut Box, xs: List<i64>) { b.items = xs }
fn Box.reset(mut self, x: i64) { self.items = [x, 1]; self.items.push(x); self.items[0] = 2 }
fn Box.back(mut self, x: i64) { let old = self.items; self.items = []; self.items = old; self.items.push(x); self.items[0] = x }
fn Box.some(mut self, x: i64) { if x % 2 == 0 { self.items = [x, 1] }; self.items.push(x); self.items[0] = x }
fn Box.turn(mut self) { let t = self.items; self.items = self.other; self.other = t }
fn Box.fill(mut self, x: i64) -> List<i64> { let old = self.take(); self.items.push(x); self.items[0] = x; return old }
fn Box.loop(mut self, n: i64) -> List<i64> { var last = [1, 2]; for i in 0..n { last = self.items; self.items = [i, i] }; return last }
fn fresh_view(mut b: Box, room: i64) -> []i64 { b.items = mk(4, room); let v = b.items[0..2]; b.items.push(3); return v }
fn give(xs: List<i64>) -> List<i64> { return xs }
fn put_v(a: [mut]V, v: []i64) { a[0] = V{v: v} }
fn seen(h: &mut Holder) -> i64 { return sum(h.s) }
fn id(b: &mut Box) -> &mut Box { return b }
fn far_new(b: &mut Box, room: i64) -> []i64 { b.items = mk(4, room); return b.items[0..2] }
fn call(f: fn(List<i64>) -> []i64, xs: List<i64>) -> []i64 { return f(xs) }
fn choose(a: List<i64>, b: List<i64>, first: bool) -> List<i64> { return if first { a } else { b } }
fn maybe(xs: List<i64>, yes: bool) -> ?List<i64> { if yes { return xs }; return none }
fn nest(xs: List<i64>) -> List<List<i64>> { return [xs, [1, 2]] }
fn into(mut n: List<List<i64>>, xs: List<i64>) { n.push(xs); n.swap(0, n.len - 1) }
fn last_of(mut n: List<List<i64>>) -> List<i64> { let x = n.pop()!; n.push([9, 8]); return x }
fn give_grow(xs: List<i64>, x: i64) -> List<i64> { var ys = xs; ys.push(x); ys[0] = x; return ys }
fn again(mut xs: List<i64>, n: i64) -> List<i64> { if n > 0 { return again(mut xs, n - 1) }; let old = xs; xs = [2, 1]; return old }
"""
class G:
    def __init__(self, r): self.r = r; self.k = 0; self.views = []; self.structs = []; self.fns = []; self.lists = ["a", "b", "g.items", "g.other", "r.items", "q.items", "n[0]", "n[1]", "r.deep.items"]; self.muts = []; self.out = []; self.depth = 1; self.vv = []
    def name(self, p): self.k += 1; return p + str(self.k)
    def w(self, s): self.out.append("    " * self.depth + s)
    def lst(self): return self.r.choice(self.lists)
    def num(self): return str(self.r.randint(100, 999))
    def slice(self):
        r = self.r; c = r.randint(0, 15)
        if c == 15: return "fresh_view(mut g, room)"
        if c == 13: return f"far_new({r.choice('rq')}, room)"
        if c == 14: return f"call({r.choice(['head', '|l| l[0..2]'])}, {self.lst()})"
        if c <= 2: return f"{self.lst()}[0..2]"
        if c == 3: return f"{self.lst()}.view()"
        if c == 4: return f"head({self.lst()})"
        if c == 5: return f"same({self.slice()})"
        if c == 6: return f"pick({self.slice()}, {self.slice()}, {r.choice(['true', 'false'])})"
        if c == 7: return f"fresh({self.lst()})"
        if c == 8: return "g.look()"
        if c == 9: return f"far_look({r.choice(['r', 'q'])})"
        if c == 10 and self.views: return f"{r.choice(self.views)}[0..2]"
        if c == 11 and self.structs: return f"{r.choice(self.structs)}.v"
        if c == 12: return f"(if t {{ {self.slice()} }} else {{ {self.slice()} }})"
        return f"{self.lst()}[..2]"
    def use(self):
        r = self.r; c = r.randint(0, 6)
        if c <= 2 and self.views: return f"sum({r.choice(self.views)})"
        if c == 3 and self.structs: return f"sum({r.choice(self.structs)}.v)"
        if c == 4 and self.fns: return f"{r.choice(self.fns)}(1)"
        if c == 5 and self.vv: return f"sum({r.choice(self.vv)}[0])"
        if c == 6: return r.choice(["sum(h.s)", "sum(h2.s)", "sum(vw[0].v)", "sum(vs[1].v)", "sum(vs[0].v)", "seen(h2)", "sum(vw[1].v)", "peek()"])
        return f"sum({self.lst()}[..])"
    def stmt(self):
        r = self.r; c = r.randint(0, 36)
        if c <= 3: n = self.name("v"); self.w(f"{r.choice(['let', 'var'])} {n}: []i64 = {self.slice()}"); self.views.append(n)
        elif c == 4: n = self.name("s"); self.w(f"var {n} = V{{v: {self.slice()}}}"); self.structs.append(n)
        elif c == 5 and self.views: n = self.name("f"); self.w(f"let {n}: fn(i64) -> i64 = |i| {r.choice(self.views)}[i]"); self.fns.append(n)
        elif c == 6: n = self.name("m"); l = self.lst(); self.w(f"let {n} = {l}.view_mut()"); self.muts.append(n)
        elif c == 7 and self.muts: self.w(r.choice([f"{r.choice(self.muts)}[1] = {self.num()}", f"set0({r.choice(self.muts)}, {self.num()})"]))
        elif c in (8, 9): self.w(f"{self.lst()}.push({self.num()})")
        elif c in (10, 11): self.w(f"{self.lst()}[{r.randint(0, 1)}] = {self.num()}")
        elif c == 12: self.w(r.choice([f"grow(mut {self.lst()})", f"put(mut {self.lst()}, {self.num()})", f"both(mut {self.lst()}, {self.num()})", f"early(mut {self.lst()}, {self.num()})", f"sort(mut {self.lst()})"]))
        elif c == 13: self.w(r.choice([f"g.add({self.num()})", f"g.more({self.num()})", f"far(r, {self.num()})", f"far(q, {self.num()})", f"far_deep(q, {self.num()})", f"g.deeper({self.num()})", f"outer(mut n, {self.num()})", "n.push([1, 2])", "n.insert(0, mk(4, room))", "n.reverse()", f"both(mut id({r.choice('rq')}).items, {self.num()})", f"id(q).items.push({self.num()})", f"id(r).items[0] = {self.num()}"]))
        elif c == 14: self.w(f"print(grow_sum(mut {self.lst()}, {self.slice()}))")
        elif c == 15: self.w(f"print(grow_v(mut {self.lst()}, V{{v: {self.slice()}}}))")
        elif c == 16 and self.structs: self.w(r.choice([f"keep(mut {r.choice([x for x in self.structs if x[0] == 's'] or ['s0'])}, {self.lst()})", f"{r.choice(self.structs)}.v = {self.slice()}"]))
        elif c == 17: self.w(f"far_keep(h, {self.slice()})")
        elif c == 18: self.w(f"{self.lst()} = mk(4, room)")
        elif c == 19: n = self.name("w"); self.w(f"var {n}: List<[]i64> = [{self.slice()}]"); self.vv.append(n)
        elif c == 20 and self.vv: self.w(f"{r.choice(self.vv)}[0] = {self.slice()}")
        elif c in (21, 22) and self.depth < 3:
            self.w(r.choice([f"if t {{", f"if {self.use()} > 60 {{", "for _ in 0..2 {", "for _ in 0..3 {"]))
            loop = self.out[-1].strip().startswith("for")
            keep = [list(x) for x in (self.views, self.structs, self.fns, self.muts, self.vv, self.lists)]
            self.depth += 1
            for _ in range(r.randint(1, 4)): self.stmt()
            if loop and r.random() < .3: self.w(f"if {self.use()} > 90 {{ {r.choice(['break', 'continue'])} }}")
            self.depth -= 1
            self.views, self.structs, self.fns, self.muts, self.vv, self.lists = keep
            self.w("}")
        elif c == 35:
            l = self.lst()
            if "." not in l and "[" not in l: self.w(f"par for i, row in rows({l}, 1) {{ row[0] = {self.num()} }}")
        elif c == 36:
            l = self.lst()
            if "." not in l and "[" not in l: self.w(f"par for i in 0..{l}.len {{ {l}[i] = i + {self.num()} }}")
        elif c == 23:
            self.w(f"for x in {self.lst()}[0..2] {{ {self.lst()}.push(x); {self.lst()}[1] = x + 5; print(x) }}")
        elif c == 24:
            n = self.name("z"); self.w(f"let {n} = {self.lst()}"); 
            if self.r.random() < .5: m = self.name("v"); self.w(f"let {m}: []i64 = {n}[0..2]"); self.views.append(m)
            else: self.w(f"print(sum({n}[..]))")
        elif c in (26, 27, 28):
            n = self.name("y"); self.w(f"var {n} = {self.moved()}"); self.lists.append(n)
        elif c == 29: self.w(f"{self.lst()} = {self.moved()}")
        elif c == 30:
            n = self.name("p"); self.w(f"var {n} = {r.choice(['mk_both(4, room)', f'wrap({self.moved()})', f'Both{{xs: {self.lst()}, v: {self.slice()}}}'])}"); self.lists.append(n + ".xs"); self.structs.append(n)
            if r.random() < .3: self.w(f"refill(mut {n}, room)")
        elif c == 31:
            a, b = self.lst(), self.lst()
            if a.split("[")[0].split(".")[0] != b.split("[")[0].split(".")[0]: self.w(f"{r.choice(['mv', 'trade'])}(mut {a}, mut {b})")
        elif c == 32: self.w(r.choice([f"g.give({self.moved()})", "g.shift()", f"h2.s = {self.slice()}", f"vs[0].v = {self.slice()}", f"vw[1].v = {self.slice()}", f"put_v(vs.view_mut(), {self.slice()})", f"vs[1] = V{{v: {self.slice()}}}", f"vs.push(V{{v: {self.slice()}}})", "g.turn()", f"g.reset({self.num()})", f"g.back({self.num()})", f"g.some({self.num()})", f"far_give({r.choice('rq')}, {self.moved()})", f"into(mut n, {self.moved()})", f"n = nest({self.moved()})"]))
        elif c == 33 and self.structs: n = self.name("y"); self.w(f"var {n} = lend(mut {r.choice([x for x in self.structs if x[0] == 's'] or ['s0'])}, room)"); self.lists.append(n)
        else: self.w(f"print({self.use()})")
    def moved(self):
        r = self.r; l = self.lst()
        return r.choice([l, "g.take()", f"g.fill({self.num()})", "g.loop(2)", "g.loop(b.len - 4)", "g.out().items", f"far_take({r.choice('rq')})", f"give({l})", f"choose({l}, {self.lst()}, t)", f"maybe({l}, t) ?? {self.lst()}", f"nest({l})[0]", "last_of(mut n)", f"give_grow({l}, {self.num()})", "again(mut a, 2)", f"unwrap(wrap({l}))", f"wrap({l}).xs", "mk(4, room)"])
    # helpers that move lists around, made at random from a few steps: what one of them does with a list must be known to its caller
    def helper(self, k):
        r = self.r; out = []; here = ["b.items", "b.other", "x"]; olds = []
        def step(d):
            c = r.randint(0, 9); p = r.choice(here); q = r.choice(here + olds)
            if d < 3 and r.random() < .15:         # out and back in, perhaps
                n = f"o{len(out)}{d}"; out.append("    " * d + f"var {n} = {p}"); olds.append(n); out.append("    " * d + f"{p} = [6, 7, 8]")
                if r.random() < .5: step(d)
                if r.random() < .7: out.append("    " * d + f"{p} = {n}")
                return
            if c <= 1: n = f"o{len(out)}{d}"; out.append("    " * d + f"var {n} = {p}"); olds.append(n)
            elif c <= 3: out.append("    " * d + f"{p} = {r.choice(['[6, 7, 8]', 'mk(4, room)'])}")
            elif c <= 5 and p != q: out.append("    " * d + f"{p} = {q}")
            elif c == 6: out.append("    " * d + f"{q}.push({self.num()})")
            elif c == 7: out.append("    " * d + f"{q}[0] = {self.num()}")
            elif c == 8 and d < 3:
                was = list(olds); out.append("    " * d + r.choice(["if t {", "for _ in 0..2 {"]))
                for _ in range(r.randint(1, 2)): step(d + 1)
                if r.random() < .2 and "if t" in "".join(out[-3:]): out.append("    " * (d + 1) + "return [4, 4, 4]")
                out.append("    " * d + "}"); olds[:] = was
            elif c == 9 and k > 0: out.append("    " * d + f"let _ = m{r.randint(0, k - 1)}(mut b, mut x, room, t)")
        for _ in range(r.randint(1, 5)): step(1)
        return f"fn m{k}(mut b: Box, mut x: List<i64>, room: i64, t: bool) -> List<i64> {{\n" + "\n".join(out) + f"\n    return {r.choice(here + olds + ['[5, 6, 7]'])}\n}}\n"
    def focused(self):
        r = self.r; self.more = "".join(self.helper(k) for k in range(3)); lists = ["g.items", "g.other", "a"]
        if r.random() < .25:            # a list, and a slice of it, from the same function
            self.w(r.choice(["var p = mk_both(4, room)", "var p = wrap(mk(4, room))", "var p = Both{xs: a, v: a[0..2]}\n    refill(mut p, room)", "var p = Both{xs: a, v: [7, 8]}\n    p.xs = lend(mut s0, room)\n    p.v = s0.v"])); lists.append("p.xs")
            if r.random() < .5: self.w(f"p.xs.push({self.num()})"); self.w(f"p.xs[0] = {self.num()}")
            if r.random() < .7: self.w("print(sum(p.v))")
        for i in range(r.randint(1, 2)): self.w(f"let v{i} = {r.choice(lists)}[0..2]")
        for i in range(r.randint(1, 3)):
            if r.random() < .7: self.w(f"var y{i} = m{r.randint(0, 2)}(mut g, mut a, room, t)"); lists.append(f"y{i}")
            else: self.w(f"{r.choice(lists)}.push({self.num()})")
        for _ in range(r.randint(0, 2)):        # kept where others see it, too
            x = f"{r.choice(lists)}[0..2]"; self.w(r.choice([f"h.s = {x}", f"h2.s = {x}", f"vs[0].v = {x}", f"vw[1].v = {x}", f"put_v(vs.view_mut(), {x})", f"vs[1] = V{{v: {x}}}", f"far_keep(h2, {x})"]))
        if r.random() < .8: l = r.choice(lists); self.w(f"{l}.push({self.num()})"); self.w(f"{l}[0] = {self.num()}")
        for i in range(2):
            if f"let v{i}" in "\n".join(self.out): self.w(f"print(sum(v{i}))")
        if r.random() < .5: self.w("print(" + r.choice(["sum(h.s)", "sum(h2.s)", "sum(vw[0].v)", "sum(vs[1].v)", "sum(vs[0].v)", "seen(h2)", "sum(vw[1].v)", "peek()"]) + ")")
        for l in lists:
            if r.random() < .3: self.w(f"print(sum({l}[..]))")
    def program(self):
        self.more = ""
        if self.r.random() < .5: self.focused(); return self.whole()
        for _ in range(self.r.randint(4, 14)): self.stmt()
        for l in self.lists:          # what is not used any more may be handed on without a copy
            if self.r.random() < .5: self.w(f"print(sum({l}[..]))")
        return self.whole()
    def whole(self):
        return HEAD + self.more + "fn go(room: i64, t: bool) {\n    var a = mk(4, room)\n    var b = mk(4, room)\n    var n = [mk(4, room), mk(4, room)]\n    var g = Box{items: mk(4, room), other: mk(4, room), deep: In{items: mk(4, room)}}\n    let r = new Box{items: mk(4, room), other: [], deep: In{items: mk(4, room)}}\n    let q = r\n    let h = new Holder{s: [7, 8]}\n    let h2 = h\n    var vs = [V{v: [7, 8]}, V{v: [7, 9]}]\n    let vw = vs.view_mut()\n    let peek: fn() -> i64 = || sum(h.s)\n    var s0 = V{v: [7, 8]}\n" + "\n".join(self.out) + "\n}\nfn main() {\n    for room in [0, 1, 2, 3, 40] { for t in [true, false] {\n        print(\"room\")\n        go(room, t)\n    } }\n}\n"
def one(i):
    p = G(random.Random(SEED * 1000003 + i)).program()
    f = os.path.join(TMP, f"p{i}.fang"); open(f, "w").write(p)
    r = subprocess.run([FANG, "run", f], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        codes = set(re.findall(r"\[(stale-view|aliased-mut)\]", re.sub(r"\x1b\[[0-9;]*m", "", r.stderr)))
        errs = set(re.findall(r"error\[([a-z-]+)\]", re.sub(r"\x1b\[[0-9;]*m", "", r.stderr)))
        if codes and errs <= {"stale-view", "aliased-mut"}: return "refused", p, ""
        return "broken", p, r.stderr[:600]
    runs = r.stdout.split("room\n")[1:]
    if len(runs) != 10: return "broken", p, r.stdout[-300:]
    for t in (0, 1):
        if len({runs[k * 2 + t] for k in range(5)}) != 1: return "wrong", p, "\n".join(runs[k * 2 + t].replace("\n", " ") for k in range(5))
    # whether a refusal was needed: nothing says so here, so only their share is reported
    return "fine", p, ""
with tempfile.TemporaryDirectory() as TMP:
    n = {"fine": 0, "refused": 0, "wrong": 0, "broken": 0}; shown = 0
    with ThreadPoolExecutor(8) as ex:
        for i, (what, p, msg) in enumerate(ex.map(one, range(N))):
            n[what] += 1
            if what in ("wrong", "broken") and shown < int(os.environ.get("SHOW", "2")):
                shown += 1; print(f"--- program {i}: {what}\n{p[len(HEAD):]}\n{msg}")
    print(f"views: {n['fine']} of {N} programs do the same whatever room their lists have, {n['refused']} refused, {n['wrong']} depend on it, {n['broken']} broken")
    sys.exit(1 if n["wrong"] or n["broken"] or n["fine"] < N / 10 else 0)
