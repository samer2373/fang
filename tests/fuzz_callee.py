#!/usr/bin/env python3
"""Random programs in which somebody holds a slice of a list while a function further down puts something new into the list in a loop and
takes it out again: the slice still shows it, so the loop must not give its memory back. They must print the same whether memory is given back
never, in every round (and overwritten) or now and then, with both backends. usage: fuzz_callee.py FANG [COUNT] [SEED]"""
import os, random, subprocess, sys, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); count = int(sys.argv[2]) if len(sys.argv) > 2 else 200; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-callee-")
# the elements: how one is written, made new in round `i`, and told from a new one
ELEMS = {
    "str": ('"a{i}"', '"fresh-{i}-made-in-the-loop"', "s.len < 4"),
    "P": ('P{name: "a{i}", n: i}', 'P{name: "fresh-{i}-made-in-the-loop", n: i}', "s.name.len < 4"),
    "List<str>": ('["a{i}"]', '["fresh-{i}-made-in-the-loop", "and-a-second-{i}"]', "s.len < 2"),
}
def program(r):
    T = r.choice(list(ELEMS)); old, fresh, small = ELEMS[T]; N = r.choice((40, 300, 2000)); K = r.randrange(1, 30)
    out = [f"""struct P {{ name: str, n: i64 }}
struct V {{ s: []{T}, n: i64 }}
struct B {{ xs: List<{T}>, n: i64 }}
fn junk(i: i64) -> i64 {{ let s = "jjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjj{{i}}"; return s.len }}
fn mk() -> List<{T}> {{ var ys: List<{T}> = []
    for i in 0..6 {{ ys.push({old}) }}
    return ys }}
fn show(v: []{T}, t: i64) -> str {{ return "{{v}} {{t > 0}}" }}
fn part(v: []{T}) -> []{T} {{ return v[1..] }}"""]
    # how the list is handed on: the type of the parameter, how it is passed, and how the list in it is written
    kinds = {"list": (f"mut xs: List<{T}>", "mut {}", "xs"), "box": ("mut b: B", "mut {}", "b.xs"), "nest": (f"mut ls: List<List<{T}>>", "mut {}", "ls[0]"), "ref": ("r: &mut B", "{}", "r.xs")}
    top = r.choice(list(kinds)); chain = [top]
    for _ in range(r.randrange(0, 3)):
        chain.append("list" if chain[-1] != "list" and r.random() < 0.5 else chain[-1])
    # the last one does it
    kind = chain[-1]; par, _, acc = kinds[kind]
    put = r.choice((f"{acc}[5] = {fresh}", f"{acc}[i % 6] = {fresh}", f"{acc}[5] = {fresh}\n            {acc}[4] = {acc}[5]"))
    drop = r.choice((f"{acc}.truncate(2)", f"let _ = {acc}.pop()", f"let _ = {acc}.remove(5)", f"{acc} = {acc}.filter(|s| {small})", f"{acc} = []", f"{acc}.clear()",
                     f"{acc}[5] = {old.replace('{i}', 'x')}", f"{acc} = mk()", f"let _ = {acc}.remove(0)", f"{acc}.truncate({acc}.len - 1)"))
    when = r.choice((f"i == {K}", f"i % 50 == {K}", f"i >= {K}"))
    body = f"if {when} and {acc}.len > 5 {{\n            {put}\n            {drop}\n        }}\n        t += junk(i)"
    shape = r.randrange(5)
    if shape == 0: out.append(f"fn f{len(chain) - 1}({par}) -> i64 {{ var t = 0\n    var i = 0\n    while i < {N} {{ i += 1\n        {body} }}\n    return t }}")
    elif shape == 1: out.append(f"fn f{len(chain) - 1}({par}) -> i64 {{ return deep({kinds[kind][1].format(acc.split('.')[0].split('[')[0])}, {min(N, 300)}) }}\nfn deep({par}, i: i64) -> i64 {{ if i == 0 {{ return 0 }}\n    var t = 0\n    {body}\n    return t + deep({kinds[kind][1].format(acc.split('.')[0].split('[')[0])}, i - 1) }}")
    elif shape == 2 and kind == "list": out.append(f"fn f{len(chain) - 1}({par}) -> i64 {{ var t = 0\n    var own = xs\n    xs = []\n    for i in 0..{N} {{\n        {body.replace('xs', 'own')} }}\n    xs = own\n    return t }}")
    else: out.append(f"fn f{len(chain) - 1}({par}) -> i64 {{ var t = 0\n    for i in 0..{N} {{\n        {body} }}\n    return t }}")
    # those in between hand it on, as it is or the list inside of it
    for j in range(len(chain) - 2, -1, -1):
        p, _, a = kinds[chain[j]]; nxt = kinds[chain[j + 1]]; root = a.split(".")[0].split("[")[0]
        arg = nxt[1].format(root if chain[j + 1] == chain[j] else a)
        call = f"f{j + 1}({arg})"
        w = r.randrange(4)
        if w == 0: out.append(f"fn f{j}({p}) -> i64 {{ var t = 0\n    for k in 0..3 {{ t += {call} + junk(k) }}\n    return t }}")
        elif w == 1: out.append(f"fn f{j}({p}) -> i64 {{ let before = junk(1)\n    let t = {call}\n    var zs: List<str> = []\n    for q in 0..20 {{ zs.push(\"between-{{q}}-{{t}}\") }}\n    return t + before + zs.len }}")
        else: out.append(f"fn f{j}({p}) -> i64 {{ return {call} + 1 }}")
    # whoever holds the slice
    make = {"list": "var c = mk()", "box": "var c = B{xs: mk()}", "nest": "var c = [mk(), mk()]", "ref": "let c = new B{xs: mk()}"}[top]
    lst = {"list": "c", "box": "c.xs", "nest": "c[0]", "ref": "c.xs"}[top]; S = f"{lst}[0..6]"; call = f"f0({kinds[top][1].format('c')})"
    pad = 'var zs: List<str> = []\n    for q in 0..50 { zs.push("other-text-{q}-{t}") }'
    hold = r.choice((
        f"let w = {S}\n    let t = {call}\n    {pad}\n    RES(show(w, t))",
        f"RES(show({S}, {call}))",
        f"var other = mk()\n    var w = other[0..6]\n    if args().len < 5 {{ w = {S} }}\n    let t = {call}\n    {pad}\n    RES(show(w, t))",
        f"let h = V{{s: {S}, n: 1}}\n    let t = {call}\n    {pad}\n    RES(show(h.s, t))",
        f"let w = part({S})\n    let t = {call}\n    {pad}\n    RES(show(w, t))",
        f"let w = {S}\n    let f = |k: i64| \"{{w[k]}}\"\n    let t = {call}\n    {pad}\n    RES(\"{{f(5)}} {{f(4)}} {{t > 0}}\")",
        f"let ws = [{S}, {S}]\n    let t = {call}\n    {pad}\n    RES(show(ws[1], t))",
        f"let w: ?[]{T} = {S}\n    let t = {call}\n    {pad}\n    if let v = w {{ RES(show(v, t)) }}",
        f"let tw = ({S}, 1)\n    let t = {call}\n    {pad}\n    RES(show(tw.0, t))",
        f"let w = {S}\n    var t = 0\n    for k in 0..2 {{ t += {call} }}\n    {pad}\n    RES(show(w, t))",
        f"let w = {S}\n    let t = if args().len < 5 {{ {call} }} else {{ 0 }}\n    {pad}\n    RES(show(w[2..], t))",
    ))
    where = r.randrange(6)
    if where == 0: out.append(f"fn main() {{\n    var res = [\"\"; 4]\n    for n in 0..4 {{\n    {make}\n    {hold.replace('RES(', 'res[n] = (')}\n    }}\n    print(res)\n}}")
    elif where == 1: out.append(f"fn main() {{\n    var res = [\"\"; 4]\n    par for n in 0..4 {{\n    {make}\n    {hold.replace('RES(', 'res[n] = (')}\n    }}\n    print(res)\n}}")
    elif where == 2: out.append(f"fn holder(n: i64) -> str {{\n    var said = \"\"\n    {make}\n    {hold.replace('RES(', 'said = (')}\n    return said\n}}\nfn main() {{\n    var all: List<str> = []\n    for n in 0..3 {{ all.push(holder(n)) }}\n    print(all)\n}}")
    else: out.append(f"fn main() {{\n    {make}\n    {hold.replace('RES(', 'print(')}\n    print({lst}.len)\n}}")
    return "\n".join(out) + "\n"
def one(k):
    src = program(random.Random(seed * 1000003 + k)); p = f"{tmp}/{k}.fang"; open(p, "w").write(src); outs = []
    for tidy, mode in (("off", "--dev"), ("0", "--dev"), ("0", "--release"), ("5000", "--release" if k % 2 else "--dev"), ("1", "--dev" if k % 2 else "--release")):
        env = {**os.environ, "FANG_TIDY": tidy, "FANG_MEMORY": "200"}; x = f"{tmp}/{k}x"
        b = subprocess.run([fang, "build", mode, "--quiet", p, "-o", x], capture_output=True, text=True, errors="replace", env=env, timeout=120)
        if b.returncode: return ("refused" if tidy == "off" else "bad"), b.stdout + b.stderr, src
        try: q = subprocess.run(["prlimit", "--as=8000000000", x] if shutil.which("prlimit") else [x], capture_output=True, text=True, errors="replace", env=env, timeout=30)
        except subprocess.TimeoutExpired: return ("refused" if tidy == "off" else "bad"), f"{tidy} {mode}: too slow", src
        if tidy == "off" and "out of memory" in q.stderr: return "refused", "needs too much memory", src
        outs.append((q.returncode, q.stdout, q.stderr if q.returncode not in (0, 101) else ""))
        if outs[-1] != outs[0]: return "bad", f"{tidy} {mode}: exit {q.returncode}\n{q.stderr[:600]}\n--- wanted\n{outs[0][1][-600:]}\n--- got\n{q.stdout[-600:]}", src
    return ("ok" if outs[0][0] == 0 else "trapped"), "", src
bad = refused = trapped = 0; why = {}
with ThreadPoolExecutor(int(os.environ.get("FUZZ_JOBS", "3"))) as ex:
    for k, (s, m, src) in zip(range(count), ex.map(one, range(count))):
        if s == "refused":
            refused += 1; e = next((l for l in m.split("\n") if "error" in l), m[:80]); why[e[:110]] = why.get(e[:110], 0) + 1
        elif s == "trapped": trapped += 1
        elif s == "bad":
            bad += 1
            if bad <= 3: open(f"{tmp}/../fang-callee-bad{k}.fang", "w").write(src); print(f"### {seed}/{k} (kept as {tempfile.gettempdir()}/fang-callee-bad{k}.fang)\n{m}")
shutil.rmtree(tmp, ignore_errors=True)
if count >= 50 and (refused + trapped) * 2 > count:
    bad += 1; print(f"too many programs are refused ({refused}) or stop with a trap ({trapped}): the generator does not fit the language any more")
if bad or "-v" in sys.argv:
    for e, n in sorted(why.items(), key=lambda x: -x[1])[:12]: print(n, e)
print(f"{count - refused - bad} of {count - refused} programs show the same through a slice that was held, {refused} refused, {trapped} of them stop with a trap")
sys.exit(1 if bad else 0)
