"""Fourth set: eight programs of the size of the third. Fixed before any model saw them. Used by tasks.py with SET=4."""
import random
R = random.Random(20261227)
C = R.choice

# ---- a small Lisp ----
def lisp(inp):
    class E(Exception): pass
    def toks(s): return s.replace("(", " ( ").replace(")", " ) ").split()
    def parse(t):
        x = t.pop(0)
        if x == "(":
            o = []
            while t[0] != ")": o.append(parse(t))
            t.pop(0); return o
        return int(x) if x.lstrip("-").isdigit() else x
    def show(v):
        if v is True: return "#t"
        if v is False: return "#f"
        if isinstance(v, tuple): return "(" + " ".join(map(show, v)) + ")"
        return "<fn>" if isinstance(v, (Fn, str)) else str(v)
    class Fn:
        def __init__(s, ps, body, env): s.ps, s.body, s.env = ps, body, env
    glob = {k: k for k in "+ - * < = list head tail cons empty".split()}
    def look(n, env):
        while env is not None:
            if n in env[0]: return env[0][n]
            env = env[1]
        raise E(f"unbound {n}")
    def ev(x, env):
        if isinstance(x, int): return x
        if isinstance(x, str): return look(x, env)
        if x[0] == "if": return ev(x[2] if ev(x[1], env) is not False else x[3], env)
        if x[0] == "fn": return Fn(x[1], x[2], env)
        if x[0] == "let": return ev(x[3], ({x[1]: ev(x[2], env)}, env))
        f = ev(x[0], env); a = [ev(y, env) for y in x[1:]]
        if isinstance(f, Fn):
            if len(a) != len(f.ps): raise E("arity")
            return ev(f.body, (dict(zip(f.ps, a)), f.env))
        if not isinstance(f, str): raise E("not a function")
        num = lambda v: isinstance(v, int) and not isinstance(v, bool)
        if f == "list": return tuple(a)
        if len(a) != (1 if f in ("head", "tail", "empty") else 2): raise E("arity")
        if f in "+-*<=":
            if not all(map(num, a)): raise E("type")
            p, q = a
            if f == "*" and abs(p * q) > 1 << 60: raise OverflowError
            return p + q if f == "+" else p - q if f == "-" else p * q if f == "*" else p < q if f == "<" else p == q
        l = a[-1]
        if not isinstance(l, tuple): raise E("type")
        if f == "cons": return (a[0],) + l
        if f == "empty": return l == ()
        if l == (): raise E("empty")
        return l[0] if f == "head" else l[1:]
    out = []
    for line in inp.splitlines():
        if not line.strip(): continue
        x = parse(toks(line))
        try:
            if isinstance(x, list) and x and x[0] == "def": glob[x[1]] = ev(x[2], (glob, None))
            else: out.append(show(ev(x, (glob, None))))
        except E as e: out.append(f"error: {e}")
    return "\n".join(out)
def lispgen():
    while True:
        s = lispgen1()
        try: lisp(s); return s
        except (OverflowError, RecursionError): pass
def lispgen1():
    def num(d=0):
        r = R.random()
        if d > 3 or r < .3: return str(R.randint(-9, 20))
        if r < .4: return C(["a", "b", "zz"])
        if r < .7: return f"({C('+-*')} {num(d+1)} {num(d+1)})"
        if r < .8: return f"(if {boo(d+1)} {num(d+1)} {num(d+1)})"
        if r < .87: return f"(let v {num(d+1)} (+ v {num(d+1)}))"
        if r < .94: return f"({C(['twice inc', 'fact', 'inc', 'sum'])} {C([str(R.randint(0, 9)), num(d+1)]) if R.random() < .5 else lst(d+1)})" if R.random() < .3 else f"(fact {R.randint(0, 9)})"
        return f"(head {lst(d+1)})"
    def boo(d): return C([f"(< {num(d+1)} {num(d+1)})", f"(= {num(d+1)} {num(d+1)})", f"(empty {lst(d+1)})"])
    def lst(d): return f"(list {' '.join(num(d+1) for _ in range(R.randint(0, 3)))})" if d > 2 or R.random() < .5 else C([f"(tail {lst(d+1)})", f"(cons {num(d+1)} {lst(d+1)})", f"(map inc {lst(d+1)})", f"(map (adder {num(d+1)}) {lst(d+1)})"])
    pre = ["(def inc (fn (x) (+ x 1)))", "(def fact (fn (n) (if (< n 2) 1 (* n (fact (- n 1))))))", "(def map (fn (f l) (if (empty l) l (cons (f (head l)) (map f (tail l))))))", "(def adder (fn (n) (fn (x) (+ x n))))", "(def twice (fn (f) (fn (x) (f (f x)))))", "(def sum (fn (l) (if (empty l) 0 (+ (head l) (sum (tail l))))))", f"(def a {R.randint(-5, 9)})", "(def b (* a 3))"]
    ex = [C([num, lambda: lst(0), lambda: boo(0), lambda: f"((adder {num(2)}) {num(2)})", lambda: f"((twice (adder {R.randint(1, 5)})) {num(2)})", lambda: f"(sum {lst(1)})", lambda: f"(list {boo(1)} {lst(1)} inc +)", lambda: C(["(inc 1 2)", "(3 4)", "(+ 1 (list 2))", "(head (list))", "(cons 1 2)", "(+ 1)", "nope", "((fn () 7))", "(let x 1 (let x (+ x 1) x))", "(= (< 1 2) 1)"])])() for _ in range(7)]
    return "\n".join(pre + ex) + "\n"

# ---- markdown to HTML ----
def md(inp):
    import re
    def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    def inline(s):
        out = []; i = 0
        while i < len(s):
            if s[i] == "`" and "`" in s[i+1:]: j = s.index("`", i + 1); out.append(f"<code>{esc(s[i+1:j])}</code>"); i = j + 1; continue
            if s[i:i+2] == "**" and "**" in s[i+2:]: j = s.index("**", i + 2); out.append(f"<b>{inline(s[i+2:j])}</b>"); i = j + 2; continue
            if s[i] == "[":
                j = s.find("](", i); k = s.find(")", j) if j >= 0 else -1
                if j >= 0 and k >= 0: out.append(f'<a href="{esc(s[j+2:k])}">{inline(s[i+1:j])}</a>'); i = k + 1; continue
            out.append(esc(s[i])); i += 1
        return "".join(out)
    out = []; para = []; items = []; code = None
    def flush():
        if para: out.append(f"<p>{inline(' '.join(para))}</p>"); para.clear()
        if items: out.append("<ul>"); out.extend(f"<li>{inline(x)}</li>" for x in items); out.append("</ul>"); items.clear()
    for l in inp.split("\n"):
        if code is not None:
            if l.strip() == "```": out.append("<pre>" + "\n".join(map(esc, code)) + "</pre>"); code = None
            else: code.append(l)
            continue
        l = l.strip(); h = len(l) - len(l.lstrip("#"))
        if l == "```": flush(); code = []
        elif l == "": flush()
        elif 1 <= h <= 3 and l[h:h+1] == " ": flush(); out.append(f"<h{h}>{inline(l[h:].strip())}</h{h}>")
        elif l.startswith("- "):
            if para: flush()
            items.append(l[2:].strip())
        elif items: items[-1] += " " + l
        else: para.append(l)
    if code is not None: out.append("<pre>" + "\n".join(map(esc, code)) + "</pre>")
    flush(); return "\n".join(out)
def mdgen():
    W = ["one", "a<b", "x & y", "**bold**", "**b `c*` d**", "`code <i>`", "[link](http://x.y/?a=1&b=2)", "[**fat** link](u)", "lone ` tick", "2 ** 3", "[not a link]", "text", "end.", "[a](", "#tag", "- dash"]
    def words(): return " ".join(C(W) for _ in range(R.randint(1, 5)))
    ls = []
    for _ in range(R.randint(4, 9)):
        k = R.random()
        if k < .25: ls += ["#" * R.randint(1, 4) + " " + words()]
        elif k < .5: ls += ["- " + words() for _ in range(R.randint(1, 3))] + (["  " + words()] if R.random() < .3 else [])
        elif k < .62: ls += ["```"] + ["  if a < b { x[`1`] }", "", "**no**"][:R.randint(0, 3)] + ["```"]
        else: ls += [words() for _ in range(R.randint(1, 3))]
        if R.random() < .6: ls += [""]
    return "\n".join(ls) + "\n"

# ---- a file system shell ----
def shell(inp):
    root = {}; cwd = []; out = []
    def norm(p):
        s = [] if p.startswith("/") else list(cwd)
        for x in p.split("/"):
            if x in ("", "."): continue
            if x == "..": s = s[:-1]
            else: s.append(x)
        return s
    def get(s):
        d = root
        for x in s:
            if not isinstance(d, dict) or x not in d: return None
            d = d[x]
        return d
    def size(d): return d if isinstance(d, int) else sum(map(size, d.values()))
    for l in inp.splitlines():
        a = l.split(); c = a[0]; s = norm(a[1]) if len(a) > 1 else list(cwd); t = get(s); par = get(s[:-1]) if s else None
        if c == "pwd": out.append("/" + "/".join(cwd))
        elif c == "cd":
            if isinstance(t, dict): cwd = s
            else: out.append("cd: no such directory")
        elif c == "mkdir":
            if t is not None: out.append("mkdir: exists")
            elif not isinstance(par, dict): out.append("mkdir: no parent")
            else: par[s[-1]] = {}
        elif c == "write":
            if isinstance(t, dict): out.append("write: is a directory")
            elif not isinstance(par, dict): out.append("write: no parent")
            else: par[s[-1]] = int(a[2])
        elif c == "ls":
            if t is None: out.append("ls: not found")
            elif isinstance(t, int): out.append(f"{s[-1]} {t}")
            else: out.append(" ".join(k + ("/" if isinstance(t[k], dict) else "") for k in sorted(t)) or "(empty)")
        elif c == "du": out.append("du: not found" if t is None else str(size(t)))
        elif c == "rm":
            if t is None: out.append("rm: not found")
            elif cwd[:len(s)] == s and isinstance(t, dict): out.append("rm: in use")
            else: del par[s[-1]]
        elif c == "mv":
            q = norm(a[2])
            if t is None: out.append("mv: not found"); continue
            if isinstance(get(q), dict): q = q + [s[-1]] if s else q
            if q[:len(s)] == s or cwd[:len(s)] == s and isinstance(t, dict): out.append("mv: in use")
            elif not isinstance(get(q[:-1]), dict): out.append("mv: no parent")
            elif get(q) is not None: out.append("mv: exists")
            else: del par[s[-1]]; get(q[:-1])[q[-1]] = t
        elif c == "find":
            def walk(d, p):
                for k in sorted(d):
                    if a[2] in k: out.append(p + "/" + k)
                    if isinstance(d[k], dict): walk(d[k], p + "/" + k)
            if isinstance(t, dict): walk(t, "/" + "/".join(s) if s else "")
            else: out.append("find: no such directory")
    return "\n".join(out)
def shellgen():
    N = ["a", "b", "src", "lib", "x.txt", "y.txt", "ab"]
    def path(): return C(["", "", "/", "../", "./"]) + "/".join(C(N + [".."] if R.random() < .2 else N) for _ in range(C([1, 1, 1, 2, 2, 3])))
    ls = ["mkdir a", "mkdir src", "mkdir src/lib", "write a/x.txt 10"]
    for _ in range(22):
        c = C(["mkdir", "mkdir", "write", "write", "cd", "cd", "ls", "ls", "du", "rm", "mv", "mv", "find", "pwd"])
        ls.append(c if c == "pwd" or c in ("ls", "du") and R.random() < .4 else f"{c} {path()}" + (f" {R.randint(0, 500)}" if c == "write" else f" {path()}" if c == "mv" else f" {C(['a', 'b', 'x', '.txt'])}" if c == "find" else ""))
    return "\n".join(ls + ["ls /", "du /", "find / a"]) + "\n"

# ---- poker ----
def poker(inp):
    from collections import Counter
    from itertools import combinations
    V = {c: i for i, c in enumerate("23456789TJQKA", 2)}
    def rank(h):
        v = sorted((V[c[0]] for c in h), reverse=True); fl = len({c[1] for c in h}) == 1
        cs = sorted(Counter(v).items(), key=lambda t: (-t[1], -t[0])); sh = [n for _, n in cs]; o = [a for a, _ in cs]
        st = len(cs) == 5 and v[0] - v[4] == 4
        if v == [14, 5, 4, 3, 2]: st = True; o = [5]
        k = 8 if st and fl else 7 if sh[0] == 4 else 6 if sh == [3, 2] else 5 if fl else 4 if st else 3 if sh[0] == 3 else 2 if sh[:2] == [2, 2] else 1 if sh[0] == 2 else 0
        return (k, o)
    names = ["high card", "pair", "two pair", "three of a kind", "straight", "flush", "full house", "four of a kind", "straight flush"]
    out = []
    for l in inp.splitlines():
        board, *ps = l.split(" | "); board = board.split(); best = []
        for p in ps:
            n, *cards = p.split(); best.append((max(rank(h) for h in combinations(board + cards, 5)), n))
        top = max(b for b, _ in best); w = [n for b, n in best if b == top]
        out.append(f"{' '.join(w)}: {names[top[0]]}")
    return "\n".join(out)
def pokergen():
    ls = []
    for _ in range(10):
        deck = [a + b for a in C(["23456789TJQKA", "2345A", "TJQKA9", "6789T"]) for b in "shdc"][:]; R.shuffle(deck)
        if R.random() < .4: s = C("shdc"); deck.sort(key=lambda c: (c[1] != s) * R.random())
        k = R.randint(2, 4); ls.append(" | ".join([" ".join(deck[:5])] + [f"{n} {deck[5+2*i]} {deck[6+2*i]}" for i, n in enumerate(R.sample(["ann", "bob", "cy", "dee"], k))]))
    return "\n".join(ls) + "\n"

# ---- a ledger with nested transactions ----
def ledger(inp):
    st = [{}]; out = []
    fmt = lambda c: f"{'-' if c < 0 else ''}{abs(c) // 100}.{abs(c) % 100:02}"
    def cents(s): a, _, b = s.partition("."); return int(a) * 100 + int((b + "00")[:2])
    for l in inp.splitlines():
        a = l.split(); c = a[0]; d = st[-1]
        if c == "open":
            if a[1] in d: out.append("error: account exists")
            else: d[a[1]] = 0
        elif c == "close":
            if a[1] not in d: out.append("error: no account " + a[1])
            elif d[a[1]] != 0: out.append("error: balance is " + fmt(d[a[1]]))
            else: del d[a[1]]
        elif c in ("deposit", "withdraw"):
            if a[1] not in d: out.append("error: no account " + a[1]); continue
            m = cents(a[2])
            if c == "withdraw" and d[a[1]] < m: out.append("error: insufficient funds")
            else: d[a[1]] += m if c == "deposit" else -m
        elif c == "transfer":
            bad = [x for x in a[1:3] if x not in d]; m = cents(a[3]); fee = (m * 5 + 999) // 1000
            if bad: out.append("error: no account " + bad[0])
            elif d[a[1]] < m + fee: out.append("error: insufficient funds")
            else: d[a[1]] -= m + fee; d[a[2]] += m; d["bank"] = d.get("bank", 0) + fee
        elif c == "begin": st.append(dict(d))
        elif c == "commit":
            if len(st) == 1: out.append("error: no transaction")
            else: st.pop(); st[-1] = d
        elif c == "rollback":
            if len(st) == 1: out.append("error: no transaction")
            else: st.pop()
        elif c == "show": out.append(", ".join(f"{k}={fmt(v)}" for k, v in sorted(d.items(), key=lambda t: (-t[1], t[0]))) or "nothing")
    return "\n".join(out)
def ledgergen():
    N = ["ann", "bob", "cy", "dee"]; m = lambda: C([f"{R.randint(0, 90)}.{R.randint(0, 99):02}", str(R.randint(1, 300)), f"{R.randint(0, 9)}.{R.randint(0, 9)}"])
    ls = ["open ann", "open bob", f"deposit ann {m()}"]
    for _ in range(26):
        c = C(["open", "close", "deposit", "deposit", "deposit", "withdraw", "transfer", "transfer", "transfer", "begin", "begin", "commit", "rollback", "show", "show"])
        ls.append(c + {"open": f" {C(N)}", "close": f" {C(N)}", "deposit": f" {C(N)} {m()}", "withdraw": f" {C(N)} {m()}", "transfer": f" {C(N)} {C(N)} {m()}"}.get(c, ""))
    return "\n".join(ls + ["show"]) + "\n"

# ---- free time in calendars ----
def slots(inp):
    ls = inp.splitlines(); a, b, need = ls[0].split(); T = lambda s: int(s[:2]) * 60 + int(s[3:]); F = lambda m: f"{m // 60:02}:{m % 60:02}"
    lo, hi, need = T(a), T(b), int(need); D = ["mon", "tue", "wed", "thu", "fri"]; busy = {}; people = []
    for l in ls[1:]:
        n, when, t, *what = l.split(" ", 3); x, y = map(T, t.split("-"))
        if n not in people: people.append(n)
        days = D if when == "daily" else [d for w in when.split(",") for d in (D[D.index(w[:3]):D.index(w[4:]) + 1] if "-" in w else [w])]
        for d in days: busy.setdefault((n, d), []).append((x, y))
    out = []
    for d in D:
        for i in range(len(people), 0, -1):
            free = []
            for t in range(lo, hi - need + 1):
                who = [p for p in people if all(y <= t or x >= t + need for x, y in busy.get((p, d), []))]
                if len(who) == i: free = (t, who); break
            if free: out.append(f"{d} {F(free[0])}-{F(free[0] + need)} {'all' if i == len(people) else ' '.join(sorted(free[1]))}"); break
        else: out.append(f"{d} none")
    mins = {p: 0 for p in people}
    for (p, d), l in busy.items():
        end = 0
        for x, y in sorted(l): mins[p] += max(0, y - max(x, end)); end = max(end, y)
    return "\n".join(out + [f"{p} {mins[p] // 60}h{mins[p] % 60:02}" for p in sorted(people, key=lambda p: (-mins[p], p))])
def slotsgen():
    D = ["mon", "tue", "wed", "thu", "fri"]; ls = [f"09:00 {C(['12:00', '17:00', '13:30'])} {C([30, 45, 60, 90, 120])}"]
    for _ in range(R.randint(3, 14)):
        i, j = sorted(R.sample(range(5), 2)); x = R.randint(16, 32) * 30; y = x + R.randint(1, 12) * C([15, 30]); F = lambda m: f"{m // 60:02}:{m % 60:02}"
        ls.append(f"{C(['ann', 'bob', 'cy'])} {C(['daily', D[i], D[j], D[i] + '-' + D[j], D[i] + ',' + D[j]])} {F(x)}-{F(y)} {C(['standup', 'lunch with team', 'review 2'])}")
    return "\n".join(ls) + "\n"

# ---- a scheduler ----
def sched(inp):
    ls = inp.splitlines(); q = int(ls[0]); jobs = []
    for l in ls[1:]:
        n, arr, pri, *acts = l.split(); jobs.append([n, int(arr), int(pri), [(a[0], int(a[1:])) for a in acts], 0])
    t = 0; ready = []; waiting = [(j[1], i) for i, j in enumerate(jobs)]; log = []; done = []; idle = 0
    def wake():
        for w in sorted(w for w in waiting if w[0] <= t): waiting.remove(w); ready.append(w[1])
    wake()
    while ready or waiting:
        if not ready: n = min(w[0] for w in waiting); idle += n - t; t = n; wake(); continue
        i = max(ready, key=lambda k: jobs[k][2]); ready.remove(i); j = jobs[i]
        k, left = j[3][0]
        if k == "w": j[3].pop(0); (waiting.append((t + left, i)) if left else ready.append(i)) if j[3] else done.append((t, i)); wake(); continue
        r = min(q, left); start = t; t += r; wake()
        if log and log[-1][0] == j[0] and log[-1][2] == start: log[-1][2] = t
        else: log.append([j[0], start, t])
        if r < left: j[3][0] = (k, left - r); ready.append(i)
        else:
            j[3].pop(0)
            if j[3]: ready.append(i)
            else: done.append((t, i))
    out = [f"{n} {a}-{b}" for n, a, b in log]
    out += [f"{jobs[i][0]} done {t0} took {t0 - jobs[i][1]}" for t0, i in sorted(done)]
    return "\n".join(out + [f"idle {idle}"])
def schedgen():
    ls = [str(R.randint(1, 5))]
    for i, n in enumerate(R.sample(["init", "web", "db", "log", "cron", "ssh"], R.randint(2, 5))):
        ls.append(f"{n} {R.randint(0, 8)} {R.randint(1, 3)} " + " ".join(f"{'cw'[k % 2]}{R.randint(1, 7)}" for k in range(R.randint(1, 5))))
    return "\n".join(ls) + "\n"

# ---- text tables ----
def table(inp):
    import textwrap
    ls = inp.split("\n"); spec = ls[0].split(); rows = [[c.strip() for c in l.split("|")] for l in ls[1:] if l]
    cols = [(s[0], int(s[1:]) if len(s) > 1 else 0) for s in spec]; n = len(cols)
    rows = [(r + [""] * n)[:n] for r in rows]
    def wrap(s, w):
        if not w: return [s]
        o = [""]
        for x in s.split():
            while True:
                room = w - len(o[-1]) - (1 if o[-1] else 0)
                if len(x) <= room: o[-1] += (" " if o[-1] else "") + x; break
                if o[-1]: o.append(""); continue
                o[-1] = x[:w]; x = x[w:]; o.append("")
        return o
    cells = [[wrap(c, cols[i][1]) for i, c in enumerate(r)] for r in rows]
    ws = [max(len(l) for r in cells for l in r[i]) for i in range(n)]
    rule = "+" + "+".join("-" * (w + 2) for w in ws) + "+"; out = [rule]
    def put(s, w, a): g = w - len(s); return s + " " * g if a == "l" else " " * g + s if a == "r" else " " * (g // 2) + s + " " * (g - g // 2)
    for k, r in enumerate(cells):
        for i in range(max(map(len, r))): out.append("|" + "|".join(" " + put(c[i] if i < len(c) else "", ws[j], cols[j][0]) + " " for j, c in enumerate(r)) + "|")
        if k == 0: out.append(rule)
    return "\n".join(out + ([rule] if len(cells) > 1 else []))
def tablegen():
    n = R.randint(2, 4); W = ["a", "of", "tea", "word", "longer", "extraordinary", "12", "3.50", "x-y"]
    ls = [" ".join(C("lrc") + C(["", "", str(R.randint(4, 12))]) for _ in range(n)), " | ".join(C(["name", "qty", "price each", "notes on it"]) for _ in range(n))]
    for _ in range(R.randint(0, 5)): ls.append(" | ".join(" ".join(C(W) for _ in range(R.randint(0, 5))) for _ in range(max(1, n + C([0, 0, 0, -1, 1])))) or "x")
    return "\n".join(ls) + "\n"

T4 = {
 "lisp": (lisp, lispgen, "A Lisp interpreter, one form per line. Atoms are integers and names (any characters except spaces and parentheses). `(def NAME EXPR)` sets a global and prints nothing; it may refer to itself inside a function. Any other line prints its value. Forms: `(if C A B)` (only `#f` counts as false), `(fn (P ...) BODY)` a closure with lexical scope, `(let NAME EXPR BODY)`, otherwise a call: the function is evaluated first, then the arguments left to right. Built-in functions: `+ - * < =` (two integers; the last two give a boolean), `list` (any number), `head tail empty` (one list), `cons` (value, list). Printing: integers, `#t`, `#f`, lists as `(1 2 (3))` and `()`, any function as `<fn>`. Errors end the line and print `error: ` and one of: `unbound NAME`; `not a function` (the arguments are evaluated before this is noticed); `arity` (wrong number of arguments, checked before types); `type` (not integers for `+ - * < =`, booleans are not integers; not a list where one is needed); `empty` (`head` or `tail` of an empty list). Values fit in 64 bits."),
 "md": (md, mdgen, "Convert a small Markdown to HTML. Outside code blocks every line is first stripped of spaces at both ends. Blocks: a line that is exactly three backticks starts a code block that ends at the next such line (or at the end of the input); it prints `<pre>` + its lines as they are, joined by newlines, + `</pre>`. A line of 1 to 3 `#` followed by a space is a heading: `<h1>text</h1>` (text stripped). A line starting with `- ` is a list item (text after it, stripped); following items join the same list, printed as `<ul>`, one `<li>text</li>` per line, `</ul>`. An empty line ends the current paragraph or list. Any other line continues the last item if a list is open (joined with one space), else the current paragraph (`<p>text</p>`, lines joined with one space). Headings, code blocks and list items end an open paragraph; headings and code blocks end an open list. Inline, scanning left to right in headings, items and paragraphs: a backtick with a later backtick: `<code>raw text</code>`; `**` with a later `**`: `<b>inline text</b>`; `[` with a later `](` and after that a `)`: `<a href=\"url\">inline text</a>`, taking the first of each. Anything else is itself. `& < >` become `&amp; &lt; &gt;` everywhere, also in urls and code."),
 "shell": (shell, shellgen, "Simulate a file system with directories and files that only have a size. Start in the empty root. Paths are absolute or relative and may hold `.` and `..` (`..` of the root is the root); paths are resolved as text first, so `nope/../a` is `a`. Commands: `pwd`; `cd P` (`cd: no such directory`); `mkdir P` (`mkdir: exists`, else `mkdir: no parent` if the directory above is missing or a file); `write P SIZE` creates or replaces a file (`write: is a directory`, `write: no parent`); `ls [P]` prints the sorted names separated by spaces, directories with a `/` after them, `(empty)` for none, `NAME SIZE` for a file, or `ls: not found`; `du [P]` prints the total size of a file or directory, or `du: not found`; `rm P` removes a file or a whole directory (`rm: not found`; `rm: in use` for a directory that is or contains the current one); `mv A B` moves A to B, or into B if B is an existing directory: after `mv: not found`, that target decides: `mv: in use` if it is A or inside A, or if A is a directory that is or contains the current one; then `mv: no parent`; then `mv: exists` if the target exists; `find P TEXT` prints the absolute path of everything below P whose name contains TEXT, a directory before its contents, names in sorted order (`find: no such directory`). Names sort by bytes."),
 "poker": (poker, pokergen, "Each line: five board cards, then ` | NAME card card` for each player. Cards are rank `23456789TJQKA` and suit `shdc`. Each player's hand is the best five of the seven cards by the usual poker ranking (ace also counts as 1 in the straight A-2-3-4-5, which is the lowest straight; suits do not rank). Print the names of all winners in input order separated by spaces, then `: ` and the kind: `high card`, `pair`, `two pair`, `three of a kind`, `straight`, `flush`, `full house`, `four of a kind`, `straight flush`."),
 "ledger": (ledger, ledgergen, "Accounts with amounts in units and cents (`7`, `7.5` and `7.05` are valid). `open N` (`error: account exists`); `close N` (`error: no account N`, or `error: balance is 1.50` if not 0); `deposit N X`; `withdraw N X`; `transfer A B X` takes X plus a fee of 0.5% (rounded up to a whole cent) from A, gives X to B, and the fee to the account `bank`, which is created if it does not exist, even by a fee of 0 (if A or B is missing: `error: no account ` and the first missing one; A may equal B). Withdrawals and transfers that A cannot pay print `error: insufficient funds`. `begin` starts a transaction, which may be nested; `commit` keeps the changes since the matching `begin` (as part of the enclosing transaction if there is one), `rollback` undoes them, both `error: no transaction` if there is none. `show` prints `name=0.00` for all accounts separated by `, `, by balance from high to low, then by name, or `nothing` if there are none. A failed command changes nothing."),
 "slots": (slots, slotsgen, "First line: start and end of the working day and a meeting length in minutes. Then one appointment per line: person, days, `HH:MM-HH:MM`, a title (may contain spaces). Days are `daily`, or a comma-separated list of `mon tue wed thu fri` and ranges like `mon-wed`. For each of the five days find the meeting that suits the most people, and among those the earliest start (to the minute); it must lie within the working day; a person is free if none of their appointments overlaps it (touching is fine). Print `mon 09:30-10:15 all`, or instead of `all` the names of the free people sorted and separated by spaces if not everybody is free, or `mon none` if there is no time at which anybody is free that long, or the meeting is longer than the working day. Everybody who has an appointment on any day counts as a person. Then for each person, most busy first and then by name, the total time they are busy in the week, counting overlapping appointments once and also outside the working day: `ann 6h05`."),
 "sched": (sched, schedgen, "Simulate one processor. First line: the time slice q. Then jobs: name, arrival time, priority, then actions `cN` (compute N units) or `wN` (wait N units), in order; computing comes first and they alternate. Among ready jobs the highest priority runs; among equals the one that has been ready longest (first in, first out). A job runs for at most q units, or until its compute action ends, and is not interrupted before that. When a job stops running, jobs that arrive or finish waiting up to and including that moment join the ready queue first (ordered by their time, then by input order), and only then the job itself, if its compute action is unfinished or it has another action. When a job whose next action is a wait is chosen, the wait starts at that moment and the next job is chosen at once; if the wait is its last action, the job is done at that moment instead. If no job is ready, time moves to the next arrival or end of a wait. Print the runs as `name from-to`, joining a run with the one before if it is the same job without a gap; then for every job `name done T took D` (D since its arrival), by time done, then input order; then `idle N`, the total time nothing was ready (time only spent waiting counts)."),
 "table": (table, tablegen, "First line: one column format per column, separated by spaces: `l`, `r` or `c` (left, right, centred) and optionally a maximum width. Each further line is a row of cells separated by `|`, each stripped of spaces; missing cells are empty, extra ones are dropped. The first row is the header. In a column with a maximum width a cell is split into words (at spaces) and wrapped greedily; a word longer than the width starts on a fresh line and is cut into pieces of the width, and the next word may follow its last piece on the same line. Columns are as wide as their longest line. Print a rule like `+-----+---+` (width plus 2 per column), the header, a rule, the rows, and a final rule if there are any rows besides the header. Cells print as `| text |` padded to the width; for centred ones with an odd rest the extra space goes right; cells with fewer lines are filled with spaces below."),
}
