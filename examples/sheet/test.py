#!/usr/bin/env python3
"""Random sheets, computed by the program and by Python. usage: test.py ./fang [SHEETS]"""
import csv, io, math, os, random, subprocess, sys, tempfile
fang, many = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 150
R = random.Random(20261226); COLS, ROWS = 6, 30
class Bad(Exception): pass

def num(v):
    if v is None: return 0.0
    if isinstance(v, bool): return float(v)
    if isinstance(v, str):
        try: return float(v.strip())
        except ValueError: raise Bad('#VALUE!')
    return v
def fin(x):
    if isinstance(x, complex) or x != x or abs(x) == math.inf: raise Bad('#NUM!')
    return x
def text(v): return '' if v is None else ('TRUE' if v else 'FALSE') if isinstance(v, bool) else v
def flat(args):
    for a in args:
        if isinstance(a, list): yield from ((x, True) for x in a)
        else: yield a, False
def numbers(args):
    out = []
    for x, area in flat(args):
        if isinstance(x, Bad): raise x
        if area: out += [x] if isinstance(x, float) else []
        elif x is not None: out.append(num(x))
    return out
def power(a, b):
    try: return fin(a ** b)
    except (ZeroDivisionError, OverflowError): raise Bad('#NUM!')
def div(a, b):
    if b == 0: raise Bad('#DIV/0!')
    return fin(a / b)
def kind(a, b): return 2 if isinstance(a, bool) else 1 if isinstance(a, str) else 0 if a is not None else (0 if b is None else kind(b, None))
def order(a, b):
    ka, kb = kind(a, b), kind(b, a)
    if ka != kb: return -1 if ka < kb else 1
    x, y = (text(a).lower().encode(), text(b).lower().encode()) if ka == 1 else (num(a), num(b))
    return (x > y) - (x < y)

# an expression is a pair: its text, and a function that gives its value
def expr(depth, row, allow):
    k = R.random()
    if depth == 0 or k < .15:
        if R.random() < .5 and allow:
            c, r = R.choice(allow); s = f"{'$' * (R.random() < .2)}{chr(65 + c)}{'$' * (R.random() < .2)}{r + 1}"
            return (s.lower() if R.random() < .2 else s), lambda g: g(c, r)
        q = R.random()
        if q < .1: t = R.choice(['a', 'Bee', 'x "y"', '12', '']); return '"' + t.replace('"', '""') + '"', lambda g: t
        if q < .16: b = R.random() < .5; return str(b).upper(), lambda g: b
        x = R.choice([0, 1, 2, 3, 10, .5, 1.25, 1e3, 7.75, R.randrange(1000) / 8]); return repr(x), lambda g: float(x)
    if k < .5:
        (a, f), (b, h) = expr(depth - 1, row, allow), expr(depth - 1, row, allow); o = R.choice('+-*/^+-*')
        def go(g):
            x, y = f(g), h(g); x, y = num(x), num(y)
            return power(x, y) if o == '^' else div(x, y) if o == '/' else fin(x + y if o == '+' else x - y if o == '-' else x * y)
        return f'({a}){o}({b})', go
    if k < .58:
        (a, f), (b, h) = expr(depth - 1, row, allow), expr(depth - 1, row, allow); o = R.choice(['=', '<>', '<', '>', '<=', '>='])
        t = {'=': lambda c: c == 0, '<>': lambda c: c != 0, '<': lambda c: c < 0, '>': lambda c: c > 0, '<=': lambda c: c <= 0, '>=': lambda c: c >= 0}[o]
        return f'({a}) {o} ({b})', lambda g: t(order(f(g), h(g)))
    if k < .64: a, f = expr(depth - 1, row, allow); return f'-({a})%', lambda g: -num(f(g)) / 100
    if k < .72:
        (c, p), (a, f), (b, h) = (expr(depth - 1, row, allow) for _ in range(3))
        def go(g):
            # every part is worked out, the unused one may fail
            x = num(p(g)); return (f if x != 0 else h)(g)
        return f'IF({c},{a},{b})', go
    if k < .77: (a, f), (b, h) = expr(depth - 1, row, allow), expr(depth - 1, row, allow); return f'IFERROR({a};{b})', lambda g: attempt(f, h, g)
    if k < .9 and row > 1:
        r0, r1 = sorted((R.randrange(row), R.randrange(row))); c0, c1 = sorted((R.randrange(COLS), R.randrange(COLS)))
        cells = [(c, r) for c in range(c0, c1 + 1) for r in range(r0, r1 + 1)]; a, f = expr(0, row, allow)
        n = R.choice(['SUM', 'AVERAGE', 'MIN', 'MAX', 'COUNT', 'COUNTA', 'MEDIAN', 'STDEV', 'COUNTIF'])
        area = f'{chr(65 + c1)}{r1 + 1}:{chr(65 + c0)}{r0 + 1}' if R.random() < .1 else f'{chr(65 + c0)}{r0 + 1}:{chr(65 + c1)}{r1 + 1}'
        if n == 'COUNTIF':
            x = R.randrange(20); return f'COUNTIF({area},">{x}")', lambda g: float(sum(1 for c, r in cells if isinstance(v := soft(g, c, r), float) and v > x))
        def go(g):
            v = [[soft(g, c, r) for c, r in cells]]
            try: v.append(f(g))
            except Bad as e: v.append(e)
            if n == 'COUNT': return float(sum(1 for x, ar in flat(v) if isinstance(x, float) or not ar and x is not None and not isinstance(x, Bad) and can(x)))
            if n == 'COUNTA': return float(sum(1 for x, ar in flat(v) if x is not None and (ar or not isinstance(x, Bad))))
            xs = numbers(v)
            if n == 'SUM': return fin(sum(xs))
            if n in ('MIN', 'MAX'): return (min if n == 'MIN' else max)(xs) if xs else 0.0
            if n == 'AVERAGE': return div(sum(xs), len(xs))
            if n == 'MEDIAN':
                if not xs: raise Bad('#NUM!')
                xs.sort(); return (xs[(len(xs) - 1) // 2] + xs[len(xs) // 2]) / 2
            if len(xs) < 2: raise Bad('#DIV/0!')
            m = sum(xs) / len(xs); return fin(math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)))
        return f'{n}({area},{a})', go
    a, f = expr(depth - 1, row, allow); n = R.choice(['ABS', 'INT', 'SQRT', 'NOT', 'MOD', 'LEN'])
    if n == 'MOD':
        def go(g):
            x = num(f(g)); return x - 7 * math.floor(x / 7)
        return f'MOD({a},7)', go
    def go(g):
        v = f(g)
        if n == 'LEN':
            if not isinstance(v, (str, bool)) and v is not None: raise Skip()
            return float(len(text(v)))
        x = num(v)
        if n == 'SQRT' and x < 0: raise Bad('#NUM!')
        return x == 0 if n == 'NOT' else float({'ABS': abs, 'INT': math.floor, 'SQRT': math.sqrt}[n](x))
    return f'{n}({a})', go
class Skip(Exception): pass
def can(x):
    try: num(x); return True
    except Bad: return False
def soft(g, c, r):
    try: return g(c, r)
    except Bad as e: return e
def attempt(f, h, g):
    try: return f(g)
    except Bad: return h(g)

def main():
    checked = skipped = 0
    with tempfile.TemporaryDirectory() as d:
        exe = os.path.join(d, 'sheet'); subprocess.run([fang, 'build', '--release', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main.fang'), '-o', exe], check=True)
        for n in range(many):
            texts, value = {}, {}
            def get(c, r):
                v = value.get((c, r))
                if isinstance(v, Exception): raise v
                return v
            spots = [(c, r) for r in range(ROWS) for c in range(COLS)]
            for i, (c, r) in enumerate(spots):
                q = R.random()
                if q < .1: continue
                if q < .4: x = R.randrange(-500, 500) / R.choice([1, 1, 4]); texts[c, r], value[c, r] = repr(x), float(x)
                elif q < .5: t = R.choice(['pear', 'Fig', 'a b', 'z,"q"']); texts[c, r] = value[c, r] = t
                else:
                    t, f = expr(3, r, spots[:i]); texts[c, r] = '=' + t
                    try: v = f(get); value[c, r] = 0.0 if v is None else v
                    except (Bad, Skip) as e: value[c, r] = e
            # what depends on a skipped cell is skipped too, by the exception going through
            p, o = os.path.join(d, 'in.csv'), os.path.join(d, 'out.csv')
            with open(p, 'w', newline='') as f: csv.writer(f).writerows([[texts.get((c, r), '') for c in range(COLS)] for r in range(ROWS)])
            subprocess.run([exe, p, '--to', o], check=True); got = list(csv.reader(open(o, newline='')))
            for (c, r), want in value.items():
                g = got[r][c] if r < len(got) and c < len(got[r]) else ''
                if isinstance(want, Skip): skipped += 1; continue
                if isinstance(want, float):
                    try: x = float(g)
                    except ValueError: x = math.nan
                    ok = math.isclose(x, want, rel_tol=1e-9, abs_tol=1e-6 * 1e-3)
                else: ok = g == (str(want) if isinstance(want, Bad) else text(want))
                if not ok: sys.exit(f'sheet {n} {chr(65 + c)}{r + 1}: {texts[c, r]}\n  program {g!r}\n  python  {want!r}')
                checked += 1
    print(f'{checked} cells of {many} random sheets agree with Python ({skipped} left out)')
main()
