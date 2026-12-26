"""Third set: eight larger programs. Fixed before any model saw them. Used by tasks.py with SET=3."""
import re, random
R = random.Random(20261226)

# ---- a JSON tool ----
def jq(inp):
    import json
    ls = inp.split("\n"); doc = json.loads(ls[0]); out = []
    def show(v):
        if isinstance(v, dict): return "{" + ",".join(f"{q(k)}:{show(v[k])}" for k in sorted(v)) + "}"
        if isinstance(v, list): return "[" + ",".join(map(show, v)) + "]"
        if isinstance(v, str): return q(v)
        return {True: "true", False: "false", None: "null"}[v] if v is None or isinstance(v, bool) else str(v)
    def q(s): return '"' + "".join({'"': '\\"', "\\": "\\\\", "\n": "\\n", "\t": "\\t"}.get(c, c) for c in s) + '"'
    for l in ls[1:]:
        if not l: continue
        cmd, _, path = l.partition(" "); v = doc; ok = True
        for k, i in re.findall(r"\.([A-Za-z_]+)|\[(-?\d+)\]", path):
            if k: ok = isinstance(v, dict) and k in v; v = v[k] if ok else None
            else: i = int(i); ok = isinstance(v, list) and -len(v) <= i < len(v); v = v[i] if ok else None
            if not ok: break
        if not ok: out.append("missing")
        elif cmd == "get": out.append(show(v))
        elif cmd == "type": out.append("null" if v is None else "bool" if isinstance(v, bool) else "number" if isinstance(v, int) else "string" if isinstance(v, str) else "array" if isinstance(v, list) else "object")
        elif cmd == "len": out.append(str(len(v)) if isinstance(v, (dict, list)) else str(len(v)) if isinstance(v, str) else "none")
        else:
            def tot(v): return 0 if v is None or isinstance(v, (bool, str)) else v if isinstance(v, int) else sum(map(tot, v.values() if isinstance(v, dict) else v))
            out.append(str(tot(v)))
    return "\n".join(out)
def jdoc(d=0):
    r = R.random()
    if d and (d > 3 or r < .4): return R.choice([str(R.randint(-99, 999)), "true", "false", "null", '"a\\"b"', '"x\\\\y"', '"l1\\nl2"', '""', '"tab\\there"', '"\\u0041bc"', '"a/b"', '"{[,:]}"'])
    if r < .65: ks = R.sample(["a", "b", "key", "Z", "z_z", "n"], R.randint(0 if d else 2, 4)); return "{" + R.choice([",", ", "]).join(f'"{k}"{R.choice([":", " : "])}{jdoc(d + 1)}' for k in ks) + "}"
    return "[" + R.choice([",", " , "]).join(jdoc(d + 1) for _ in range(R.randint(0 if d else 2, 4))) + "]"
def jpath(): return "".join(R.choice([".a", ".b", ".key", ".Z", ".z_z", ".n", "[0]", "[1]", "[-1]", "[2]", "[-3]"]) for _ in range(R.choice([0, 1, 1, 2, 2, 3])))
def jwalk(v):
    s = ""
    while R.random() < .75:
        if isinstance(v, dict) and v: k = R.choice(list(v)); s += "." + k; v = v[k]
        elif isinstance(v, list) and v: i = R.randrange(-len(v), len(v)); s += f"[{i}]"; v = v[i]
        else: break
    return s
def jin():
    import json
    d = jdoc(); v = json.loads(d)
    return d + "\n" + "".join(f"{R.choice(['get', 'get', 'type', 'len', 'sum'])} {jwalk(v) if R.random() < .75 else jpath()}".rstrip() + "\n" for _ in range(12))

# ---- an order book ----
def book(inp):
    bids, asks, out, seq = [], [], [], 0           # [price, seq, id, qty]
    def dump(b): return " ".join(f"{p}x{q}" for p, q in b)
    for l in inp.splitlines():
        w = l.split()
        if w[0] in ("buy", "sell"):
            i, qty, price = w[1], int(w[2]), None if w[3] == "market" else int(w[3]); seq += 1
            mine, other = (bids, asks) if w[0] == "buy" else (asks, bids)
            if any(o[2] == i for o in bids + asks): out.append(f"duplicate {i}"); continue
            if len(w) > 4:
                can = sum(o[3] for o in other if price is None or (o[0] <= price if w[0] == "buy" else o[0] >= price))
                if can < qty: out.append(f"killed {i}"); continue
            while qty and other:
                o = min(other, key=lambda o: (o[0] if w[0] == "buy" else -o[0], o[1]))
                if price is not None and (o[0] > price if w[0] == "buy" else o[0] < price): break
                k = min(qty, o[3]); qty -= k; o[3] -= k; out.append(f"trade {i} {o[2]} {k} {o[0]}")
                if not o[3]: other.remove(o)
            if qty and price is not None: mine.append([price, seq, i, qty])
            elif qty: out.append(f"unfilled {i} {qty}")
        elif w[0] == "cancel":
            f = [(b, o) for b in (bids, asks) for o in b if o[2] == w[1]]
            if f: f[0][0].remove(f[0][1]); out.append(f"cancelled {w[1]} {f[0][1][3]}")
            else: out.append(f"unknown {w[1]}")
        elif w[0] == "change":
            f = [o for b in (bids, asks) for o in b if o[2] == w[1]]; n = int(w[2])
            if not f: out.append(f"unknown {w[1]}")
            else:
                seq += 1
                if n > f[0][3]: f[0][1] = seq
                f[0][3] = n
        else:
            for nm, b, s in (("bids", bids, -1), ("asks", asks, 1)):
                lv = {}
                for o in b: lv[o[0]] = lv.get(o[0], 0) + o[3]
                out.append(" ".join([nm] + [f"{p}x{lv[p]}" for p in sorted(lv, key=lambda p: p * s)]))
    return "\n".join(out)
def bookin():
    out = []; n = 0
    for _ in range(R.randint(5, 40)):
        r = R.random(); i = f"o{R.randint(1, max(1, n))}"
        if r < .7:
            if R.random() < .95: n += 1; i = f"o{n}"
            p = "market" if R.random() < .15 else R.randint(95, 105)
            out.append(f"{R.choice(['buy', 'sell'])} {i} {R.randint(1, 20)} {p}" + (" all" if R.random() < .15 else ""))
        elif r < .8: out.append(f"cancel {i}")
        elif r < .9: out.append(f"change {i} {R.randint(1, 25)}")
        else: out.append("show")
    return "\n".join(out + ["show"]) + "\n"

# ---- a small query language over a table ----
def query(inp):
    head, body = inp.split("\n\n", 1); rows = [l.split(",") for l in head.split("\n")]; cols = rows[0]; rows = rows[1:]; out = []
    isnum = lambda s: re.fullmatch(r"-?\d+", s) is not None
    def cmp(a, b): return (int(a) > int(b)) - (int(a) < int(b)) if isnum(a) and isnum(b) else (a > b) - (a < b)
    import functools
    for l in body.splitlines():
        if not l: continue
        m = re.fullmatch(r"select (\S+)(?: where (.+?))?(?: group (\w+))?(?: order (\w+)( desc)?)?(?: limit (\d+))?", l)
        sel, wh, grp, order, desc, lim = m.groups(); items = sel.split(",")
        names = [(re.fullmatch(r"(sum|min|max|count)\((\w*)\)", i).groups() if "(" in i else (None, i)) for i in items]
        used = [n for _, n in names if n] + ([grp] if grp else []); conds = []
        if wh:
            for part in wh.split(" or "): conds.append([re.fullmatch(r"(\w+)(<=|>=|!=|<|>|=)(\S+)", c).groups() for c in part.split(" and ")])
            used += [c[0] for p in conds for c in p]
        bad = [u for u in used if u not in cols]
        if order and order not in cols: bad.append(order)
        if bad: out += [f"error: no column {bad[0]}", ""]; continue
        def ok(r):
            if not wh: return True
            f = {"<": lambda x: x < 0, ">": lambda x: x > 0, "=": lambda x: x == 0, "!=": lambda x: x != 0, "<=": lambda x: x <= 0, ">=": lambda x: x >= 0}
            return any(all(f[o](cmp(r[cols.index(c)], v)) for c, o, v in p) for p in conds)
        rs = [r for r in rows if ok(r)]
        if order: rs = sorted(rs, key=functools.cmp_to_key(lambda a, b: cmp(a[cols.index(order)], b[cols.index(order)]) * (-1 if desc else 1)))
        res = []
        if grp or any(f for f, _ in names):
            gs = {}
            for r in rs: gs.setdefault(r[cols.index(grp)] if grp else "", []).append(r)
            if not grp and not gs: gs[""] = []
            for g in gs.values():
                line = []
                for f, n in names:
                    if f == "count": line.append(str(len(g))); continue
                    v = [r[cols.index(n)] for r in g]
                    if not v: line.append("0" if f == "sum" else "-")
                    elif f is None: line.append(v[0])
                    elif f == "sum": line.append(str(sum(int(x) for x in v if isnum(x))))
                    else: b = v[0]; [b := x for x in v[1:] if (cmp(x, b) < 0 if f == "min" else cmp(x, b) > 0)]; line.append(b)
                res.append(line)
        else: res = [[r[cols.index(n)] for _, n in names] for r in rs]
        if lim: res = res[:int(lim)]
        out += [",".join(r) for r in res] + [""]
    return "\n".join(out)
def queryin():
    n = R.randint(1, 10); C = ["name", "city", "age", "score"]
    t = [",".join(C)] + [f"{R.choice(['ann', 'bob', 'cy', 'dee', 'Eve'])},{R.choice(['rome', 'oslo', 'Bern'])},{R.randint(8, 12) if R.random() < .9 else 'n/a'},{R.randint(-50, 150)}" for _ in range(n)]
    c = lambda: R.choice(C) if R.random() < .97 else "zip"
    def cond(): k = c(); return f"{k}{R.choice(['<', '>', '=', '!=', '<=', '>='])}{R.choice(['ann', 'oslo', 'cy']) if k in ('name', 'city') else R.randint(5, 60)}"
    qs = []
    for _ in range(6):
        g = R.random() < .4; items = ([R.choice(["city", "name"])] if g else []) + [R.choice(["count()", f"sum({R.choice(['age', 'score'])})", f"min({c()})", f"max({c()})"]) for _ in range(R.randint(1, 2))] if g or R.random() < .25 else [c() for _ in range(R.randint(1, 3))]
        s = "select " + ",".join(items)
        if R.random() < .6: s += " where " + R.choice([cond(), cond() + " and " + cond(), cond() + " or " + cond() + " and " + cond()])
        if g: s += " group " + items[0]
        if R.random() < .6: s += " order " + c() + R.choice(["", " desc"])
        if R.random() < .3: s += f" limit {R.randint(0, 4)}"
        qs.append(s)
    return "\n".join(t) + "\n\n" + "\n".join(qs) + "\n"

# ---- a spreadsheet ----
def cellsheet(inp):
    src = {}
    for l in inp.splitlines(): k, v = l.split(" = ", 1); src[k] = v
    val, state = {}, {}
    class E(Exception): pass
    def get(k):
        if k not in src: return 0
        if state.get(k) == 1: raise E("#CYCLE")
        if k not in val:
            state[k] = 1
            try: val[k] = ev(src[k])
            except E as e: val[k] = str(e)
            state[k] = 2
        if isinstance(val[k], str): raise E(val[k])
        return val[k]
    def ev(s):
        t = re.findall(r"[A-Z]+\d+|[A-Z]+|\d+|\S", s); p = [0]
        def peek(): return t[p[0]] if p[0] < len(t) else ""
        def eat(): p[0] += 1; return t[p[0] - 1]
        def atom():
            x = eat()
            if x == "(": v = add(); eat(); return v
            if x == "-": return -atom()
            if x.isdigit(): return int(x)
            if x in ("SUM", "MAX"):
                eat(); vs = []
                while True:
                    if re.fullmatch(r"[A-Z]\d+", peek()) and p[0] + 1 < len(t) and t[p[0] + 1] == ":":
                        a = eat(); eat(); b = eat()
                        for c in range(ord(a[0]), ord(b[0]) + 1):
                            for r in range(int(a[1:]), int(b[1:]) + 1): vs.append(get(f"{chr(c)}{r}"))
                    else: vs.append(add())
                    if eat() == ")": break
                return sum(vs) if x == "SUM" else max(vs)
            return get(x)
        def mul():
            v = atom()
            while peek() in ("*", "/"):
                o = eat(); w = atom()
                if o == "*": v *= w
                elif w == 0: raise E("#DIV")
                else: v //= w
            return v
        def add():
            v = mul()
            while peek() in ("+", "-"): v = v + mul() if eat() == "+" else v - mul()
            return v
        return add()
    # every cell on a cycle, or depending on one, is #CYCLE; otherwise the first error met from left to right
    dep = {k: [x for x in refs(v)] for k, v in src.items()}
    cyc = set(); ch = True
    reach = {k: set(d for d in dep[k] if d in src) for k in src}
    while ch:
        ch = False
        for k in src:
            n = set().union(reach[k], *(reach[d] for d in reach[k]))
            if n != reach[k]: reach[k] = n; ch = True
    on = {k for k in src if k in reach[k]}
    for k in src:
        if k in on or reach[k] & on: val[k] = "#CYCLE"
    out = []
    for k in sorted(src, key=lambda k: (k[0], int(k[1:]))):
        try: out.append(f"{k} {get(k)}")
        except E as e: out.append(f"{k} {e}")
    return "\n".join(out)
def refs(s):
    r = []
    for a, b in re.findall(r"([A-Z]\d+)(?::([A-Z]\d+))?", s):
        if b: r += [f"{chr(c)}{n}" for c in range(ord(a[0]), ord(b[0]) + 1) for n in range(int(a[1:]), int(b[1:]) + 1)]
        else: r.append(a)
    return r
def sheetin():
    ks = R.sample([f"{c}{r}" for c in "ABC" for r in (1, 2, 3, 10)], R.randint(3, 10))
    def ref(i): return R.choice(ks[:i]) if i and R.random() < .93 else R.choice(ks + ["C9"])
    def ex(i, d=0):
        r = R.random()
        if d > 2 or r < .3: return ref(i) if R.random() < .6 else str(R.randint(0, 20))
        if r < .4: return f"-{ex(i, 3)}"
        if r < .5 and d < 2: return f"{R.choice(['SUM', 'MAX'])}({ex(i, 2)}, {ex(i, 2)})"
        if r < .56 and i: a = R.choice("AB"); return f"SUM({a}1:{R.choice([a, 'B'])}{R.randint(1, 3)})" if R.random() < .5 else f"MAX({a}1:{a}2,{ref(i)})"
        s = f"{ex(i, d + 1)}{R.choice([' + ', ' - ', '*', '/', ' * '])}{ex(i, d + 1)}"
        return f"({s})" if R.random() < .5 else s
    ls = [f"{k} = {ex(i)}" for i, k in enumerate(ks)]; R.shuffle(ls); return "\n".join(ls) + "\n"

# ---- regular expressions ----
def rx(inp):
    out = []
    for l in inp.splitlines():
        p, s = l.split(" ", 1) if " " in l else (l, "")
        hit = None
        for i in range(len(s) + 1):
            for j in range(len(s), i - 1, -1):
                if re.fullmatch(p, s[i:j]): hit = (i, j); break
            if hit: break
        out.append("none" if hit is None else f"{hit[0]} {hit[1]}")
    return "\n".join(out)
def rxp(d=0):
    def atom():
        r = R.random()
        if r < .55: return R.choice("abc")
        if r < .65: return "."
        if r < .8: return R.choice(["[ab]", "[^a]", "[a-c]", "[^b-c]", "[0-9a]"])
        return "(" + rxp(d + 1) + ")" if d < 2 else "c"
    seq = "".join(atom() + R.choice(["", "", "", "*", "+", "?"]) for _ in range(R.randint(1, 4)))
    return seq + "|" + rxp(d + 1) if R.random() < .25 and d < 2 else seq
def rxin(): return "".join(f"{rxp()} {''.join(R.choice('abcd1') for _ in range(R.randint(1, 9)))}\n" for _ in range(10))

# ---- exact decimal calculator with variables and functions ----
def big(inp):
    env, fns, out = {}, {}, []
    class E(Exception): pass
    def ev(s, loc):
        t = re.findall(r"\d+|[a-z]+|\S", s); p = [0]
        def peek(): return t[p[0]] if p[0] < len(t) else ""
        def eat(): p[0] += 1; return t[p[0] - 1]
        def atom():
            x = eat()
            if x == "(": v = add(); eat(); return v
            if x == "-": return -powr()
            if x.isdigit(): return int(x)
            if peek() == "(":
                eat(); a = [add()]
                while eat() == ",": a.append(add())
                if x not in fns: raise E(f"error: no function {x}")
                ps, b = fns[x]
                if len(ps) != len(a): raise E(f"error: {x} takes {len(ps)}")
                return ev(b, dict(zip(ps, a)))
            if x in loc: return loc[x]
            if x in env: return env[x]
            raise E(f"error: no variable {x}")
        def powr():
            v = atom()
            if peek() == "^":
                eat(); w = powr()
                if w < 0: raise E("error: negative power")
                return v ** w
            return v
        def mul():
            v = powr()
            while peek() in ("*", "/", "%"):
                o = eat(); w = powr()
                if o == "*": v *= w; continue
                if w == 0: raise E("error: division by zero")
                q = abs(v) // abs(w); q = q if (v < 0) == (w < 0) else -q; v = q if o == "/" else v - q * w
            return v
        def add():
            v = mul()
            while peek() in ("+", "-"): v = v + mul() if eat() == "+" else v - mul()
            return v
        return add()
    for l in inp.splitlines():
        m = re.fullmatch(r"def ([a-z]+)\(([a-z, ]+)\) = (.*)", l)
        if m: fns[m[1]] = ([a.strip() for a in m[2].split(",")], m[3]); continue
        m = re.fullmatch(r"([a-z]+) = (.*)", l)
        try:
            if m: env[m[1]] = ev(m[2], {})
            else: out.append(str(ev(l, {})))
        except E as e: out.append(str(e))
    return "\n".join(out)
def bigin():
    def num(): return str(R.randint(0, 10 ** R.choice([1, 1, 2, 9, 20, 40])))
    def ex(vs, d=0):
        r = R.random()
        if d > 2 or r < .35: return R.choice(vs) if vs and R.random() < .6 else num()
        if r < .42: return "-" + ex(vs, 3)
        if r < .5: return f"({ex(vs, d + 1)})^{R.randint(0, 5)}"
        if r < .6: return f"sq({ex(vs, d + 1)})" if R.random() < .5 else f"mix({ex(vs, d + 1)}, {ex(vs, 3)})"
        s = f"{ex(vs, d + 1)} {R.choice('+-*/%*+-')} {ex(vs, d + 1)}"; return f"({s})" if R.random() < .6 else s
    out = ["def sq(x) = x * x", f"def mix(a, b) = {R.choice(['a * b - 1', 'sq(a) - b', 'a % 7 + b', '-a^2 + b'])}"]; vs = []
    for i in range(6):
        if R.random() < .4: v = "xyzk"[len(vs) % 4]; out.append(f"{v} = {ex(vs[:])}"); vs.append(v)
        else: out.append(ex(vs))
    if R.random() < .4: out.append(R.choice(["q + 1", "foo(1)", "mix(1)", "5 / (3 - 3)", "2^(1 - 3)", "2^3^2", "-2^2", "a"]))
    return "\n".join(out + ["12345678901234567890 * 98765432109876543210", "-7 / 2 + -7 % 3"]) + "\n"

# ---- a page template ----
def tmpl(inp):
    data, text = inp.split("---\n", 1); g = {}
    for l in data.splitlines():
        k, v = l.split(": ", 1) if ": " in l else (l.rstrip(":"), "")
        if k.endswith("[]"): g[k[:-2]] = [dict(x.split("=", 1) for x in it.split(";")) for it in v.split(" | ")] if v else []
        else: g[k] = v
    toks = re.split(r"(\{\{.*?\}\})", text); p = [0]; esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    def look(k, sc):
        for s in reversed(sc):
            if k in s: return s[k]
        return ""
    def run(sc, live):
        out = ""
        while p[0] < len(toks):
            t = toks[p[0]]
            if not t.startswith("{{"): out += t if live else ""; p[0] += 1; continue
            w = t[2:-2].strip()
            if w in ("end", "else"): return out
            p[0] += 1
            if w.startswith("each "):
                xs = look(w[5:], sc) if live else []; at = p[0]
                if not isinstance(xs, list): xs = []
                for i, x in enumerate(xs): p[0] = at; out += run(sc + [dict(x, index=str(i + 1))], True)
                if not xs: run(sc, False)
                if toks[p[0]][2:-2].strip() == "else": p[0] += 1; e = run(sc, live and not xs); out += e
                p[0] += 1
            elif w.startswith("if "):
                k = w[3:]; neg = k.startswith("not "); v = look(k[4:] if neg else k, sc); yes = bool(v) != neg
                out += run(sc, live and yes)
                if toks[p[0]][2:-2].strip() == "else": p[0] += 1; out += run(sc, live and not yes)
                p[0] += 1
            elif live:
                k, *fs = [x.strip() for x in w.split("|")]; v = look(k, sc); v = v if isinstance(v, str) else str(len(v)); raw = False
                for f in fs:
                    if f == "upper": v = v.upper()
                    elif f == "raw": raw = True
                    elif f.startswith("or "): v = v or f[3:]
                    elif f.startswith("cut "): v = v[:int(f[4:])]
                out += v if raw else esc(v)
        return out
    return run([g], True)
def tmplin():
    word = lambda: R.choice(["Ann", "a<b", "R&D", "", "x > y", "blue", "12"])
    items = lambda: " | ".join(f"name={word()};price={R.choice(['', '5', '10'])}" for _ in range(R.randint(1, 3))) if R.random() < .8 else ""
    d = f"title: {word()}\nuser: {word()}\nitems[]: {items()}\ntags[]: {items()}\n"
    def body(dp, names):
        s = ""
        for _ in range(R.randint(1, 4)):
            r = R.random(); k = R.choice(names)
            if dp < 3 and r < .25: s += "{{each " + R.choice(["items", "tags"]) + "}}" + body(dp + 1, names + ["name", "price", "index"]) + ("{{else}}" + body(dp + 1, names) if R.random() < .4 else "") + "{{end}}"
            elif dp < 3 and r < .45: s += "{{if " + R.choice(["", "not "]) + R.choice([k, "items"]) + "}}" + body(dp + 1, names) + ("{{ else }}" + body(dp + 1, names) if R.random() < .5 else "") + "{{end}}"
            elif r < .8: s += "{{" + R.choice(["", " "]) + k + R.choice(["", "", " | upper", "|raw", " | or none", " | cut 2", " | or a&b | upper", " | cut 3 | raw"]) + "}}"
            else: s += R.choice(["<li>", "\n", " - ", "a { b } ", "&"])
        return s
    return d + "---\n" + body(0, ["title", "user", "nothing", "items"]) + "\n"

# ---- merging edits: a line-based three-way merge ----
def vcs(inp):
    files, out = {}, []; hist = [{}]; cur = [0]; names = {"main": 0}; parent = {0: None}; at = "main"; work = {}
    def snap(n): return hist[n]
    def chain(n):
        r = []
        while n is not None: r.append(n); n = parent[n]
        return r
    for l in inp.splitlines():
        w = l.split()
        if w[0] == "set": work[w[1]] = w[2]
        elif w[0] == "rm":
            if w[1] in work: del work[w[1]]
            else: out.append(f"no file {w[1]}")
        elif w[0] == "commit":
            if work == hist[names[at]]: out.append("nothing to commit"); continue
            hist.append(dict(work)); parent[len(hist) - 1] = names[at]; names[at] = len(hist) - 1; out.append(f"commit {len(hist) - 1} on {at}")
        elif w[0] == "branch":
            if w[1] in names: out.append(f"branch {w[1]} exists")
            else: names[w[1]] = names[at]
        elif w[0] == "switch":
            if w[1] not in names: out.append(f"no branch {w[1]}")
            elif work != hist[names[at]]: out.append("uncommitted changes")
            else: at = w[1]; work = dict(hist[names[at]])
        elif w[0] == "status":
            b = hist[names[at]]; ls = [f"{'A' if f not in b else 'D' if f not in work else 'M'} {f}" for f in sorted(set(b) | set(work)) if b.get(f) != work.get(f)]; out += ls or ["clean"]
        elif w[0] == "log": out.append(" ".join(map(str, chain(names[at]))))
        elif w[0] == "merge":
            if w[1] not in names: out.append(f"no branch {w[1]}"); continue
            if work != hist[names[at]]: out.append("uncommitted changes"); continue
            a, b = names[at], names[w[1]]; ca = chain(a)
            if b in ca: out.append("up to date"); continue
            base = next(n for n in chain(b) if n in ca)
            if base == a: names[at] = b; work = dict(hist[b]); out.append(f"fast-forward to {b}"); continue
            m, bad, B, X, Y = {}, [], hist[base], hist[a], hist[b]
            for f in sorted(set(B) | set(X) | set(Y)):
                o, x, y = B.get(f), X.get(f), Y.get(f)
                v = x if x == y or y == o else y if x == o else 0
                if v == 0: bad.append(f)
                elif v is not None: m[f] = v
            if bad: out.append("conflict " + " ".join(bad)); continue
            hist.append(m); parent[len(hist) - 1] = a; names[at] = len(hist) - 1; work = dict(m); out.append(f"merged as {len(hist) - 1}")
        elif w[0] == "cat": out.append(" ".join(f"{f}={work[f]}" for f in sorted(work)) or "empty")
    return "\n".join(out)
def vcsin():
    out = []; F = ["a.txt", "b.txt", "c", "Z"]; B = ["main", "dev", "fix"]
    for _ in range(R.randint(10, 45)):
        r = R.random()
        if r < .32: out.append(f"set {R.choice(F)} v{R.randint(1, 4)}")
        elif r < .38: out.append(f"rm {R.choice(F)}")
        elif r < .6: out.append("commit")
        elif r < .64: out.append(f"branch {R.choice(B)}")
        elif r < .8: out += (["commit"] if R.random() < .7 else []) + [f"switch {R.choice(B)}"]
        elif r < .9: out += (["commit"] if R.random() < .7 else []) + [f"merge {R.choice(B)}"]
        else: out.append(R.choice(["status", "log", "cat"]))
        if R.random() < .04: out += ["commit", "switch dev", R.choice([f"set {R.choice(F)} v{R.randint(1, 4)}", f"rm {R.choice(F)}"]), "commit", "switch main", f"set {R.choice(F)} v{R.randint(1, 4)}", "commit", "merge dev"]
    return "\n".join(["set a.txt v1", "set c v1", "commit", "branch dev"] + out + ["status", "log", "cat"]) + "\n"

T3 = {
 "json": (jq, jin, "The first line is one valid JSON document (an object or array; all numbers are integers that fit in 64 bits; object keys are ASCII and not repeated; strings are ASCII after decoding and may use the escapes \\\" \\\\ \\/ \\n \\t and \\uXXXX). Each further line is a command and a path: `get PATH`, `type PATH`, `len PATH`, `sum PATH`. A path is a sequence of `.key` (letters and _) and `[i]` steps; negative i counts from the end; an empty path (then the line is just the command) means the whole document. If a step does not apply (wrong type, no such key, out of range) print `missing`. Otherwise: `get` prints the value as compact JSON without spaces, object keys sorted by bytes, and in strings only \" \\ newline and tab escaped (as \\\" \\\\ \\n \\t). `type` prints null, bool, number, string, array or object. `len` prints the number of elements, or of characters of a string, and `none` for other values. `sum` adds up all numbers anywhere inside the value (0 if none; numbers within strings do not count)."),
 "book": (book, bookin, "Simulate a stock exchange's order book. Commands: `buy ID QTY PRICE [all]`, `sell ID QTY PRICE [all]`, `cancel ID`, `change ID QTY`, `show`. PRICE is an integer or the word `market`. A new order whose ID is resting in the book prints `duplicate ID` and is ignored. A buy matches resting sells with price <= PRICE (market: any), cheapest first, and among equal prices the earliest; a sell matches resting buys with price >= PRICE, highest first, then earliest. Each match trades the smaller quantity at the resting order's price and prints `trade NEWID RESTINGID QTY PRICE`. With `all`, the order only happens if it can be filled completely at once; otherwise print `killed ID` and change nothing. What is left of an order with a price rests in the book; what is left of a market order is dropped, printing `unfilled ID QTY`. `cancel` removes a resting order and prints `cancelled ID REMAININGQTY`, or `unknown ID`. `change` sets the remaining quantity of a resting order (or prints `unknown ID`): if that increases it, the order goes behind all others at its price, otherwise it keeps its place. `show` prints two lines, `bids` and `asks`, each followed by the price levels as ` PRICExTOTALQTY`, bids from the highest price, asks from the lowest."),
 "query": (query, queryin, "Input: a table as simple CSV (no quoting; the first line has the column names), an empty line, then queries, one per line:\n`select ITEMS [where COND] [group COL] [order COL [desc]] [limit N]`. ITEMS are separated by commas without spaces: column names or `count()`, `sum(COL)`, `min(COL)`, `max(COL)`. COND is comparisons `COL<OP>VALUE` without spaces (OP is one of < > = != <= >=), joined by ` and ` and ` or `, where `and` binds tighter. Two values compare as integers if both look like integers (optional `-`, digits), otherwise as text by bytes. First rows are filtered, then sorted by the `order` column (stable, also with desc: equal rows keep their table order), then grouped, then limited. With `group`, or if any item is a function, print one line per group: groups appear in order of their first row after sorting, and without `group` all rows are one group, even if there are none. In a group, `count()` is its number of rows, `sum` adds the values that look like integers, `min`/`max` use the comparison above (the first of equal values), and a plain column gives the group's first row's value; in an empty group sum gives 0, and min, max and plain columns give `-`. Result values are joined by commas. Print an empty line after each query's result. If a column does not exist, the whole result is the line `error: no column NAME`, for the first bad name in this order: ITEMS from left to right, `group`, `where` from left to right, `order`."),
 "sheet": (cellsheet, sheetin, "Each line is `CELL = FORMULA`, where CELL is one capital letter and a row number. Formulas have non-negative integers, cells, + - * / with usual precedence, unary minus, parentheses, spaces, and `SUM(...)` and `MAX(...)` whose comma-separated arguments are formulas or ranges like `A1:B3` (that rectangle of cells). Division rounds toward minus infinity. A cell that is not defined counts as 0. A cell that depends on itself, directly or through others, and every cell that depends on such a cell, shows `#CYCLE`. Otherwise a cell whose formula divides by zero, or uses a cell that shows `#DIV`, shows `#DIV`. Print every defined cell with its value as `CELL VALUE`, sorted by letter and then by row as a number. All values fit in 64 bits."),
 "regex": (rx, rxin, "Each line is `PATTERN TEXT`, separated by one space. Patterns support letters and digits, `.` (any character), sets `[abc]`, `[a-c]`, `[^a-c]` (also mixed like `[0-9a]`), groups `( )`, alternatives `|`, and `*` `+` `?` after a character, set or group. Find the match that starts furthest to the left, and among those the longest one. Print its start and end positions as `START END` (from 0, END is just after the match; a match may be empty, like `0 0`), or `none`."),
 "bigcalc": (big, bigin, "A calculator with integers of any size. Lines are: `def NAME(PARAM, ...) = EXPR` (defines a function; prints nothing), `NAME = EXPR` (sets a variable; prints nothing unless there is an error), or `EXPR` (prints its value). Names are lower-case letters. Operators: + - (lowest), then * / %, then unary minus, then ^ (highest, right associative), so -2^2 is -4 and 2^-1 is an error as below; the right side of ^ may start with a minus. Parentheses and calls `f(a, b)`. / truncates toward zero and % has the sign of the left side. Function bodies see their parameters first, then global variables and functions as they are at the time of the call; there is no recursion. Values have up to a few thousand digits. If evaluation hits an error, print one line instead of the value and set nothing: `error: division by zero` (also for %), `error: negative power`, `error: no variable NAME`, `error: no function NAME`, `error: NAME takes N` (wrong number of arguments; N is the number of parameters). Arguments are evaluated before the function is looked up; everything runs left to right, and the first error counts."),
 "template": (tmpl, tmplin, "Fill in a page template. Input: data lines, a line `---`, then the template (everything up to the end of input). Data lines are `KEY: TEXT` or, for lists, `KEY[]: ITEM | ITEM` where an item is `FIELD=TEXT;FIELD=TEXT`; the text may be empty, and a list line with nothing after the colon is an empty list. In the template, `{{KEY}}` prints a value, `{{each KEY}}...{{end}}` repeats its content for each item of the list, `{{if KEY}}...{{end}}` and `{{if not KEY}}...{{end}}` test for a value that is not empty (a list: has items). Both each and if may have an `{{else}}` part before their end; for each it is used when the list is empty or the key is not a list. They nest. Spaces just inside {{ }} are ignored. Inside each, the item's fields hide outer names, and `index` is the item's number from 1. Unknown keys are empty text; a list printed as a value prints its number of items. A value may be followed by filters that apply from left to right: `{{KEY | upper | or TEXT | cut N | raw}}`: upper-case (ASCII), TEXT if the value is empty, only the first N characters, and raw. Printed values have & < > replaced by &amp; &lt; &gt; after all filters, unless `raw` is among them. All other text is copied exactly, including newlines and single braces."),
 "vcs": (vcs, vcsin, "A tiny version control system. It starts on branch `main` at commit 0, which has no files. `set FILE VALUE` and `rm FILE` change the working files (rm prints `no file FILE` if there is none). `commit` saves the working files as the next commit number (1, 2, ...) whose parent is the current branch's commit, moves the branch to it and prints `commit N on BRANCH`; if the working files equal the branch's commit it prints `nothing to commit`. `branch NAME` makes a branch at the current branch's commit without switching (`branch NAME exists` if there is one). `switch NAME`: print `no branch NAME`, or else `uncommitted changes` if the working files differ from the current branch's commit, or else switch, and the working files become that commit's. `status` prints the differences between the current branch's commit and the working files, sorted by file name (bytes), as `A FILE` added, `D FILE` deleted, `M FILE` changed, or `clean`. `log` prints the commit numbers from the branch's commit through parents down to 0, on one line. `cat` prints the working files sorted by name as `FILE=VALUE FILE=VALUE`, or `empty`. `merge NAME`: `no branch NAME`, or else `uncommitted changes` as for switch; if NAME's commit is among the current commit and its ancestors print `up to date`; if the current commit is an ancestor of NAME's commit, move the current branch (and working files) there and print `fast-forward to N`; otherwise compare each file in the nearest common ancestor, ours and theirs (a missing file counts as a value of its own): if both sides agree take that, if only one side changed it take that side's, else it is a conflict. With conflicts print `conflict FILE FILE` (sorted) and change nothing; without, save the result as a new commit (even if it equals ours) whose only parent is our commit, and print `merged as N`."),
}
