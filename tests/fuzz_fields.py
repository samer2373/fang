#!/usr/bin/env python3
"""Random functions that get a value together with `mut` parts of it, and lists of one's own next to a `&mut` that holds lists too (src/apart.fang).
Python, which copies everything that is handed over, works out what every line must be; both backends must agree.
usage: fuzz_fields.py FANG PROGRAMS [SEED]"""
import random, subprocess, sys, os, tempfile, copy, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
tmp = tempfile.mkdtemp(prefix="fang-fuzzf-")
HEAD = """struct In { c: List<i64>, k: i64 }
struct Vm { a: List<i64>, b: List<i64>, n: i64, inn: In }
struct Db { a: List<i64>, rows: List<List<i64>> }
"""
LISTS = ["self.a", "self.b", "self.inn.c", "w", "db.a", "db.rows[0]", "db.rows[1]"]
class One:
    def __init__(s, seed): s.r = random.Random(seed); s.fns = []
    # a function: the kind of its `mut` parameter (l list, i In, n number), what it does, what it gives back
    def make(s, j):
        r = s.r; kind = r.choice("lllin"); own = ["x"] if kind == "l" else ["x.c"] if kind == "i" else []; body = []; vs = []
        for _ in range(r.randrange(1, 7)):
            z = r.random(); some = LISTS + own + vs
            if z < .3 and own: body.append((r.choice(["push", "push", "first", "clear"]), own[0], r.randrange(100)))
            elif z < .35 and kind == "n": body.append(("num", r.randrange(9)))
            elif z < .45: body.append((r.choice(["push", "first"]), r.choice(["db.a", "db.rows[0]", "db.rows[1]"]), r.randrange(100)))
            elif z < .65: body.append(("show", r.choice(some)))
            elif z < .7: body.append(("whole", r.choice(["self", "self.inn"])))
            elif z < .8: v = f"v{len(vs)}"; body.append(("let", v, r.choice(some))); vs.append(v)
            elif z < .85 and vs: body.append(("push", r.choice(vs), r.randrange(100)))
            elif s.fns:
                k = r.randrange(len(s.fns)); g = s.fns[k][0]
                m = {"l": own + vs, "i": ["x"] if kind == "i" else [], "n": ["x"] if kind == "n" else []}[g]
                if m: v = f"v{len(vs)}"; body.append(("call", v, "self", k, r.choice(some), r.choice(m))); vs.append(v)
        s.fns.append((kind, body, r.choice(LISTS + own + vs)))
    def main(s):
        r = s.r; body = []; vs = []
        for _ in range(r.randrange(4, 12)):
            z = r.random(); some = ["vm.a", "vm.b", "vm.inn.c", "db.a", "db.rows[0]", "w0"] + vs
            if z < .7:
                k = r.randrange(len(s.fns)); v = f"v{len(vs)}"
                body.append(("call", v, "vm", k, r.choice(some), r.choice({"l": ["vm.a", "vm.b", "vm.inn.c", "w0"], "i": ["vm.inn"], "n": ["vm.n", "vm.inn.k"]}[s.fns[k][0]]))); vs.append(v)
            elif z < .85: body.append(("push", r.choice(some), r.randrange(100)))
            else: body.append(("show", r.choice(some)))
        body += [("whole", "vm"), ("whole", "vm.inn")] + [("show", v) for v in vs + ["db.a", "db.rows[0]", "w0"]]
        return body
    def text(s, body, pad):
        o = []
        for b in body:
            k = b[0]
            if k == "push": o.append(f"{b[1]}.push({b[2]})")
            elif k == "first": o.append(f"if {b[1]}.len > 0 {{ {b[1]}[0] = {b[2]} }}")
            elif k == "clear": o.append(f"if {b[1]}.len > 5 {{ {b[1]}.clear() }}")
            elif k == "num": o.append(f"x += {b[1]}")
            elif k == "show": o.append(f'print("{b[1]} {{{b[1]}}}")')
            elif k == "whole": o.append(f'print("{{{b[1]}}}")')
            elif k == "let": o.append(f"var {b[1]} = {b[2]}")
            elif k == "call": o.append(f"var {b[1]} = {b[2]}.f{b[3]}(db, {b[4]}, mut {b[5]})")
        return "".join(f"    {x}\n" for x in o)
    def program(s, main):
        o = HEAD
        for j, (kind, body, ret) in enumerate(s.fns): o += f"fn Vm.f{j}(self, db: &mut Db, w: List<i64>, mut x: { {'l': 'List<i64>', 'i': 'In', 'n': 'i64'}[kind]}) -> List<i64> {{\n{s.text(body, 1)}    return {ret}\n}}\n"
        return o + "fn main() {\n    var vm = Vm{a: [1, 2], b: [3], n: 4, inn: In{c: [5, 6], k: 7}}\n    let db = new Db{a: [8, 9], rows: [[10], [11, 12]]}\n    var w0 = [13, 14]\n" + s.text(main, 1) + "}\n"
    # ---- the same in Python. A place is (holder, key).
    def place(s, env, p):
        parts = p.replace("[", ".").replace("]", "").split("."); h, k = env, parts[0]
        for q in parts[1:]: h = h[k]; k = int(q) if q.isdigit() else q
        return h, k
    def run(s, body, env, out):
        def get(p): h, k = s.place(env, p); return h[k]
        def show(v): return "[" + ", ".join(map(show, v)) + "]" if isinstance(v, list) else str(v)
        def whole(v): return ("Vm{a: %s, b: %s, n: %s, inn: %s}" % (show(v["a"]), show(v["b"]), v["n"], whole(v["inn"]))) if "a" in v else "In{c: %s, k: %s}" % (show(v["c"]), v["k"])
        for b in body:
            k = b[0]
            if k == "push": get(b[1]).append(b[2])
            elif k == "first":
                if get(b[1]): get(b[1])[0] = b[2]
            elif k == "clear":
                if len(get(b[1])) > 5: get(b[1]).clear()
            elif k == "num": env["x"] += b[1]
            elif k == "show": out.append(f"{b[1]} {show(get(b[1]))}")
            elif k == "whole": out.append(whole(get(b[1])))
            elif k == "let": env[b[1]] = copy.deepcopy(get(b[2]))
            elif k == "call":
                kind, inner, ret = s.fns[b[3]]; h, key = s.place(env, b[5])
                e = {"self": copy.deepcopy(get(b[2])), "db": env["db"], "w": copy.deepcopy(get(b[4])), "x": h[key]}
                s.run(inner, e, out); h[key] = e["x"]; hh, kk = s.place(e, ret); env[b[1]] = copy.deepcopy(hh[kk])
def one(seed):
    p = One(seed)
    for j in range(p.r.randrange(2, 6)): p.make(j)
    main = p.main(); src = f"{tmp}/p{seed}.fang"; open(src, "w").write(p.program(main)); out = []
    p.run(main, {"vm": {"a": [1, 2], "b": [3], "n": 4, "inn": {"c": [5, 6], "k": 7}}, "db": {"a": [8, 9], "rows": [[10], [11, 12]]}, "w0": [13, 14]}, out)
    for mode in ["--dev"] + (["--release"] if seed % 4 == 0 else []):
        x = f"{tmp}/p{seed}{mode}"; r = subprocess.run([fang, "build", "--quiet", mode, src, "-o", x], capture_output=True, text=True)
        if r.returncode: return ("refused", f"{src}: {r.stderr[:600]}")
        r = subprocess.run([x], capture_output=True, text=True, timeout=20); os.unlink(x)
        if r.stdout.splitlines() != out:
            d = next((i for i, (a, b) in enumerate(zip(r.stdout.splitlines() + ["(end)"], out + ["(end)"])) if a != b), "?")
            return ("WRONG", f"{src} {mode} line {d}: {(r.stdout.splitlines() + ['-'] * 999)[d]} instead of {(out + ['-'])[d]} {r.stderr[:200]}")
    os.unlink(src); return ("ok", len(out))
with cf.ThreadPoolExecutor(min(8, os.cpu_count())) as ex: res = list(ex.map(one, range(seed0 * 100000, seed0 * 100000 + count)))
bad = [r for r in res if r[0] != "ok"]
for r in bad[:5]: print(*r)
print(f"{count - len(bad)} of {count} programs right, {sum(r[1] for r in res if r[0] == 'ok')} lines compared"); sys.exit(bool(bad))
