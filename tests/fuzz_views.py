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
"""
class G:
    def __init__(self, r): self.r = r; self.k = 0; self.views = []; self.structs = []; self.fns = []; self.lists = ["a", "b", "g.items", "g.other", "r.items", "q.items", "n[0]", "n[1]", "r.deep.items"]; self.muts = []; self.out = []; self.depth = 1; self.vv = []
    def name(self, p): self.k += 1; return p + str(self.k)
    def w(self, s): self.out.append("    " * self.depth + s)
    def lst(self): return self.r.choice(self.lists)
    def num(self): return str(self.r.randint(100, 999))
    def slice(self):
        r = self.r; c = r.randint(0, 12)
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
        if c == 6: return "sum(h.s)"
        return f"sum({self.lst()}[..])"
    def stmt(self):
        r = self.r; c = r.randint(0, 25)
        if c <= 3: n = self.name("v"); self.w(f"{r.choice(['let', 'var'])} {n}: []i64 = {self.slice()}"); self.views.append(n)
        elif c == 4: n = self.name("s"); self.w(f"var {n} = V{{v: {self.slice()}}}"); self.structs.append(n)
        elif c == 5 and self.views: n = self.name("f"); self.w(f"let {n}: fn(i64) -> i64 = |i| {r.choice(self.views)}[i]"); self.fns.append(n)
        elif c == 6: n = self.name("m"); l = self.lst(); self.w(f"let {n} = {l}.view_mut()"); self.muts.append(n)
        elif c == 7 and self.muts: self.w(r.choice([f"{r.choice(self.muts)}[1] = {self.num()}", f"set0({r.choice(self.muts)}, {self.num()})"]))
        elif c in (8, 9): self.w(f"{self.lst()}.push({self.num()})")
        elif c in (10, 11): self.w(f"{self.lst()}[{r.randint(0, 1)}] = {self.num()}")
        elif c == 12: self.w(r.choice([f"grow(mut {self.lst()})", f"put(mut {self.lst()}, {self.num()})", f"both(mut {self.lst()}, {self.num()})", f"early(mut {self.lst()}, {self.num()})", f"sort(mut {self.lst()})"]))
        elif c == 13: self.w(r.choice([f"g.add({self.num()})", f"g.more({self.num()})", f"far(r, {self.num()})", f"far(q, {self.num()})", f"far_deep(q, {self.num()})", f"g.deeper({self.num()})", f"outer(mut n, {self.num()})", "n.push([1, 2])", "n.insert(0, mk(4, room))", "n.reverse()"]))
        elif c == 14: self.w(f"print(grow_sum(mut {self.lst()}, {self.slice()}))")
        elif c == 15: self.w(f"print(grow_v(mut {self.lst()}, V{{v: {self.slice()}}}))")
        elif c == 16 and self.structs: self.w(r.choice([f"keep(mut {r.choice(self.structs)}, {self.lst()})", f"{r.choice(self.structs)}.v = {self.slice()}"]))
        elif c == 17: self.w(f"far_keep(h, {self.slice()})")
        elif c == 18: self.w(f"{self.lst()} = mk(4, room)")
        elif c == 19: n = self.name("w"); self.w(f"var {n}: List<[]i64> = [{self.slice()}]"); self.vv.append(n)
        elif c == 20 and self.vv: self.w(f"{r.choice(self.vv)}[0] = {self.slice()}")
        elif c in (21, 22) and self.depth < 3:
            self.w(r.choice([f"if t {{", f"if {self.use()} > 60 {{", "for _ in 0..2 {", "for _ in 0..3 {"]))
            loop = self.out[-1].strip().startswith("for")
            keep = [list(x) for x in (self.views, self.structs, self.fns, self.muts, self.vv)]
            self.depth += 1
            for _ in range(r.randint(1, 4)): self.stmt()
            if loop and r.random() < .3: self.w(f"if {self.use()} > 90 {{ {r.choice(['break', 'continue'])} }}")
            self.depth -= 1
            self.views, self.structs, self.fns, self.muts, self.vv = keep
            self.w("}")
        elif c == 23:
            self.w(f"for x in {self.lst()}[0..2] {{ {self.lst()}.push(x); {self.lst()}[1] = x + 5; print(x) }}")
        elif c == 24:
            n = self.name("z"); self.w(f"let {n} = {self.lst()}"); 
            if self.r.random() < .5: m = self.name("v"); self.w(f"let {m}: []i64 = {n}[0..2]"); self.views.append(m)
            else: self.w(f"print(sum({n}[..]))")
        else: self.w(f"print({self.use()})")
    def program(self):
        for _ in range(self.r.randint(4, 14)): self.stmt()
        for l in self.lists: self.w(f"print(sum({l}[..]))")
        return HEAD + "fn go(room: i64, t: bool) {\n    var a = mk(4, room)\n    var b = mk(4, room)\n    var n = [mk(4, room), mk(4, room)]\n    var g = Box{items: mk(4, room), other: mk(4, room), deep: In{items: mk(4, room)}}\n    let r = new Box{items: mk(4, room), other: [], deep: In{items: mk(4, room)}}\n    let q = r\n    let h = new Holder{s: [7, 8]}\n" + "\n".join(self.out) + "\n}\nfn main() {\n    for room in [0, 1, 2, 3, 40] { for t in [true, false] {\n        print(\"room\")\n        go(room, t)\n    } }\n}\n"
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
