#!/usr/bin/env python3
"""Elements from outside of a `scratch` block, changed inside by functions: every body below, at every place, directly and handed on.
What stores something that was made in the block must be refused. What is accepted must print the same as without `scratch`, after the memory was used again.
usage: table_lent.py FANG"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); tmp = tempfile.mkdtemp(prefix="fang-lent-")
PRE = '''struct In { t: str, n: i64 }
enum E { Off, On(s: str), Num(n: i64) }
struct U { name: str, n: i64, a: [3]i64, xs: List<i64>, ss: List<str>, rows: List<In>, e: E, o: ?str, m: Map<str, i64>, f: fn(i64) -> i64, box: &mut In }
struct W { u: U, us: List<U>, k: [2]U }
fn mk(i: i64) -> str { return "long text made at run time number {i} {i * 7}" }
fn setn(mut x: i64, v: i64) { x = v }
fn sets(mut x: str, v: i64) { x = mk(v) }
fn put(mut x: In, v: i64) { x.t = mk(v) }
fn num(mut x: In, v: i64) { x.n = v }
fn keep(r: &mut In, v: i64) { r.t = mk(v) }
fn count(s: []str) -> i64 { return s.len + s[0].len }
fn part(s: []str) -> List<str> { return s.to_list() }
fn write_to(s: [mut]str, v: i64) { s[0] = mk(v) }
fn seti(s: [mut]i64, v: i64) { s[0] = v }
fn two(mut a: i64, mut b: str, v: i64) { a = v; b = mk(v) }
fn gen<T>(mut a: T, b: T) { a = b }
fn new_u(i: i64) -> U { return U{name: mk(i), n: 0, a: [0; 3], xs: [1, 2], ss: [mk(2)], rows: [In{t: mk(3), n: 0}], e: .On(mk(4)), o: mk(5), m: Map<str, i64>{}, f: |x| x + 1, box: new In{t: mk(6), n: 0}} }
fn show(u: U) {
    let e = match u.e { .On(s) => s, .Num(k) => "{k}", else => "off" }
    print("{u.name}|{u.n}|{u.a}|{u.xs}|{u.ss}|{u.rows}|{e}|{u.o ?? "none"}|{u.f(3)}|{u.box.t}|{u.m.len}")
}
'''
# "yes": must be accepted. "no": must be refused. "": either, but right.
BODIES = [
 ("yes", "self.n = v"), ("yes", "self.a[v % 3] = v"), ("yes", "self.xs[0] = v"), ("yes", "self.rows[0].n = v"), ("yes", "setn(mut self.n, v)"),
 ("yes", "num(mut self.rows[0], v)"), ("yes", "let t = \"{self.name} {self.rows.len}\"; self.n += t.len"), ("yes", "if v > 0 { self.act(v - 1) }; self.n += 1"),
 ("yes", "for r in self.rows { self.n += r.t.len }"), ("yes", "scratch { let t = mk(v); self.n += t.len }"), ("yes", "if let s = self.o { self.n += s.len }"),
 ("yes", "match self.e { .On(s) => { self.n += s.len }, else => {} }"), ("yes", "gen(mut self.n, v)"),
 ("yes", "self.n += count(self.ss[0..1])"), ("yes", "self.n += count(self.ss)"), ("no", "write_to(self.ss[0..1], v)"), ("no", "self.ss = part(self.ss[0..1])"), ("", "let k = part(self.ss[0..1]); self.n += k[0].len"),
 ("no", "self.name = mk(v)"), ("no", "self.o = mk(v)"), ("no", "self.e = .On(mk(v))"), ("", "self.e = .Num(v)"), ("no", "self.ss[0] = mk(v)"), ("no", "self.ss.push(mk(v))"),
 ("no", "for i in 0..99 { self.xs.push(i) }"), ("no", "self.rows[0].t = mk(v)"), ("no", "put(mut self.rows[0], v)"), ("no", "sets(mut self.name, v)"), ("no", "gen(mut self.name, mk(v))"),
 ("no", "two(mut self.n, mut self.name, v)"), ("no", "self.m[mk(v)] = v"), ("", "self.m[\"k\"] = v"), ("no", "let k = v; self.f = |x| x + k"), ("no", "self.box.t = mk(v)"),
 ("no", "let r = self.box; r.t = mk(v)"), ("no", "keep(self.box, v)"), ("no", "self = new_u(v)"), ("no", "self.rows = [In{t: mk(v), n: v}]"), ("no", "if v > 90 { self.name = mk(v) } else { self.n = v }"),
 ("no", "let w = self.ss.view_mut(); w[0] = mk(v)"), ("no", "for i in 0..2 { if i == 1 { self.ss[0] = mk(i) } }"),
 ("no", "scratch { let t = mk(v); self.name = t }"),
 ("", "var b = self; b.name = mk(v); b.xs[0] = 5; b.ss[0] = mk(v); self.n += b.name.len"), ("", "var b = self.ss; b[0] = mk(v); b.push(mk(v)); self.n += b.len"),
 ("", "var b = self.rows; b[0].t = mk(v); self.n += b.len"), ("", "let b = self.xs; self.xs[0] = v; self.n += b[0]"), ("", "let b = self; self.xs[0] = v; self.rows[0].n = v; self.n += b.xs[0]"),
 ("", "var t: List<str> = []; t = self.ss; t[0] = mk(v); self.n += t.len"), ("", "let t = self.xs; self.xs = self.xs; self.n += t.len"), ("", "let w = self.ss[0..1]; self.n += w[0].len"),
 ("", "var t = 0; par for i in 0..self.rows.len { t += self.rows[i].n }; self.n += t"), ("", "seti(self.xs[0..], v)"), ("", "self.xs.sort()"), ("", "self.ss.pop()"), ("", "self.ss.clear()"),
 ("", "let l = if v > 0 { self.ss } else { [\"a\"] }; var k = l; k[0] = mk(v); self.n += k.len"), ("", "par for i in 0..self.xs.len { self.xs[i] += v }"),
 ("", "let x = self.xs; for i in 0..x.len { self.xs[i] = x[i] + v }; self.n += x[0]"),
]
PLACES = {"us[0]": "var us = [new_u(1), new_u(2)]", "us[at]": "let at = 1; var us = [new_u(1), new_u(2)]", "u": "var u = new_u(1)", "w.u": "W", "w.us[1]": "W", "w.k[1]": "W"}
OUT = {"us[0]": "us[0]", "us[at]": "us[1]", "u": "u", "w.u": "w.u", "w.us[1]": "w.us[1]", "w.k[1]": "w.k[1]"}
WAYS = ["PLACE.act(ARG)", "PLACE.on(ARG)", "free(mut PLACE, ARG)", "if i % 2 == 0 { PLACE.on(ARG) } else { free(mut PLACE, ARG) }"]
def program(body, place, way):
    made = PLACES[place]
    if made == "W": made = "var w = W{u: new_u(1), us: [new_u(2), new_u(3)], k: [new_u(4), new_u(5)]}"
    lines = "\n    ".join(body.split("; "))
    return PRE + f'''fn U.act(mut self, v: i64) {{
    {lines}
}}
fn U.on(mut self, v: i64) {{ self.a[0] += 1; self.act(v) }}
fn free(mut x: U, v: i64) {{ x.on(v) }}
fn main() {{
    {made}
    for i in 0..6 {{
        scratch {{
            let pad = mk(i)
            {way.replace("PLACE", place).replace("ARG", "i + pad.len - pad.len")}
        }}
        scratch {{
            var junk: List<str> = []
            for j in 0..50 {{ junk.push(mk(j + 1000 * i)) }}
        }}
    }}
    show({OUT[place]})
}}
'''
LIMIT = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=1G", "-p", "MemorySwapMax=0"] if shutil.which("systemd-run") and os.environ.get("XDG_RUNTIME_DIR") else []
def one(job):
    k, (must, body), place, way = job
    src = program(body, place, way); f = f"{tmp}/a{k}.fang"; g = f"{tmp}/b{k}.fang"
    open(f, "w").write(src)
    c = subprocess.run([fang, "check", f], capture_output=True, text=True, timeout=60); said = re.sub("\x1b\\[[0-9;]*m", "", c.stdout + c.stderr)
    if c.returncode:
        if "[scratch-escape]" not in said: return "broken", src + said
        return ("needless", src + said) if must == "yes" else ("refused", "")
    if must == "no": return "WRONG", src
    a = subprocess.run(LIMIT + [fang, "run", f], capture_output=True, text=True, timeout=60)
    open(g, "w").write(src.replace("scratch {", "if true {"))
    b = subprocess.run(LIMIT + [fang, "run", g], capture_output=True, text=True, timeout=60)
    return ("accepted", "") if a.returncode == 0 and a.stdout and a.stdout == b.stdout else ("WRONG", src + a.stdout + a.stderr + "\n--- without scratch:\n" + b.stdout + b.stderr)
jobs = [(b, p, w) for b in BODIES for p in OUT for w in WAYS]
n = {}
with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
    for kind, text in ex.map(one, [(k, *j) for k, j in enumerate(jobs)]):
        n[kind] = n.get(kind, 0) + 1
        if text and n[kind] <= 2: print(f"=== {kind}\n{text}")
shutil.rmtree(tmp)
print(f"{len(jobs)} programs:", ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
sys.exit(1 if any(k in n for k in ("WRONG", "broken", "needless")) else 0)
