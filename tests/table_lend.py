#!/usr/bin/env python3
"""A function gets a large value, for which the compiler may hand over an address (src/lend.fang), and changes the place it came from in another way: through a `mut`
argument, a reference, a slice, a later argument. The value must stay what it was. Every place with every way, and however the variable is held.
To see that this finds something, let `can_lend` say yes to every place.
usage: table_lend.py FANG [--release] [EVERY]"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
fang = os.path.abspath(sys.argv[1]); rest = sys.argv[2:]; mode = "--release" if "--release" in rest else "--dev"; every = int(([a for a in rest if a.isdigit()] or ["1"])[0])
tmp = tempfile.mkdtemp(prefix="fang-lend-")
PRE = '''struct Big { n: i64, pad: [14]i64, xs: List<i64>, to: ?&mut Big }
struct Out { b: Big, c: Big, bs: List<Big>, two: [2]Big, e: E, in: In, r: &mut Big, q: &mut Big, rs: List<&mut Big>, m: Map<i64, Big>, o: ?Big }
struct In { k: i64, b: Big }
struct Hold { r: &mut Big, n: i64 }
struct Far { o: &mut Out }
enum E { No, Has(n: i64, b: Big) }
fn big() -> Big { return Big{n: 1, pad: [1; 14], xs: [1]} }
fn mk() -> Out {
    let r = new big()
    r.to = r
    var o = Out{b: big(), c: big(), bs: [big(), big()], two: [big(), big()], e: .Has(1, big()), in: In{k: 1, b: big()}, r: r, q: r, rs: [r, new big()], o: big()}
    o.m[1] = big()
    return o
}
fn hit(mut b: Big) { b.n = 77; b.pad[3] = 77; b.pad[13] = 77; b.xs[0] = 77 }
fn hit_pad(mut p: [14]i64) { p[3] = 77 }
fn hit_all(mut o: Out) {
    hit(mut o.b); hit(mut o.c); hit(mut o.two[0]); hit(mut o.two[1]); hit(mut o.in.b); hit(mut o.r); hit(mut o.q); hit(mut o.bs[0]); hit(mut o.bs[1]); hit(mut o.m[1]); hit(mut o.rs[0])
    o.e = .Has(77, o.b); o.o = o.b
}
fn hit_ref(r: &mut Big) { hit(mut r) }
fn sum(b: Big) -> i64 { return b.n * 1000 + b.pad[3] * 100 + b.pad[13] * 10 + b.xs[0] }
fn change(mut o: Out) -> i64 { hit_all(mut o); return 0 }
fn change_far(o: &mut Out) -> i64 { hit_all(mut o); return 0 }
fn Out.change(mut self) -> i64 { hit_all(mut self); return 0 }
'''
# (the type of the other argument, what the function does with it, the arguments for it: P is the place that the value came from, O the object)
WAYS = [
 ("mut w: Big", "hit(mut w)", ["mut P"]), ("mut w: i64", "w = 77", ["mut P.n", "mut P.pad[3]"]), ("mut w: [14]i64", "hit_pad(mut w)", ["mut P.pad"]), ("mut w: List<i64>", "w[0] = 77", ["mut P.xs"]),
 ("mut w: Out", "hit_all(mut w)", ["mut O"]), ("mut w: List<Big>", "hit(mut w[0]); hit(mut w[1])", ["mut O.bs"]), ("mut w: List<Big>", "w.insert(0, w[1]); w.pop(); hit(mut w[0]); hit(mut w[1])", ["mut O.bs"]), ("mut w: List<Big>", "w = []", ["mut O.bs"]),
 ("mut w: [2]Big", "hit(mut w[0]); hit(mut w[1])", ["mut O.two"]), ("mut w: E", "w = .No", ["mut O.e"]), ("mut w: E", "w = .Has(77, Big{n: 77, xs: [77]})", ["mut O.e"]), ("mut w: In", "hit(mut w.b)", ["mut O.in"]), ("mut w: Map<i64, Big>", "hit(mut w[1])", ["mut O.m"]), ("mut w: ?Big", "w = none", ["mut O.o"]),
 ("w: &mut Big", "hit(mut w)", ["O.r", "O.q", "O.rs[0]"]), ("w: &mut Big", "w.n = 77; w.pad = [77; 14]; w.xs = [77]", ["O.r"]), ("w: &mut Big", "hit_ref(w.to!)", ["O.r"]), ("w: Hold", "hit(mut w.r)", ["Hold{r: O.q, n: 1}"]), ("w: List<&mut Big>", "for r in w { hit(mut r) }", ["O.rs", "[O.q]"]), ("w: ?&mut Big", "hit(mut w!)", ["O.q", "O.r.to"]),
 ("w: [mut]Big", "hit(mut w[0])", ["O.bs.view_mut()", "O.bs[0..1]"]), ("w: &mut Out", "hit_all(mut w)", ["far"]), ("w: Far", "hit_all(mut w.o)", ["Far{o: far}"]), ("mut w: Far", "hit_all(mut w.o)", ["mut h"]),
 ("w: i64", "", ["change(mut O)", "O.change()", "change_far(far)", "if O.b.n > 0 {\n        hit_all(mut O)\n        0\n    } else { 1 }", "if O.b.n > 0 {\n        P.n = 77\n        P.pad[3] = 77\n        0\n    } else { 1 }", "if O.b.n > 0 { change(mut O) } else { 0 }", "sum(big()) + O.change()"]),
 ("w: Big", "hit_ref(w.to!)", ["O.r", "O.rs[0]"]),
]
PLACES = ["O.b", "O.bs[0]", "O.bs[1]", "O.two[1]", "O.two[i]", "O.in.b", "O.r", "O.rs[0]", "O.m[1]", "O.r.to!", "O.o!"]
# how the value gets there: as it is, as a part, through another function, out of a pattern, as two arguments at once
GETS = [
 ("print(F(P, ARG))", "x: Big", "sum(x)"), ("print(F(P, ARG))", "x: Big", "sum2(x)"), ("match E.Has(1, P) {\n        .Has(k, b) => { print(F(b, ARG)) }\n        else => {}\n    }", "x: Big", "sum(x)"),
 ("let v = P\n    print(F(v, ARG))", "x: Big", "sum(x)"), ("match O.e {\n        .Has(k, b) => { print(F(b, ARG)) }\n        else => {}\n    }", "x: Big", "sum(x)"), ("print(F(O.in, ARG))", "x: In", "sum(x.b)"), ("print(F(O, ARG))", "x: Out", "sum(x.b)"), ("print(F(O.two, ARG))", "x: [2]Big", "sum(x[0])"),
]
# (how it is held, whether another name `far` leads to the same object)
HOLDS = [
 ("fn C() {\n    var o = mk()\n    BODY\n}", "o", "C()", False), ("fn C(mut o: Out) {\n    BODY\n}", "o", "var o = mk()\n    C(mut o)", False), ("fn C(o: &mut Out) {\n    let far = o\n    BODY\n}", "o", "C(new mk())", True),
 ("fn C(mut o: Out, far: &mut Out) {\n    BODY\n}", "o", "let o = new mk()\n    C(mut o, o)", True), ("fn C(mut o: Out, mut p: Out) {\n    BODY\n}", "o", "let o = new mk()\n    C(mut o, mut o)", False), ("fn C(mut os: List<Out>) {\n    BODY\n}", "os[0]", "var os = [mk()]\n    C(mut os)", False),
 ("fn C(o: Out, mut p: Out) {\n    BODY\n}", "o", "var p = mk()\n    C(mk(), mut p)", False), ("fn Out.C(mut self) {\n    BODY\n}", "self", "var o = mk()\n    o.C()", False),
]
# A value with lists in it is often copied for the sake of these; one that leads back to itself always is. So each also without.
def kind(text, lists, back):
    if not lists: text = text.replace("xs: List<i64>", "xs: [2]i64").replace("xs: [1]", "xs: [1, 1]").replace("xs: [77]", "xs: [77, 77]").replace("xs = [77]", "xs = [77, 77]").replace("w: List<i64>", "w: [2]i64")
    return text if back else text.replace(", to: ?&mut Big", "").replace("    r.to = r\n", "")
def program(i, j):
    (get, param, look), (way, does, _), arg, p, (fn, o, call, far) = j
    if "far" in arg and not far: return None
    if arg.startswith("mut h") and not far: return None
    place = p.replace("O", o); c = f"c{i}"
    args = re.sub(r"\bO\b", o, arg.replace("P", place)); body = re.sub(r"\bO\b", o, get.replace("ARG", "\0").replace("P", place)).replace("F(", f"f{i}(").replace("\0", args)
    if arg == "mut h": body = "var h = Far{o: far}\n    " + body
    if "O.two[i]" in p: body = "let i = args().len % 1\n    " + body
    two = "sum2" in look; look = look.replace("sum2", f"g{i}")
    f = f"fn f{i}({param}, {way}) -> i64 {{\n    {does}\n    return {look}\n}}\n"
    if two: f = f"fn f{i}({param}, {way}) -> i64 {{ return g{i}(x, {'mut ' if way.startswith('mut') else ''}w) }}\nfn g{i}({param}, {way}) -> i64 {{\n    {does}\n    return sum(x)\n}}\n"
    return f + fn.replace("C(", c + "(", 1).replace("BODY", body) + "\n", "    " + call.replace("C(", c + "(").replace("\n", "\n    ")
jobs = [(g, w, a, p, h) for g in GETS for w in WAYS for a in w[2] for p in (PLACES if "P" in g[0].replace("print", "") or "P" in a else PLACES[:1]) for h in HOLDS][::every]
def whole(ts): return kind(PRE, *KIND) + "".join(t[0] for _, t in ts) + "fn main() {\n" + "".join(f"    if args().len < 9 {{\n    {t[1]}\n    }}\n" for _, t in ts) + "}\n"
def asks(name, ts, *how):
    f = f"{tmp}/{name}.fang"; open(f, "w").write(whole(ts))
    return subprocess.run([fang, *how, f], capture_output=True, text=True, timeout=300)
def good(part):
    """Those that the compiler takes: some of these calls are mistakes, and refused."""
    r = asks(f"a{part[0][0]}", part, "check")
    if r.returncode == 0: return part
    if len(part) == 1:
        if "internal" in r.stdout + r.stderr or r.returncode not in (0, 1): bad.append((part[0], "check: " + r.stdout + r.stderr))
        return []
    m = len(part) // 2; return good(part[:m]) + good(part[m:])
bad = []
def run(part):
    r = asks(f"r{part[0][0]}", part, "run", mode); said = re.sub("\x1b\\[[0-9;]*m", "", r.stdout).split()
    if r.returncode == 0 and len(said) == len(part):
        for t, s in zip(part, said):
            if s != "1111": bad.append((t, f"{s}, wanted 1111"))
    elif len(part) == 1: bad.append((part[0], f"exit {r.returncode}: {r.stdout}{r.stderr}"[:1500]))
    else: m = len(part) // 2; run(part[:m]); run(part[m:])
ran = refused = 0
for KIND in ((True, True), (False, True), (False, False), (True, False)):
    texts = [(i, (kind(t[0], *KIND), t[1])) for i, j in enumerate(jobs) if (t := program(i, j)) and (KIND[1] or not re.search(r"\bto\b", t[0]))]
    with cf.ThreadPoolExecutor(int(os.environ.get("JOBS", "8"))) as ex:
        fine = [t for p in ex.map(good, [texts[i:i + 8] for i in range(0, len(texts), 8)]) for t in p]
        list(ex.map(run, [fine[i:i + 120] for i in range(0, len(fine), 120)]))
    ran += len(fine); refused += len(texts) - len(fine)
for t, why in bad[:int(os.environ.get("SHOW", "3"))]: print("---", why); print(t[1][0] + "fn main() {\n" + t[1][1] + "\n}")
print(f"{ran} calls that change what they were given, {refused} refused, {len(bad)} wrong"); shutil.rmtree(tmp); sys.exit(1 if bad else 0)
