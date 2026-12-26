#!/usr/bin/env python3
"""Two sets of small programs (stdin -> stdout) for measuring how well an AI model writes a language.
tasks.py setup DIR LANG    write task texts, samples and a logging ./try into DIR
tasks.py grade DIR LANG    run hidden tests (generated here, never shown) and read the log
$FANG names the fang binary; SET=2 to SET=4 select the later sets."""
import sys, os, random, subprocess, collections, heapq, json, tempfile
R = random.Random(20261225)
def expr(d=0):
    if d > 3 or R.random() < .3: return str(R.randint(1, 99))
    a, b, o = expr(d + 1), expr(d + 1), R.choice("+-*/")
    s = f"{a} {o} {b}" if R.random() < .5 else f"{a}{o}{b}"
    return f"({s})" if R.random() < .5 else s
def calc(inp):
    out = []
    for line in inp.splitlines():
        toks = []; i = 0
        while i < len(line):
            if line[i].isdigit():
                j = i
                while j < len(line) and line[j].isdigit(): j += 1
                toks.append(int(line[i:j])); i = j
            else:
                if line[i] != ' ': toks.append(line[i])
                i += 1
        p = [0]
        def atom():
            t = toks[p[0]]; p[0] += 1
            if t == '(': v = add(); p[0] += 1; return v
            if t == '-': return -atom()
            return t
        def mul():
            v = atom()
            while p[0] < len(toks) and toks[p[0]] in ('*', '/'):
                o = toks[p[0]]; p[0] += 1; w = atom()
                if o == '*': v *= w
                else:
                    if w == 0: raise ZeroDivisionError
                    q = abs(v) // abs(w); v = q if (v < 0) == (w < 0) else -q
            return v
        def add():
            v = mul()
            while p[0] < len(toks) and toks[p[0]] in ('+', '-'):
                o = toks[p[0]]; p[0] += 1; w = mul(); v = v + w if o == '+' else v - w
            return v
        try: out.append(str(add()))
        except ZeroDivisionError: out.append("ERR")
    return "\n".join(out)
def words(inp):
    k, text = inp.split("\n", 1)
    w = "".join(c.lower() if c.isascii() and c.isalpha() else " " for c in text).split()
    return "\n".join(f"{a} {n}" for a, n in sorted(collections.Counter(w).items(), key=lambda t: (-t[1], t[0]))[:int(k)])
def ints(inp): return [list(map(int, l.split())) for l in inp.splitlines()]
def paths(inp):
    (n, m, s), *es = ints(inp); g = [[] for _ in range(n)]
    for a, b, w in es: g[a].append((b, w))
    d = [None] * n; q = [(0, s)]
    while q:
        x, u = heapq.heappop(q)
        if d[u] is not None: continue
        d[u] = x
        for v, w in g[u]: heapq.heappush(q, (x + w, v))
    return " ".join(str(-1 if x is None else x) for x in d)
def lru(inp):
    ls = inp.splitlines(); cap = int(ls[0]); c = collections.OrderedDict(); out = []
    for l in ls[1:]:
        p = l.split()
        if p[0] == "get":
            if p[1] in c: c.move_to_end(p[1]); out.append(c[p[1]])
            else: out.append("miss")
        else:
            c[p[1]] = p[2]; c.move_to_end(p[1])
            if len(c) > cap: c.popitem(last=False)
    return "\n".join(out)
def csvsum(inp):
    import csv, io
    rows = list(csv.reader(io.StringIO(inp)))
    i = rows[0].index("amount")
    return f"{sum(int(r[i]) for r in rows[1:])}\n{max((r[0] for r in rows[1:]), key=len)}"
def merge(inp):
    xs = sorted(ints(inp)); out = []
    for a, b in xs:
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return "\n".join(f"{a} {b}" for a, b in out)
def bigmul(inp):
    a, b = inp.split(); return str(int(a) * int(b))
def depth(inp):
    out = []
    for l in inp.splitlines():
        try: v = json.loads(l, object_pairs_hook=lambda ps: [v for _, v in ps])
        except Exception: out.append("INVALID"); continue
        f = lambda v: 1 + max(map(f, v), default=0) if isinstance(v, list) else 0
        out.append(str(f(v)))
    return "\n".join(out)
def edit(inp):
    a, b = inp.split("\n")[:2]; d = list(range(len(b) + 1))
    for i, x in enumerate(a):
        p = d; d = [i + 1]
        for j, y in enumerate(b): d.append(min(p[j] + (x != y), p[j + 1] + 1, d[j] + 1))
    return str(d[-1])
def topo(inp):
    ls = inp.splitlines(); names = set(); g = collections.defaultdict(set); deg = collections.Counter()
    for l in ls:
        a, *ds = l.replace(":", " ").split(); names.add(a)
        for x in ds:
            names.add(x)
            if a not in g[x]: g[x].add(a); deg[a] += 1
    q = [n for n in names if deg[n] == 0]; heapq.heapify(q); out = []
    while q:
        n = heapq.heappop(q); out.append(n)
        for m in g[n]:
            deg[m] -= 1
            if deg[m] == 0: heapq.heappush(q, m)
    return " ".join(out) if len(out) == len(names) else "CYCLE"
def kv(inp):
    st = [{}]; out = []
    for l in inp.splitlines():
        p = l.split()
        if p[0] == "SET": st[-1][p[1]] = p[2]
        elif p[0] == "DEL": st[-1][p[1]] = None
        elif p[0] == "GET":
            for f in reversed(st):
                if p[1] in f: break
            out.append(f.get(p[1]) or "NULL")
        elif p[0] == "BEGIN": st.append({})
        elif len(st) == 1: out.append("NO TRANSACTION")
        elif p[0] == "ROLLBACK": st.pop()
        else: t = st.pop(); st[-1].update(t)
    return "\n".join(out)
def life(inp):
    ls = inp.splitlines(); h, w, n = map(int, ls[0].split()); g = [[c == '#' for c in l] for l in ls[1:]]
    for _ in range(n):
        g = [[(k := sum(g[(y + a) % h][(x + b) % w] for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)) == 3 or k == 2 and g[y][x] for x in range(w)] for y in range(h)]
    return "\n".join("".join(".#"[c] for c in r) for r in g)
def graph():
    n, m = R.randint(1, 12), R.randint(0, 30)
    return f"{n} {m} {R.randrange(n)}\n" + "".join(f"{R.randrange(n)} {R.randrange(n)} {R.randint(0, 50)}\n" for _ in range(m))
def js(d=0):
    r = R.random()
    if d > 4 or r < .4: return R.choice(["1", "-2.5e3", "true", "false", "null", '"a\\"b"', '"[{"', '""', "0"])
    if r < .7: return "[" + ",".join(js(d + 1) for _ in range(R.randint(0, 3))) + "]"
    return "{" + ", ".join(f'"{R.choice("abc")}": {js(d + 1)}' for _ in range(R.randint(0, 3))) + "}"
def broken():
    s = js(1)
    if R.random() < .5: return s
    i = R.randrange(len(s) + 1); return s[:i] + R.choice(["]", ",", "", "{", "x", ":"]) + s[i + R.randint(0, 1):] or "["
W = "the a cat sat on mat Dog dog's The end-of x9y cat".split(" ")
def cmds():
    out = []
    for _ in range(R.randint(1, 30)):
        c = R.choice(["SET", "SET", "GET", "GET", "DEL", "BEGIN", "COMMIT", "ROLLBACK"]); k = R.choice("abc")
        out.append({"SET": f"SET {k} {R.randint(1, 99)}", "GET": f"GET {k}", "DEL": f"DEL {k}"}.get(c, c))
    return "\n".join(out + ["GET a"]) + "\n"
def deps():
    n = R.randint(1, 7); ns = R.sample("app core db net ui log zip aux".split(), n); out = []
    for i, a in enumerate(ns): out.append(f"{a}: " + " ".join(R.sample(ns[:i], R.randint(0, i)) + ([R.choice(ns)] if R.random() < .08 else [])))
    R.shuffle(out); return "\n".join(x.strip() for x in out) + "\n"
def rows():
    f = lambda: R.choice(["Ann", '"Bob, Jr"', '"say ""hi"""', "x", '"line\nbreak"', "", '"q,""w"",e"', "Christopher"])
    ks = R.sample(["amount", "city", "note"], 3)
    return "name," + ",".join(ks) + "\n" + "".join(f() + "," + ",".join(str(R.randint(-500, 500)) if k == "amount" else f() for k in ks) + "\n" for _ in range(R.randint(1, 8)))
def grid():
    h, w = R.randint(1, 9), R.randint(1, 9)
    return f"{h} {w} {R.randint(0, 9)}\n" + "".join("".join(R.choice(".#") for _ in range(w)) + "\n" for _ in range(h))
num = lambda: str(R.randint(0, 10 ** R.choice([1, 5, 30, 200])))
T = {
 "calc": (calc, lambda: "".join(expr() + "\n" for _ in range(5)) + "-3 * (2 - 7)\n1/(2-2)\n", "Each input line is an integer expression with + - * / ( ), unary minus, and optional spaces. Print its value, one per line. Usual precedence, left associative, 64-bit. Division truncates toward zero. If any division by zero occurs in a line, print ERR for that line."),
 "words": (words, lambda: f"{R.randint(1, 6)}\n" + "\n".join(" ".join(R.choice(W) for _ in range(R.randint(0, 9))) for _ in range(4)) + "\n", "The first line is k. The rest is text. A word is a maximal run of ASCII letters, compared in lower case. Print the k most frequent words as `word count`, most frequent first, ties in alphabetical order. Fewer than k words: print them all."),
 "paths": (paths, graph, "First line: n m s. Then m lines `a b w`: a directed edge a->b with weight w >= 0. Nodes are 0..n-1. Print the shortest distance from s to every node 0..n-1 on one line separated by spaces, -1 if unreachable."),
 "lru": (lru, lambda: f"{R.randint(1, 4)}\n" + "".join(R.choice([f"get {R.choice('abcdef')}\n", f"put {R.choice('abcdef')} {R.randint(0, 99)}\n"]) for _ in range(30)) + "get a\n", "Simulate a least-recently-used cache. First line: capacity >= 1. Then lines `put key value` and `get key`. A put (also of an existing key) and a successful get make the key most recent. When over capacity, drop the least recent key. For each get print the value or `miss`."),
 "csv": (csvsum, rows, "Input is CSV with a header row. Fields may be quoted with double quotes; a quoted field may contain commas, newlines, and doubled quotes (\"\" means one quote). Print the sum of the integer column called `amount`. Then print the unquoted first field of the data row whose first field is longest (in bytes; the earliest wins ties)."),
 "merge": (merge, lambda: "".join(f"{a} {a + R.randint(0, 9)}\n" for a in (R.randint(-40, 40) for _ in range(R.randint(1, 12)))), "Each line is an interval `a b` with a <= b, in any order. Merge intervals that overlap or share an endpoint and print the result sorted by start, one `a b` per line. (1 2 and 3 4 stay separate.)"),
 "bigmul": (bigmul, lambda: num() + "\n" + num() + "\n", "Two lines, each a non-negative decimal integer of up to 1000 digits. Print their product with no leading zeros."),
 "depth": (depth, lambda: "".join(broken().replace("\n", "") + "\n" for _ in range(8)), "Each line should be one JSON value (standard JSON: objects, arrays, strings with backslash escapes, numbers, true, false, null; spaces between tokens allowed). If the line is not valid JSON print INVALID, otherwise print its nesting depth: 0 for a plain value, 1 for [] or {}, 2 for [[1]] and so on."),
 "edit": (edit, lambda: "".join("".join(R.choice("abc") for _ in range(R.randint(0, 40))) + "\n" for _ in range(2)), "Two lines, each possibly empty. Print their Levenshtein distance (insert, delete, substitute, cost 1 each)."),
 "topo": (topo, deps, "Each line is `name: dep dep ...` (perhaps no deps). Print all names, including those only mentioned as deps, on one line separated by spaces, so that every name comes after its deps; whenever several names are possible next, take the alphabetically smallest. If impossible print CYCLE."),
 "kv": (kv, cmds, "A key-value store with nested transactions. Commands, one per line: `SET k v`, `GET k` (prints the value or NULL), `DEL k`, `BEGIN`, `COMMIT` (applies the innermost open transaction to the one around it), `ROLLBACK` (discards the innermost one). COMMIT or ROLLBACK with none open prints NO TRANSACTION."),
 "life": (life, grid, "First line: h w n. Then h rows of w characters, # alive and . dead. Print the grid after n generations of Conway's Game of Life on a torus (edges wrap around; on very small grids the same cell may be counted as a neighbour more than once, one time per direction)."),
}

# ---- second set: written after the language was changed in response to the first ----
def factor(inp):
    out = []
    for l in inp.split():
        n = int(l); r = []; p = 2
        while p * p <= n:
            e = 0
            while n % p == 0: n //= p; e += 1
            if e: r.append(f"{p}^{e}" if e > 1 else str(p))
            p += 1
        if n > 1: r.append(str(n))
        out.append(" * ".join(r))
    return "\n".join(out)
def roman(inp):
    V = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)
    P = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    def to(n):
        s = ""
        for v, r in P:
            while n >= v: s += r; n -= v
        return s
    out = []
    for l in inp.split():
        if l.isdigit(): out.append(to(int(l)))
        else: out.append(str(sum(-V[a] if V[a] < V[b] else V[a] for a, b in zip(l, l[1:] + l[-1]))))
    return "\n".join(out)
def unpack(inp):
    st = [["", 1]]; k = 0
    for c in inp.strip():
        if c.isdigit(): k = k * 10 + int(c)
        elif c == "[": st.append(["", k]); k = 0
        elif c == "]": s, n = st.pop(); st[-1][0] += s * n
        else: st[-1][0] += c
    return st[0][0]
def packed(d=0):
    return "".join(R.choice("abcxyz") if R.random() < .6 or d > 2 else f"{R.randint(0, 12)}[{packed(d + 1)}]" for _ in range(R.randint(1, 4)))
def spiral(inp):
    m = ints(inp)[1:]; out = []
    while m: out += m.pop(0); m = [list(r) for r in zip(*m)][::-1]
    return " ".join(map(str, out))
def matrix():
    h, w = R.randint(1, 6), R.randint(1, 6)
    return f"{h} {w}\n" + "".join(" ".join(str(R.randint(-9, 99)) for _ in range(w)) + "\n" for _ in range(h))
def knap(inp):
    (n, c), *it = ints(inp); d = [0] * (c + 1)
    for w, v in it:
        for x in range(c, w - 1, -1): d[x] = max(d[x], d[x - w] + v)
    return str(d[c])
def anagrams(inp):
    g = {}
    for w in inp.split(): g.setdefault("".join(sorted(w)), []).append(w)
    return "\n".join(sorted(" ".join(sorted(set(v))) for v in g.values()))
def mines(inp):
    g = inp.splitlines(); h, w = len(g), len(g[0])
    return "\n".join("".join("*" if g[y][x] == "*" else str(sum(g[b][a] == "*" for a in range(max(0, x - 1), min(w, x + 2)) for b in range(max(0, y - 1), min(h, y + 2))) or ".") for x in range(w)) for y in range(h))
def dates(inp):
    import datetime
    out = []
    for l in inp.splitlines():
        a, b = (datetime.date.fromisoformat(x) for x in l.split())
        out.append(f"{(b - a).days} {b.strftime('%A')}")
    return "\n".join(out)
def date(): return f"{R.randint(1600, 2500):04}-{R.randint(1, 12):02}-{R.randint(1, 28):02}"
def islands(inp):
    c = {(y, x) for y, l in enumerate(inp.splitlines()) for x, k in enumerate(l) if k == "#"}; sz = []
    while c:
        q = [c.pop()]; n = 0
        while q:
            y, x = q.pop(); n += 1
            for p in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if p in c: c.remove(p); q.append(p)
        sz.append(n)
    return f"{len(sz)} {max(sz, default=0)}"
def cells(ch, p):
    h, w = R.randint(1, 9), R.randint(1, 9)
    return "".join("".join(ch if R.random() < p else "." for _ in range(w)) + "\n" for _ in range(h))
def wrap(inp):
    k, t = inp.split("\n", 1); k = int(k); out = []; cur = ""
    for w in t.split():
        if cur and len(cur) + 1 + len(w) > k: out.append(cur); cur = w
        else: cur = cur + " " + w if cur else w
    return "\n".join(f"{l:>{k}}" for l in out + [cur])
def vm(inp):
    code = [l.split() for l in inp.splitlines()]; st = []; out = []; pc = steps = 0
    while pc < len(code):
        steps += 1
        if steps > 10000: out.append("LIMIT"); break
        o, *a = code[pc]; pc += 1
        need = dict(push=0, jmp=0, print=1, dup=1, pop=1, jz=1).get(o, 2)
        if len(st) < need: out.append("UNDERFLOW"); break
        if o == "push": st.append(int(a[0]))
        elif o == "pop": st.pop()
        elif o == "dup": st.append(st[-1])
        elif o == "print": out.append(str(st.pop()))
        elif o == "jmp": pc = int(a[0])
        elif o == "jz": pc = int(a[0]) if st.pop() == 0 else pc
        else:
            y, x = st.pop(), st.pop()
            if o == "swap": st += [y, x]
            else: st.append((x + y if o == "add" else x - y if o == "sub" else x * y) % 1000003)
    return "\n".join(out)
def code():
    if R.random() < .4:
        n = R.randint(1, 9)
        return f"push {n}\ndup\nprint\npush 1\nsub\ndup\njz 8\njmp 1\npush {R.randint(0, 99)}\nprint\n"
    n = R.randint(3, 14); out = []
    for i in range(n):
        o = R.choice("push push push push dup add sub mul print swap pop jz jmp".split())
        out.append(o + (f" {R.randint(0, 99)}" if o == "push" else f" {R.randint(0, n)}" if o[0] == "j" else ""))
    return "\n".join(out) + "\n"
T2 = {
 "factor": (factor, lambda: "".join(f"{R.choice([R.randint(2, 99), R.randint(2, 10**6), R.randint(2, 10**11), 2**R.randint(1, 40)])}\n" for _ in range(5)), "Each line is an integer n, 2 <= n <= 10^12. Print its prime factorization in increasing order like `2^3 * 5 * 7^2` (no `^1`)."),
 "roman": (roman, lambda: "".join((str(n) if R.random() < .5 else roman(str(n))) + "\n" for n in (R.randint(1, 3999) for _ in range(6))), "Each line is either a decimal number from 1 to 3999 or a Roman numeral in standard form (IV, IX, XL, XC, CD, CM). Convert each to the other notation."),
 "unpack": (unpack, lambda: packed() + "\n", "One line of lower-case letters and groups `n[...]`, meaning the content repeated n times (n >= 0, may have several digits); groups can nest. Print the expanded text (possibly empty)."),
 "spiral": (spiral, matrix, "First line: h w. Then h rows of w integers. Print all of them on one line separated by spaces in clockwise spiral order starting at the top left, going right first."),
 "knap": (knap, lambda: (lambda n: f"{n} {R.randint(0, 60)}\n" + "".join(f"{R.randint(1, 30)} {R.randint(0, 90)}\n" for _ in range(n)))(R.randint(1, 12)), "First line: n c. Then n lines `weight value`. Each item can be taken at most once. Print the greatest total value with total weight at most c."),
 "anagrams": (anagrams, lambda: " ".join("".join(R.choice("abc") for _ in range(R.randint(1, 3))) for _ in range(12)) + "\n", "Words separated by whitespace. Group the words that are anagrams of each other. Print one group per line: its distinct words in alphabetical order separated by spaces. Sort the lines alphabetically as whole strings (byte order)."),
 "mines": (mines, lambda: cells("*", .25), "A minefield of `*` and `.` in equal-length rows. Print the same grid with every `.` replaced by the number of mines in its up to 8 neighbours, leaving `.` where that is 0."),
 "dates": (dates, lambda: "".join(f"{date()} {date()}\n" for _ in range(5)), "Each line has two dates `YYYY-MM-DD YYYY-MM-DD` in the Gregorian calendar. Print the number of days from the first to the second (may be negative) and the English weekday name of the second, like `-3 Monday`."),
 "islands": (islands, lambda: cells("#", .5), "A grid of `#` (land) and `.` (water). Cells touching up, down, left or right belong to the same island. Print the number of islands and the size of the largest, e.g. `3 7`. No land: `0 0`."),
 "wrap": (wrap, lambda: f"{R.randint(9, 24)}\n" + "\n".join(" ".join(R.choice(W) for _ in range(R.randint(1, 7))) for _ in range(3)) + "\n", "First line: width k. The rest is text; words are separated by any whitespace including newlines. Fill lines greedily with words separated by single spaces, at most k characters per line (no word is longer than k), and print each line right-aligned to width k by padding with spaces on the left."),
 "vm": (vm, code, "Run a program for a stack machine, one instruction per line, numbered from 0: `push n`, `pop`, `dup`, `swap`, `add`, `sub`, `mul`, `print` (pops), `jmp i`, `jz i` (pops, jumps if it was 0). For add/sub/mul with y popped first and then x, push x+y, x-y or x*y modulo 1000003, always in 0..1000002. print writes one number per line. An instruction lacking operands on the stack prints UNDERFLOW and stops. The program ends when the instruction number reaches the end; a jump to the end is fine. Before executing instruction number 10001 print LIMIT and stop."),
}
if os.environ.get("SET") == "2": T = T2
if os.environ.get("SET") == "3": sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from tasks3 import T3 as T
if os.environ.get("SET") == "4": sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from tasks4 import T4 as T
EXT = {"fang": "fang", "rust": "rs"}
def tests(name, n=40):
    f, g, _ = T[name]; return [(i, f(i)) for i in (g() for _ in range(n))]
def build(lang, src, exe):
    cmd = [os.environ["FANG"], "build", "--dev", src, "-o", exe] if lang == "fang" else ["rustc", "--edition", "2024", "-C", "overflow-checks=on", src, "-o", exe]
    return subprocess.run(cmd, capture_output=True, text=True)
def runs(exe, i):
    try: r = subprocess.run([exe], input=i, capture_output=True, text=True, timeout=5); return r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired: return "", "timeout", -1
norm = lambda s: "\n".join(l.rstrip() for l in s.rstrip().splitlines())
if __name__ == "__main__":
    mode, d, lang = sys.argv[1:4]; ts = {n: tests(n) for n in T}; ext = EXT[lang]
    if mode == "setup":
        os.makedirs(d, exist_ok=True)
        with open(f"{d}/TASKS.md", "w") as f:
            f.write(f"# Tasks\n\nFor each task write `NAME.{ext}`: a program that reads standard input and writes standard output.\n`./try NAME` builds it and runs the sample. Samples do not cover every case; hidden tests do.\n\n")
            for n in T: i, o = ts[n][0]; f.write(f"## {n}\n\n{T[n][2]}\n\nSample input:\n```\n{i}```\nSample output:\n```\n{o}\n```\n\n")
        for n in T: open(f"{d}/{n}.in", "w").write(ts[n][0][0]); open(f"{d}/{n}.out", "w").write(ts[n][0][1] + "\n")
        open(f"{d}/try", "w").write(f"""#!/bin/sh
cd "$(dirname "$0")"; cp "$1.{ext}" "$1.$(ls $1.*.sub 2>/dev/null | wc -l).{ext}.sub" 
if {'"' + os.environ.get("FANG", "") + '" build --dev' if lang == "fang" else "rustc --edition 2024 -C overflow-checks=on"} "$1.{ext}" -o "$1.exe"; then
  echo "$1 built" >> log; timeout 5 "./$1.exe" < "$1.in" > "$1.got"; rc=$?
  if diff "$1.got" "$1.out" > "$1.diff"; then echo "sample ok"; else echo "sample WRONG (exit $rc), yours < > expected"; cat "$1.diff"; fi
else echo "$1 failed" >> log; fi
""")
        os.chmod(f"{d}/try", 0o755)
    else:
        log = [l.split() for l in open(f"{d}/log")] if os.path.exists(f"{d}/log") else []; tot = collections.Counter()
        tmp = tempfile.mkdtemp()
        for n in T:
            mine = [s for m, s in log if m == n]; good = 0; first = 0; why = ""
            def score(src):
                r = build(lang, src, f"{tmp}/x")
                if r.returncode: return 0, "does not build"
                k = 0; w = ""
                for i, o in ts[n]:
                    g, e, rc = runs(f"{tmp}/x", i)
                    if norm(g) == norm(o): k += 1
                    elif not w: w = f"in={i!r} want={o!r} got={g!r} {e[:200]!r}"
                return k, w
            p = f"{d}/{n}.{ext}"
            if os.path.exists(p): good, why = score(p)
            q = f"{d}/{n}.0.{ext}.sub"
            if os.path.exists(q):
                import shutil; shutil.copy(q, f"{tmp}/f.{ext}"); first, _ = score(f"{tmp}/f.{ext}")
            tot["final"] += good == 40; tot["first_build"] += mine[:1] == ["built"]; tot["first_all"] += first == 40; tot["builds"] += len(mine)
            print(f"{n:8} final {good:2}/40  first try {'built' if mine[:1] == ['built'] else 'failed':6} {first:2}/40  builds {len(mine)}  {why[:300]}")
        print(lang, dict(tot))
