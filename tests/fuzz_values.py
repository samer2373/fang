#!/usr/bin/env python3
"""Random programs that copy, share, nest, pass and change lists, maps, structs and optionals.
Python (with deep copies) works out what every value must be; both backends must agree with it.
usage: fuzz_values.py FANG COUNT [SEED] [scratch]
With `scratch`, blocks give their memory back and it is overwritten; programs the compiler refuses are skipped."""
import random, subprocess, sys, os, tempfile, copy, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1; scratch = "scratch" in sys.argv
tmp = tempfile.mkdtemp(prefix="fang-fuzzv-")
HEAD = """struct Box { n: i64, xs: List<i64>, names: List<str> }
struct Deep { a: Box, bs: List<Box>, m: Map<str, List<i64>>, o: ?List<i64> }
enum Tag { Many(List<i64>), One(i64), Boxed(Box) }
fn grow(mut l: List<i64>, x: i64) { l.push(x) }
fn grow_box(mut b: Box, x: i64) { b.xs.push(x); b.n += 1; b.names.push("g{x}") }
fn same<T>(x: T) -> T { return x }
fn plus(l: List<i64>, x: i64) -> List<i64> { var r = l; r.push(x); return r }
fn both(a: List<i64>, mut b: List<i64>) -> i64 { b.push(7); if b.len > 1 { b[0] = 99 }; var s = 0; for x in a { s = s *% 31 +% x }; return s }
fn late(a: List<i64>, k: i64, b: List<i64>) -> i64 { var s = k; for x in a { s = s *% 31 +% x }; for x in b { s = s *% 31 +% x }; return s }
fn bump(mut l: List<i64>, x: i64) -> i64 { l.push(x); l[0] += 5; return x }
fn late_box(b: Box, k: i64) -> i64 { return b.xs.len * 100 + b.names.len * 10 + k }
fn bump_box(mut b: Box, x: i64) -> i64 { grow_box(mut b, x); b.xs[0] = x; return x }
fn mk(x: i64) -> Box { var b = Box{n: x}; for i in 0..x & 3 { b.xs.push(i * x) }; b.names.push("m{x}"); return b }
fn pick(d: Deep, k: str) -> List<i64> { if let l = d.m.get(k) { return l }; return d.a.xs }
fn lst(a: []i64) -> List<i64> { var r = List<i64>{}; for x in a { r.push(x) }; return r }
fn first(l: []Box) -> ?Box { for b in l { return b }; return none }
"""
def box(n, xs, names): return {"n": n, "xs": xs, "names": names}
def mk(x): return box(x, [i * x for i in range(x & 3)], [f"m{x}"])
W = lambda v: (v + 2**63) % 2**64 - 2**63
def hsh(l):
    s = 0
    for x in l: s = W(s * 31 + x)
    return s
ZERO = {"L": lambda: [], "B": lambda: box(0, [], []), "D": lambda: {"a": box(0, [], []), "bs": [], "m": {}, "o": None}, "LL": lambda: [], "LB": lambda: [], "M": lambda: {}, "MB": lambda: {}, "T": lambda: ("One", 0), "OL": lambda: None}
TY = {"L": "List<i64>", "B": "Box", "D": "Deep", "LL": "List<List<i64>>", "LB": "List<Box>", "M": "Map<str, List<i64>>", "MB": "Map<i64, Box>", "T": "Tag", "OL": "?List<i64>"}
INIT = {"L": "List<i64>{}", "B": "Box{}", "D": "Deep{}", "LL": "List<List<i64>>{}", "LB": "List<Box>{}", "M": "Map<str, List<i64>>{}", "MB": "Map<i64, Box>{}", "T": "Tag.One(0)", "OL": "none"}
cp = copy.deepcopy
def drop(m, k):   # the last entry takes the place of the removed one
    if k in m:
        ks = list(m); last = ks[-1]; items = [(last, m[last]) if x == k else (x, m[x]) for x in ks[:-1]] if last != k else [(x, m[x]) for x in ks[:-1]]
        m.clear(); m.update(items)
class G:
    def __init__(g, seed): g.r = random.Random(seed); g.v = []; g.out = []; g.n = 0; g.exp = []; g.ind = "    "
    def w(g, s): g.out.append(g.ind + s)
    def var(g, ty, mut=False):
        c = [x for x in g.v if x[1] == ty and (x[2] or not mut)]
        return g.r.choice(c) if c else None
    # a place of type `ty`: (text, value, holder is mutable) reached through variables, fields, elements and maps
    def place(g, ty, mut=False):
        out = []
        for name, t, m, h in g.v:
            if mut and not m: continue
            v = h[0]
            if t == ty: out += [(name, h, 0)] * 3
            if t == "B" and ty == "L": out.append((f"{name}.xs", v, "xs"))
            if t == "D":
                if ty == "L": out.append((f"{name}.a.xs", v["a"], "xs"))
                if ty == "B":
                    out.append((f"{name}.a", v, "a"))
                    if v["bs"]: i = g.r.randrange(len(v["bs"])); out.append((f"{name}.bs[{i}]", v["bs"], i))
                if ty == "LB": out.append((f"{name}.bs", v, "bs"))
                if ty == "M": out.append((f"{name}.m", v, "m"))
                if ty == "OL": out.append((f"{name}.o", v, "o"))
            if t == "LL" and ty == "L" and v: i = g.r.randrange(len(v)); out.append((f"{name}[{i}]", v, i))
            if t in ("M", "MB", "D"):
                at, m2 = (f"{name}.m", v["m"]) if t == "D" else (name, v)
                if m2:
                    k = g.r.choice(list(m2)); at = f'{at}["{k}"]' if t != "MB" else f"{at}[{k}]"
                    if ty == ("B" if t == "MB" else "L"): out.append((at, m2, k))
                    if t == "MB" and ty == "L": out.append((f"{at}.xs", m2[k], "xs"))
            if t == "LB" and v:
                i = g.r.randrange(len(v))
                if ty == "B": out.append((f"{name}[{i}]", v, i))
                if ty == "L": out.append((f"{name}[{i}].xs", v[i], "xs"))
        return g.r.choice(out) if out else None
    # an expression of type `ty` with its value (a fresh deep copy)
    def ex(g, ty, d=2):
        r = g.r; k = r.random(); p = g.place(ty)
        if p and k < .55: return p[0], cp(p[1][p[2]])
        if d and k < .62:
            e, v = g.ex(ty, d - 1); return f"same({e})", v
        if d and k < .66:
            c = r.random() < .5; a, av = g.ex(ty, d - 1); b, bv = g.ex(ty, d - 1); return f"(if one == {1 if c else 2} {{ {a} }} else {{ {b} }})", av if c else bv
        x = r.randint(0, 9)
        if ty == "L":
            if k < .75 and d: e, v = g.ex("L", d - 1); return f"plus({e}, {x})", v + [x]
            if k < .80 and d: e, v = g.ex("OL", d - 1); f, w = g.ex("L", d - 1); return f"({e} ?? {f})", v if v is not None else w
            if k < .85 and d: e, v = g.ex("M", d - 1); return f'({e}.get("k{x % 3}") ?? List<i64>{{}})', v.get(f"k{x % 3}", [])
            if k < .90 and d: e, v = g.ex("D", d - 1); return f'pick({e}, "k{x % 3}")', v["m"].get(f"k{x % 3}", v["a"]["xs"])
            q = [r.randint(0, 9) for _ in range(r.randint(1, 3))]; return f"lst([{', '.join(map(str, q))}])", q
        if ty == "B":
            if k < .80 and d: e, v = g.ex("L", d - 1); return f"Box{{n: {x}, xs: {e}}}", box(x, v, [])
            if k < .85 and d: e, v = g.ex("LB", d - 1); return f"(first({e}) ?? mk({x}))", v[0] if v else mk(x)
            return f"mk({x})", mk(x)
        if ty == "D" and d: a, av = g.ex("B", d - 1); b, bv = g.ex("LB", d - 1); o, ov = g.ex("OL", d - 1); return f"Deep{{a: {a}, bs: {b}, o: {o}}}", {"a": av, "bs": bv, "m": {}, "o": ov}
        if ty == "OL" and d: e, v = g.ex("L", d - 1); return f"opt({e})", v
        if ty == "T" and d:
            if k < .8: e, v = g.ex("L", d - 1); return f"Tag.Many({e})", ("Many", v)
            if k < .95: e, v = g.ex("B", d - 1); return f"Tag.Boxed({e})", ("Boxed", v)
            return f"Tag.One({x})", ("One", x)
        if p: return p[0], cp(p[1][p[2]])
        return INIT[ty] if ty != "OL" else "nothing()", ZERO[ty]()
    def st(g, d=2):
        r = g.r; k = r.random(); x = r.randint(0, 9)
        if r.random() < .12: return g.hand_over()
        if r.random() < .08: return g.into_itself()
        if r.random() < .1: return g.filtered()
        if r.random() < .08: return g.taken_out()
        if k < .22:
            ty = r.choice(list(TY)); e, v = g.ex(ty); m = r.random() < .6; g.n += 1
            g.w(f"{'var' if m else 'let'} v{g.n}: {TY[ty]} = {e}"); g.v.append((f"v{g.n}", ty, m, [v])); return
        if k < .36:
            ty = r.choice(list(TY)); p = g.place(ty, True)
            if p: e, v = g.ex(ty); g.w(f"{p[0]} = {e}"); p[1][p[2]] = v
            return
        if k < .58:
            p = g.place("L", True)
            if not p: return
            l = p[1][p[2]]; q = r.random()
            if q < .4: g.w(f"{p[0]}.push({x})"); l.append(x)
            elif q < .55 and l: g.w(f"{p[0]}.pop()"); l.pop()
            elif q < .7 and l: i = r.randrange(len(l)); g.w(f"{p[0]}[{i}] = {x}"); l[i] = x
            elif q < .8: g.w(f"grow(mut {p[0]}, {x})"); l.append(x)
            elif q < .86: g.w(f"{p[0]}.clear()"); l.clear()
            elif q < .93: i = r.randint(0, len(l)); g.w(f"{p[0]}.insert({i}, {x})"); l.insert(i, x)
            elif q < .97:
                # a later argument changes what an earlier one may look at
                e, v = g.ex("L", 1); k = x if r.random() < .5 else None; call = f"late({e}, bump(mut {p[0]}, {x}), {p[0]})"
                g.w(f"acc = acc *% 7 +% {call}"); l.append(x); l[0] += 5; s = x
                for y in v + l: s = W(s * 31 + y)
                g.acc = W(g.acc * 7 + s)
            else:
                e, v = g.ex("L", 1); g.w(f"acc = acc *% 7 +% both({e}, mut {p[0]})"); l.append(7)
                if len(l) > 1: l[0] = 99
                g.acc = W(g.acc * 7 + hsh(v))
            return
        if k < .66:
            p = g.place("B", True)
            if p and r.random() < .4:
                e, v = g.ex("B", 1); b = p[1][p[2]]; g.w(f"acc = acc *% 7 +% late_box({e}, bump_box(mut {p[0]}, {x}))")
                g.acc = W(g.acc * 7 + len(v["xs"]) * 100 + len(v["names"]) * 10 + x); b["xs"].append(x); b["n"] += 1; b["names"].append(f"g{x}"); b["xs"][0] = x
            elif p: b = p[1][p[2]]; g.w(f"grow_box(mut {p[0]}, {x})"); b["xs"].append(x); b["n"] += 1; b["names"].append(f"g{x}")
            return
        if k < .74:
            ty = r.choice(["LL", "LB"]); p = g.place(ty, True)
            if p: e, v = g.ex(ty[1]); g.w(f"{p[0]}.push({e})"); p[1][p[2]].append(v)
            return
        if k < .82:
            ty = r.choice(["M", "MB"]); p = g.place(ty, True)
            if p:
                key, kv = (f'"k{x % 3}"', f"k{x % 3}") if ty == "M" else (str(x % 4), x % 4); m = p[1][p[2]]
                q = r.random()
                if q < .15: g.w(f"{p[0]}.remove({key})"); drop(m, kv)
                elif q < .5:       # with something to begin with
                    e, v = g.ex("L" if ty == "M" else "B", 1)
                    if q < .4: g.w(f"{p[0]}[{key}, {e}]{'' if ty == 'M' else '.xs'}.push({x})"); m.setdefault(kv, v); (m[kv] if ty == "M" else m[kv]["xs"]).append(x)
                    else: m.setdefault(kv, v); f, w = g.ex("L", 1); g.w(f"{p[0]}[{key}, {e}]{'' if ty == 'M' else '.xs'}.append({f})"); (m[kv] if ty == "M" else m[kv]["xs"]).extend(w)
                elif q < .75: e, v = g.ex("L" if ty == "M" else "B"); g.w(f"{p[0]}[{key}] = {e}"); m[kv] = v
                else: e, v = g.ex("L" if ty == "M" else "B"); g.w(f"{p[0]}.set({key}, {e})"); m[kv] = v
            return
        if k < .86:
            p = g.place("T")
            q = g.place("L", True)
            if p and q:
                t, v = p[1][p[2]]; v = cp(v)
                g.w(f"match {p[0]} {{ .Many(l) => {{ {q[0]} = l; {q[0]}.push({x}) }}, .One(i) => {{ {q[0]}.push(i) }}, .Boxed(b) => {{ {q[0]} = b.xs }} }}")
                if t == "Many": q[1][q[2]] = v + [x]
                elif t == "One": q[1][q[2]].append(v)
                else: q[1][q[2]] = v["xs"]
            return
        if k < .90:
            p = g.place("OL"); q = g.place("L", True)
            if p and q:
                v = cp(p[1][p[2]]); g.w(f"if let l = {p[0]} {{ {q[0]}.push({x}); {q[0]} = l }}")
                if v is not None: q[1][q[2]] = v
            return
        if k < .94:
            p = g.place(r.choice(["LL"])); q = g.place("L", True)
            if p and q and p[1][p[2]] and not (q[0].startswith(p[0]) or p[0].startswith(q[0].split("[")[0].split(".")[0])):
                g.w(f"for l in {p[0]} {{ {q[0]} = l; {q[0]}.push({x}) }}"); q[1][q[2]] = cp(p[1][p[2]][-1]) + [x]
            return
        if d:
            base = len(g.v); old = g.ind; g.w("scratch {" if scratch and r.random() < .7 else "if one == 1 {"); g.ind += "    "
            for _ in range(r.randint(1, 5)): g.st(d - 1)
            g.show(base); g.v = g.v[:base]; g.ind = old; g.w("}")
    # a value goes somewhere and its place gets a new one at once, which the compiler may do without a copy
    def hand_over(g):
        r = g.r; ty = r.choice(["L", "L", "B", "D", "LL", "LB", "M", "OL"]); p = g.place(ty, True)
        if not p or "[" in p[0] and r.random() < .5: return
        v = p[1][p[2]]; k = r.random(); fresh = (INIT[ty] if ty != "OL" else "nothing()", ZERO[ty]())
        if k < .35:
            g.n += 1; name = f"v{g.n}"; m = r.random() < .6; g.w(f"{'var' if m else 'let'} {name}: {TY[ty]} = {p[0]}"); h = [cp(v)]
            if r.random() < .2 and p[0].isalnum(): g.st(0)      # (which may replace what a longer place leads through)
            if g.place_value(p) is not None or ty == "OL": e = g.ex(ty, 0) if r.random() < .2 else fresh; g.w(f"{p[0]} = {e[0]}"); p[1][p[2]] = e[1]
            g.v.append((name, ty, m, h)); return
        if k < .5 and ty == "B":
            q = g.place("MB", True)
            if q and q[0].split(".")[0].split("[")[0] != p[0].split(".")[0].split("[")[0]:
                g.w(f"{q[0]}[{p[0]}.n] = {p[0]}"); q[1][q[2]][v["n"]] = v; g.w(f"{p[0]} = {fresh[0]}"); p[1][p[2]] = fresh[1]
            return
        if k < .7 and ty in "LB":
            q = g.place("L" + ty, True)
            if q and q[0].split(".")[0].split("[")[0] != p[0].split(".")[0].split("[")[0]:
                g.w(f"{q[0]}.push({p[0]})"); q[1][q[2]].append(v); g.w(f"{p[0]} = {fresh[0]}"); p[1][p[2]] = fresh[1]
            return
        q = g.place(ty, True)
        if q and q[0].split(".")[0].split("[")[0] != p[0].split(".")[0].split("[")[0]:
            g.n += 1; g.w(f"let t{g.n} = {p[0]}"); g.w(f"{p[0]} = {q[0]}"); g.w(f"{q[0]} = t{g.n}"); p[1][p[2]], q[1][q[2]] = q[1][q[2]], v
    # `b = Box{n: b.n + 1, xs: b.xs, names: b.names}`: a variable, or parts of it, go into its own new value
    def into_itself(g):
        r = g.r; own = [v for v in g.v if v[2] and v[1] in ("B", "D", "LL", "LB", "L")]
        if not own: return
        name, ty, _, h = r.choice(own); v = h[0]; x = r.randint(0, 9)
        def of(t, d=1):       # something of type t, most often from in there
            k = r.random()
            if k < .75:
                c = {("B", "L"): [("xs", lambda: v["xs"])], ("D", "B"): [("a", lambda: v["a"])] + [("bs[0]", lambda: v["bs"][0])] * (len(v["bs"]) > 0 if ty == "D" else 0), ("D", "LB"): [("bs", lambda: v["bs"])], ("D", "OL"): [("o", lambda: v["o"])], ("D", "L"): [("a.xs", lambda: v["a"]["xs"])]}.get((ty, t), [])
                if c: e, f = r.choice(c); return f"{name}.{e}", cp(f())
                if ty == "L" + t and v: i = r.randrange(len(v)); return f"{name}[{i}]", cp(v[i])
                if ty == t: return name, cp(v)
            return g.ex(t, d)
        if ty == "B": e, xs = of("L"); g.w(f"{name} = Box{{n: {name}.n + 1, xs: {e}, names: {name}.names}}"); new = {**cp(v), "n": v["n"] + 1, "xs": xs}
        elif ty == "D": a, av = of("B"); b, bv = of("LB"); o, ov = of("OL"); g.w(f"{name} = Deep{{a: {a}, bs: {b}, o: {o}, m: {name}.m}}"); new = {"a": av, "bs": bv, "m": cp(v["m"]), "o": ov}
        elif ty == "L": e, xs = of("L"); f, ys = of("L"); g.w(f"{name} = {r.choice(['Box{n: 1, xs: ' + e + '}.xs', '[' + e + ', ' + f + '][0]'])}"); new = xs
        else: q = [of(ty[1]) for _ in range(r.randint(1, 3))]; g.w(f"{name} = [{', '.join(e for e, _ in q)}]"); new = [w for _, w in q]
        h[0] = new
        if ty == "B" and r.random() < .5: g.w(f"{name}.xs.push({x})"); new["xs"].append(x)
    # `xs = xs.filter(..)` works in the list itself if nobody else looks at it, `let ys = xs.filter(..)` takes over what stays if `xs` is not needed again
    def filtered(g):
        r = g.r; ty = r.choice(["L", "LL", "LB"]); p = g.place(ty, True)
        if not p: return
        v = p[1][p[2]]; k = r.randint(0, 2)
        how, f = {"L": [(f"x % 3 != {k}", lambda x: (abs(x) % 3) * (1 if x >= 0 else -1) != k), (f"x + {p[0]}.len > {k}", lambda x: x + len(v) > k)], "LL": [(f"x.len != {k}", lambda x: len(x) != k), (f"x.len < {p[0]}.len + {k}", lambda x: len(x) < len(v) + k)],
            "LB": [(f"x.xs.len > {k}", lambda x: len(x["xs"]) > k), (f"x.n % 2 == {k % 2}", lambda x: x["n"] % 2 == k % 2 if x["n"] >= 0 else -(-x["n"] % 2) == k % 2)]}[ty][r.randint(0, 1)]
        new = [cp(x) for x in v if f(x)]
        if r.random() < .25: g.n += 1; g.w(f"var v{g.n} = {p[0]}.filter(|x| {how})"); g.v.append((f"v{g.n}", ty, True, [new])); return
        g.w(f"{p[0]} = {p[0]}.filter(|x| {how})"); p[1][p[2]] = new
    # `let .Many(l) = t else { return }` looks at what is in there, until one of the two changes
    def taken_out(g):
        r = g.r; p = g.place("T")
        if not p or p[1][p[2]][0] == "One":
            e, v = g.ex(*(("L", 1) if r.random() < .7 else ("B", 1))); how = "Many" if isinstance(v, list) else "Boxed"; g.n += 1
            g.w(f"var v{g.n}: Tag = Tag.{how}({e})"); g.v.append((f"v{g.n}", "T", True, [(how, v)])); p = g.v[-1]; p = (p[0], p[3], 0)
        how, v = p[1][p[2]]; g.n += 1; m = r.random() < .3; word = "var" if m else "let"; e = p[0] if r.random() < .9 else f"same({p[0]})"
        if r.random() < .6: g.w(f"{word} .{how}(v{g.n}) = {e} else {{ return }}")
        else: g.w(f"{word} v{g.n} = match {e} {{ .{how}(l) => l, else => {{ return }} }}")
        g.v.append((f"v{g.n}", "L" if how == "Many" else "B", m, [cp(v)]))
        if r.random() < .5 and any(w[0] == p[0] and w[2] for w in g.v): how2, x = ("One", r.randint(0, 9)); g.w(f"{p[0]} = Tag.One({x})"); p[1][p[2]] = (how2, x)
    def place_value(g, p):
        try: return p[1][p[2]]
        except (KeyError, IndexError): return None
    def show(g, base=0):
        for name, ty, m, h in g.v[base:]: g.w(f"show_{ty}({name})"); g.exp.append(js(ty, h[0]))
    def program(g):
        g.acc = 0; g.w("let one = args().len - args().len + 1"); g.w("var acc = 0")
        for i in range(g.r.randint(8, 40)):
            g.st()
            if g.r.random() < .08: g.show()
        # half of the programs do not look at everything in the end, so that other lines are the last to use a variable
        if g.r.random() < .5: g.v = [v for v in g.v if g.r.random() < .4]; g.r.shuffle(g.v)
        g.show(); g.w("print(acc)"); g.exp.append(str(g.acc))
        shows = "".join(f"fn show_{t}(x: {n}) {{ print(to_json(x)) }}\n" for t, n in TY.items() if t not in ("T", "MB"))
        shows += 'fn show_MB(x: Map<i64, Box>) { for k, v in x { write("{k}={to_json(v)} ") }; print("") }\nfn show_T(x: Tag) { match x { .Many(l) => print("Many {to_json(l)}"), .One(i) => print("One {i}"), .Boxed(b) => print("Boxed {to_json(b)}") } }\n'
        return 'use "std/json"\n' + HEAD + "fn opt(l: List<i64>) -> ?List<i64> { return l }\nfn nothing() -> ?List<i64> { return none }\n" + shows + "fn main() {\n" + "\n".join(g.out) + "\n}\n", "\n".join(g.exp) + "\n"
import json
def js(ty, v):
    d = lambda x: json.dumps(x, separators=(",", ":"))
    if ty == "MB": return "".join(f"{k}={d(x)} " for k, x in v.items())
    if ty == "T": return f"{v[0]} {d(v[1])}"
    return d(v)
def one(seed):
    src, want = G(seed).program(); src = src.replace("; ", "\n"); p = f"{tmp}/{seed}"; open(p + ".fang", "w").write(src)
    for mode in ["--release"] if scratch else ["--dev", "--release"] if seed % 12 == 0 else ["--dev"]:
        if scratch:
            r = subprocess.run([fang, "check", p + ".fang"], capture_output=True, text=True, timeout=60)
            if "scratch-escape" in r.stdout + r.stderr: os.unlink(p + ".fang"); return "refused"
        r = subprocess.run([fang, "build", mode, p + ".fang", "-o", p], capture_output=True, text=True, timeout=60, env=ENV)
        if r.returncode: return seed, mode, "does not compile", r.stdout + r.stderr
        r = subprocess.run([p], capture_output=True, text=True, timeout=20)
        if r.stdout != want:
            a, b = r.stdout.split("\n"), want.split("\n"); i = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
            return seed, mode, "wrong", f"print #{i}\n got {a[i:i+1]}\nwant {b[i:i+1]}\n{r.stderr[-300:]}"
    os.unlink(p); os.unlink(p + ".fang")
ENV = dict(os.environ)
if scratch:
    cc = f"{tmp}/cc.sh"; open(cc, "w").write('#!/bin/sh\nfor a in "$@"; do shift; [ "$a" = -O3 ] && a=-O1; set -- "$@" "$a"; done\nexec clang -DFANG_POISON "$@"\n'); os.chmod(cc, 0o755); ENV["FANG_CC"] = cc
bad = refused = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for r in ex.map(one, range(seed0, seed0 + count)):
        if r == "refused": refused += 1
        elif r:
            bad += 1
            if bad <= 4: print(f"--- seed {r[0]} {r[1]}: {r[2]} ({tmp}/{r[0]}.fang)\n{r[3][:900]}")
print(f"{count - bad - refused} of {count - refused} random value programs right" + (f", {refused} refused" if scratch else "")); sys.exit(bad > 0)
