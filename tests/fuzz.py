#!/usr/bin/env python3
"""Differential fuzzer. Random programs full of loops, mutation and indexing are built with and
without proofs, and with both backends. Any difference is a bug in the prover or a code generator.
usage: fuzz.py FANG COUNT [SEED] [--release-every N]"""
import random, re, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2])
seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
every = int(sys.argv[5]) if len(sys.argv) > 5 else 20
tmp = tempfile.mkdtemp(prefix="fang-fuzz-")

class Gen:
    def __init__(g, seed):
        g.r = random.Random(seed); g.n = 0; g.ints = []; g.ro = []; g.sl = []; g.lists = []; g.loop = 0; g.small = []
    def fresh(g, p): g.n += 1; return f"{p}{g.n}"
    def lit(g):
        r = g.r
        return str(r.choice([0, 1, 1, 2, 3, 4, 5, 7, 8, 9, 10, -1, -2, 6, 12, r.randint(-20, 20)] + ([9223372036854775807, -9223372036854775807, 4611686018427387904] if r.random() < .05 else [])))
    def seq(g): return g.r.choice(g.sl + g.lists)
    def var(g): return g.r.choice(g.ints + g.ro)
    def e(g, d=2):
        r = g.r; k = r.random()
        if d == 0 or k < .35: return g.var() if r.random() < .7 else g.lit()
        if k < .42: return f"{g.seq()}.len"
        if k < .62: return f"({g.e(d-1)} {r.choice('+-+-+-*')} {g.e(d-1)})" if r.random() < .6 else f"({g.e(d-1)} {r.choice(['+%','-%','*%'])} {g.e(d-1)})"
        if k < .70: return f"({g.e(d-1)} {r.choice('/%')} {r.choice(['2','3','5','8', f'max({g.var()}, 1)'])})"
        if k < .75: return f"({g.e(d-1)} & {r.choice([3,7,15])})"
        if k < .78: return f"({g.var()} >> {r.choice([1,2])})"
        if k < .84: return f"{r.choice(['min','max'])}({g.e(d-1)}, {g.e(d-1)})"
        if k < .88: return f"(if {g.c(1)} {{ {g.e(d-1)} }} else {{ {g.e(d-1)} }})"
        if k < .91 and g.ints: return f"bump(mut {r.choice(g.ints)})"
        if k < .94: return f"({g.var()} as {r.choice(['u8','i16','i32','u32'])} as i64)"
        if k < .96 and g.small: return f"({r.choice(g.small)} as i64)"
        s = g.seq()
        if g.lists and r.random() < .25:
            l = r.choice(g.lists)
            return r.choice([f"{l}[grow(mut {l})]", f"{l}[drop(mut {l})]", f"sum2({l}, grow(mut {l}))", f"sum2({l}[..drop(mut {l})], {g.var()})", f"sum2({l}[drop(mut {l})..], {l}.len)", f"(if {l}.len > 0 {{ {l}[{l}.len - 1 - 0 * drop(mut {l})] }} else {{ 0 }})", f"(grow(mut {l}) + {l}.len * 3)"])
        if r.random() < .1: return f"{s}[{g.idx()}]"
        return f"(if {s}.len > 0 {{ {s}[max({g.var()}, 0) % {s}.len] }} else {{ 0 }})"
    def idx(g):
        r = g.r
        return r.choice([g.var, g.var, lambda: g.e(1), lambda: f"{g.var()} {r.choice('+-')} {r.choice([1,1,2])}", lambda: f"({g.var()} + {g.var()}) / 2", lambda: f"{g.e(1)} % {g.seq()}.len", lambda: f"{g.seq()}.len - {r.choice([1,1,2])}", lambda: f"{g.var()} * {r.choice([2,3])} + {g.var()}"])()
    def c(g, d=1):
        r = g.r
        if d and r.random() < .35: return f"{g.c(d-1)} {r.choice(['and','and','or'])} {g.c(d-1)}"
        if r.random() < .1: return f"not ({g.c(0)})"
        a = g.var() if r.random() < .8 else g.e(1)
        b = r.choice([lambda: f"{g.seq()}.len", g.lit, g.var, lambda: g.e(1), lambda: f"{g.seq()}.len - {g.lit()}"])()
        return f"({a} {r.choice(['<','<','<','<=','>','>=','==','!='])} {b})"
    def guarded(g):
        # an access protected by exactly (or almost) the right condition
        r = g.r; s = g.seq(); i = g.var(); k = r.choice([0, 0, 0, 1, 2])
        if r.random() < .4:
            # sweep an index across both ends of the sequence
            z = g.fresh("z"); ty = r.choice(["i64", "i64", "i32"]); q = r.choice([1, 1, 2])
            lo = r.choice([f"{z} >= 0", f"{z} >= {q}", f"{z} > -1", f"not ({z} < 0)"])
            hi = r.choice([f"{z} < {s}.len", f"{z} + {q} < {s}.len", f"{z} < {s}.len - {q}", f"{z} <= {s}.len - 1", f"not ({z} >= {s}.len)", f"{s}.len > {z}", f"{s}.len - {z} > {q}"])
            x = r.choice([z, z, f"{z} - {q}", f"{z} + {q}", f"{z} + {q} - 1", f"({z} + {s}.len) / 2", f"{s}.len - 1 - {z}", f"{s}.len - {z}", f"min({z}, {s}.len - 1)", f"({z} + {q}) % {s}.len", f"{z} / 2", f"({z} & 3)"])
            brk = f"if {z} >= {s}.len {{ break }}\n" if r.random() < .1 else ""
            return f"for {z} in -2..{s}.len + 3 {{\n{brk}if {lo} and {hi} {{ acc = acc *% 31 +% {s}[{x}] }}\n}}\n"
        lo = r.choice([f"{i} >= 0", f"{i} >= 0", f"{i} > -1", f"{i} >= {-k}", f"0 <= {i} + {k}"])
        hi = r.choice([f"{i} < {s}.len", f"{i} + {k} < {s}.len", f"{i} < {s}.len - {k}", f"{i} <= {s}.len - 1", f"{i} <= {s}.len", f"{i} != {s}.len"])
        x = i if r.random() < .5 else f"{i} {r.choice('+-')} {k}"
        mid = ""
        if r.random() < .5:
            m = []
            if i in g.ints: m += [f"{i} += {r.choice([1, 2, 30, -1])}", f"{i} -= 1", f"acc += bump(mut {i})", f"{i} = {g.lit()}", f"if {g.c(1)} {{ {i} += 9 }}", f"for z in 0..{r.choice([1, 2, 9])} {{ {i} += {r.choice([1, 4])} }}", f"while {i} < {r.choice([5, 20])} {{ {i} += 1 }}", f"match {g.var()} & 1 {{ 0 => {{ {i} += 11 }} else => {{ acc += 1 }} }}"]
            if s in g.lists: m += [f"shrink(mut {s})", f"if {s}.pop() != none {{ acc += 1 }}", f"{s}.clear()", f"if {g.c(1)} {{ shrink(mut {s}) }}"]
            if s[0] == "a": m += [f"{s} = [2; {r.randint(0, 6)}]", f"if {g.c(1)} {{ {s} = [2; 1] }}", f"for z in 0..2 {{ {s} = [2; {r.randint(0, 6)}] }}"]
            if m: mid = r.choice(m) + "\n"
        elif i in g.ints and r.random() < .3: hi += f" and bump(mut {i}) != 77"
        return f"if {lo} and {hi} {{\n{mid}{g.block(1, 1) if r.random() < .2 else ''}acc = acc *% 31 +% {s}[{x}]\n}}\n"
    def shaped(g):
        # loops whose safety rests on an invariant, a scaled bound or a chain of facts; often subtly wrong
        r = g.r; s = g.seq(); u = g.fresh("w"); lo, hi, m = u + "l", u + "h", u + "m"
        use = lambda x: f"acc = acc *% 31 +% {s}[{x}]\n"
        k = r.random()
        if k < .3:
            c = r.choice([2, 3, 4]); off = r.choice([0, 0, 1, c - 1, c - 1, c]); q = r.choice([0, 0, c - 1, 1])
            n = f"{s}.len / {c}" if q == 0 else f"({s}.len + {q}) / {c}"
            ix = r.choice([f"{u} * {c}", f"{c} * {u}"]) + (f" + {off}" if off else "")
            return f"for {u} in 0..{n} {{ {use(ix).strip()} }}\n"
        if k < .5:
            # a chain through a variable that is then overwritten
            j = r.choice([0, 1, 1, 2])
            return f"for {u} in 0..{s}.len {{\nvar {m} = {u} + {j}\nif {m} < {s}.len {{\nlet {hi} = {m} {r.choice(['', '+ 1', '- 1', '+ 2'])}\n{m} = {r.randint(0, 50)}\nif {hi} >= 0 {{ {use(hi).strip()} }}\n}}\n}}\n"
        up = r.choice([1, 1, 1, 0, 2]); dn = r.choice([0, 0, 0, 1, -1])
        bad = r.choice([f"{lo} = {r.choice([-1, 99])}", f"{hi} = {s}.len + 1", f"{lo} -= 1", f"{hi} += 1"])
        jump = r.choice(["", "", f"if {g.c(1)} {{\n{bad}\ncontinue\n}}\n", f"if {g.c(1)} {{\n{bad}\nbreak\n}}\n", f"if {m} == {r.randint(0, 6)} {{\n{bad}\n{r.choice(['break', 'continue'])}\n}}\n", f"if {g.c(1)} {{ {bad} }}\n"])
        after = f"if {r.choice([f'{lo} < {s}.len', f'{lo} < {hi}', f'{hi} > 0'])} {{ {use(r.choice([lo, lo, hi + ' - 1'])).strip()} }}\n"
        return (f"var {lo} = {r.choice([0, 0, 1, -1])}\nvar {hi} = {s}.len{r.choice(['', '', '', ' + 1', ' - 1'])}\n"
                f"while {lo} < {hi} {{\nif spend(mut fuel) {{ break }}\nlet {m} = {r.choice([f'({lo} + {hi}) / 2', f'({lo} + {hi}) >> 1', lo, f'{hi} - 1'])}\n{use(m)}{jump}"
                f"if {r.choice([f'{s}[{m}] < {g.lit()}', g.c(1)])} {{ {lo} = {m} + {up} }} else {{ {hi} = {m} + {dn} }}\n}}\n{after}")
    def order(g):
        # values taken before and after a call that changes the variable they came from
        r = g.r; s = g.seq(); v = r.choice(g.ints); u = g.fresh("t"); f = f"bump(mut {v})"
        if r.random() < .3:
            w = r.choice([x for x in g.sl if x[0] == "a"] or ["a0"]); at = r.choice([f"{f} & 7", f"{v} & 7", f"({v} + {f}) & 7"])
            val = r.choice([v, f"two({v}, {f}).x", f"(Two{{x: 0, y: {f}}}).y", f"{f} +% {v}", f"(if {v} >= 0 and {v} < {s}.len {{ {s}[{v}] }} else {{ 0 }})"])
            return f"if {w}.len > 0 {{ {w}[({at}) % {w}.len] {r.choice(['=', '='])} {val} }}\nif {w}.len > 0 {{ {w}[({at}) % {w}.len] = {w}[0] +% {val} }}\nfor k, z in {w} {{ acc = acc *% 7 +% z +% k }}\nif {w}.len > 0 {{ {w}[({at}) % {w}.len] += ({val}) & 1023 }}\nfor z in {w} {{ acc = acc *% 7 +% z }}\n"
        a, b = (v, f) if r.random() < .5 else (f, v)
        make = r.choice([f"Two{{x: {a}, y: {b}}}", f"Two{{y: {a}, x: {b}}}", f"two({a}, {b})", f"Two{{x: {v} + 1, y: {b}}}"])
        i = r.choice([f"{u}.x", f"{u}.y", v]); j = r.choice([i, i, f"{u}.x", f"{u}.y", v])
        n = r.choice([f"{s}.len", f"{s}.len", f"{s}.len - {v}", f"{u}.y"])
        prove = f"acc = acc +% (if {j} + {v} <= {s}.len {{ 1 }} else {{ 0 }})\n" if r.random() < .4 else ""
        return f"let {u} = {make}\nif {i} >= 0 and {i} < {n} {{\nacc = acc *% 31 +% {s}[{j}]\n{prove}}}\n"
    def maybe(g):
        # something is learned about a variable in a place that may never run, then relied on
        r = g.r; s = g.seq(); v = r.choice([x for x in g.ints if x != "acc"] or g.ints); u = g.fresh("m")
        if r.random() < .2:
            big = r.choice(["9223372036854775800", "-9223372036854775800", g.lit(), "0"]); w = g.fresh("w"); z = g.fresh("z")
            step = r.choice([1, 1, 7, 1048575, "-1"]); op = "+="
            loop = f"par for {z} in 0..{r.choice([3, 20, 400])} {{ {w} {op} {step} }}\n"
            if r.random() < .6: loop = f"for {u} in 0..{r.choice([1, 2])} {{\n{loop}}}\n"
            return f"var {w} = {big}\n{loop}if {w} {r.choice(['<', '<=', '>', '>='])} {r.choice([s + '.len', '0', '3'])} {{ acc = acc *% 31 +% {s}[{w}] }}\n"
        call = r.choice([f"need({s}, {v})", f"within({v}, {s}.len)", f"checked({v}, {s}.len)", f"need({s}, {v}) + bump(mut {v})", f"bump(mut {v})", f"[1, bump(mut {v})].len"])
        other = r.choice([g.lit(), g.var(), f"bump(mut {v})"])
        line = r.choice([f"half({g.var()}) ?? {call}", f"half({g.var()}) ?? {call}", f"half({call}) ?? {other}", f"half({g.var()}) ?? (half({g.var()}) ?? {call})",
            f"if {g.c(0)} {{ {call} }} else {{ {other} }}", f"if {g.c(1)} and {call} > {g.lit()} {{ 1 }} else {{ {other} }}", f"if {g.c(0)} or {call} > {g.lit()} {{ {other} }} else {{ 2 }}",
            f"match pick({g.var()}) {{ .One(k) => {call}, .Two(t) => {other} }}", f"match {g.var()} & 3 {{ 0 => {call}, 1 => {other}, else => 4 }}"])
        x = r.choice([v, v, v, f"{v} - 1", u])
        end = f"acc = acc *% 31 +% {s}[{x}]\n"
        half = r.choice(["", "", f"if {v} >= 0 {{ {end.strip()} }}\n", f"if {v} < {s}.len {{ {end.strip()} }}\n"])
        return f"let {u} = {line}\nacc = acc +% {u}\n{half or end}"
    def block(g, d, n=None):
        a, b, c2, e2 = len(g.ints), len(g.sl), len(g.lists), len(g.small)
        ro = len(g.ro)
        out = "".join(g.st(d) for _ in range(n or g.r.randint(1, 4)))
        del g.ints[a:], g.sl[b:], g.lists[c2:], g.small[e2:], g.ro[ro:]
        return out
    def st(g, d):
        r = g.r; k = r.random()
        if k < .06: return g.shaped()
        if k < .10: return g.order()
        if k < .13: return g.maybe()
        if k < .16: return g.guarded()
        if k < .24:
            if r.random() < .8: return g.guarded()
            return f"acc = acc *% 31 +% {g.seq()}[{g.idx()}]\n"
        if k < .31:
            v = r.choice(g.ints); return f"{v} {r.choice(['+=','-=','+=','=','='])} {g.lit() if r.random() < .5 else g.e(2)}\n"
        if k < .36:
            v = g.fresh("v"); s = f"{r.choice(['var','var','let'])} {v} = {g.e(2)}\n"
            (g.ints if s.startswith("var") else g.ro).append(v); return s
        if k < .40:
            v = g.fresh("s"); a = r.random(); o = g.seq(); x, y = g.idx(), g.idx()
            if r.random() < .8: y = f"min(max({y}, 0), {o}.len)"; x = f"min(max({x}, 0), {y})"
            sl = f"{o}[{x}..{y}]" if a < .4 else f"{o}[..{y}]" if a < .6 else f"{o}[{x}..]" if a < .8 else f"{o}[{g.ro[0]}..{g.ro[0]} + {g.lit()}]"
            g.sl.append(v); return f"let {v} = {sl}\n"
        if k < .44:
            v = g.fresh("a"); s = f"var {v} = [{g.lit()}; min(max({g.e(1)}, 0), 40)]\n"; g.sl.append(v); return s
        if k < .50 and g.lists:
            l = r.choice(g.lists)
            return r.choice([f"{l}.push({g.e(1)})\n", f"{l}.push({g.var()})\n", f"{l}.truncate({g.e(1)})\n", f"shrink(mut {l})\n", f"if {l}.pop() != none {{ acc += 1 }}\n", f"{l}.clear()\n",
                f"{l}.pop()\n", f"{l}.pop()\n", f"{l}.last()\n", f"trio(mut {r.choice(g.ints)}, {g.e(1)})\n", f"pick({g.var()}).show()\n", f"if {g.c(1)} {{ {l}.pop() }} else {{ trio(mut acc, 1) }}\n",
                f"acc = acc +% trio(mut {r.choice(g.ints)}, {g.e(1)}).b\n", f"{l} = [{g.e(1)}, {g.e(1)}]\n", f"{l} = []\n", f"match pick({g.var()}) {{ .One(v) => trio(mut acc, v), .Two(s) => {l}.pop() }}\n",
                f"if pick({g.var()}).show() {r.choice(['<','<=','>','>='])} pick({g.var()}).show() {{ acc = acc +% 3 }}\n"])
        if k < .54:
            s = r.choice([x for x in g.sl if x[0] in 'a'] or ['a0']); i = g.var(); return f"if {i} >= 0 and {i} < {s}.len {{ {s}[{i}] = {g.e(1)} }}\n"
        if k < .56:
            v = g.fresh("b"); t = r.choice(['i32','u8','u32','i16']); s = f"var {v} = ({g.var()} + {g.lit()}) as {t}\n"; g.small.append(v); return s
        if k < .58 and g.small: v = r.choice(g.small); return f"{v} {r.choice(['+=','-='])} 1\n"
        if k < .60 and len(g.sl) > 1:
            a = r.choice([x for x in g.sl if x[0] == 'a']); return f"{a} = [{g.lit()}; {r.randint(0, 12)}]\n"
        if k < .612 and g.loop: return f"acc = acc +% (match {g.var()} & {r.choice([1, 3])} {{ 1 => {{ {r.choice(['break', 'continue'])} }} else => {g.lit()} }})\n"
        if k < .62 and g.loop: return f"if {g.c(1)} {{ {r.choice(['break','continue'])} }}\n"
        if k < .64: return f"if {g.c(1)} {{ return acc }}\n"
        if k < .66: return f"{r.choice(g.ints)} = helper({g.seq()}, {g.e(1)}, {g.e(1)})\n"
        if d <= 0: return f"acc = acc *% 7 +% {g.e(2)}\n"
        if k < .78:
            s = f"if {g.c(1)} {{\n{g.block(d-1)}}}"
            if r.random() < .5: s += f" else {{\n{g.block(d-1)}}}"
            return s + "\n"
        g.loop += 1
        try:
            if k < .90:
                v = g.fresh("i")
                a = r.choice(["0", "0", "1", g.e(1)]); b = r.choice([f"{g.seq()}.len", f"{g.seq()}.len", f"{g.seq()}.len - 1", g.lit(), g.e(1)])
                g.ro.append(v)
                body = g.block(d-1); g.ro.remove(v)
                return f"for {v} in {a}..{b} {{\nif spend(mut fuel) {{ break }}\n{body}}}\n"
            if k < .97:
                c = g.c(1); inc = f"{r.choice(g.ints)} {r.choice(['+=','-='])} {r.choice([1,1,1,2])}\n"
                return f"while {c} {{\nif spend(mut fuel) {{ break }}\n{g.block(d-1)}{inc}}}\n"
            v = g.fresh("x"); s = g.seq(); g.ro.append(v); body = g.block(d-1); g.ro.remove(v)
            return f"for {v} in {s} {{\nif spend(mut fuel) {{ break }}\n{body}}}\n"
        finally: g.loop -= 1
    def program(g):
        r = g.r
        g.ints = ["p", "q", "acc"]; g.sl = ["a0", "xs"]; g.lists = ["l0"]; g.ro = ["n"]
        body = g.maybe() + (g.maybe() if r.random() < .5 else '') if r.random() < .3 else g.shaped() + (g.shaped() if r.random() < .5 else "") if r.random() < .4 else g.block(3, r.choice([2, 4, 9]))
        return f"""struct Two {{ x: i64, y: i64 }}
fn two(x: i64, y: i64) -> Two {{ return Two{{x: x, y: y}} }}
struct Trio {{ a: i64, b: i64, c: str }}
enum Pick {{ One(i64), Two(str) }}
fn trio(mut x: i64, k: i64) -> Trio {{
    x = x +% 1
    return Trio{{a: k, b: x, c: "t"}}
}}
fn pick(k: i64) -> Pick {{ return if k % 2 == 0 {{ .One(k) }} else {{ .Two("odd") }} }}
fn Pick.show(self) -> str {{ return match self {{ .One(v) => "{{v}}", .Two(s) => s }} }}
fn bump(mut x: i64) -> i64 {{
    x = x +% {r.choice([1, 3, -2, 100])}
    return x
}}
fn grow(mut l: List<i64>) -> i64 {{
    if l.len < 60 {{ l.push(l.len * 7) }}
    return l.len - 1
}}
fn drop(mut l: List<i64>) -> i64 {{
    l.truncate(l.len - 1)
    return max(l.len - 1, 0)
}}
fn sum2(xs: []i64, k: i64) -> i64 {{
    var t = k
    for x in xs {{ t = t *% 5 +% x }}
    return t
}}
fn need(xs: []i64, i: i64) -> i64 requires i >= 0 and i < xs.len {{ return xs[i] }}
fn within(x: i64, n: i64) -> i64 ensures x >= 0 and x < n {{
    if x < 0 or x >= n {{ panic("outside") }}
    return x
}}
fn checked(x: i64, n: i64) -> i64 ensures result >= 0 and result < n {{
    if x < 0 or x >= n {{ panic("outside") }}
    return x
}}
fn half(x: i64) -> ?i64 {{ return if x % 2 == 0 {{ x / 2 }} else {{ none }} }}
fn shrink(mut l: List<i64>) {{ l.truncate(l.len / 2) }}
fn spend(mut fuel: i64) -> bool {{
    fuel -= 1
    return fuel < 0
}}
fn helper(xs: []i64, i: i64, n: i64) -> i64 {{
    var t = 0
    for k in max(i, -5)..min(n, 50) {{ if k >= 0 and k < xs.len {{ t = t +% xs[k] }} }}
    return t
}}
fn work(xs: []i64, n: i64, p0: i64, q0: i64) -> i64 {{
var p = p0
var q = q0
var acc = 0
var fuel = 3000
var a0 = [1; 10]
var l0 = List<i64>{{}}
for i in 0..8 {{ l0.push(i * 3) }}
{body}    return acc
}}
fn main() {{
    let data = [5, 3, 8, 1, 9, 2, 7]
    print(work(data, {r.choice([0, 3, 7, -1, 9223372036854775806])}, {r.randint(-3, 12)}, {r.randint(-3, 12)}))
}}
"""
def run(exe):
    try: r = subprocess.run([exe], capture_output=True, text=True, timeout=2)
    except subprocess.TimeoutExpired: return "timeout"
    return re.sub("    (called from|\\.\\.\\. ).*\n", "", f"{r.returncode} {r.stdout}{r.stderr}")   # only one backend tells the way there
def one(seed):
    src = Gen(seed).program(); p = f"{tmp}/p{seed}.fang"; open(p, "w").write(src)
    outs = {}
    modes = [("dev", ["--dev", "--prove"]), ("dev-np", ["--dev", "--no-prove"])]
    if seed % every == 0: modes += [("rel", ["--release"]), ("rel-np", ["--release", "--no-prove"])]
    for name, fl in modes:
        x = f"{tmp}/{seed}{name}"
        r = subprocess.run([fang, "build", *fl, p, "-o", x], capture_output=True, text=True)
        if r.returncode:
            if r.returncode == 1 and "error" in r.stderr and "Segm" not in r.stderr: return "reject", seed, r.stderr
            return "crash", seed, f"{name}: compiler exit {r.returncode}\n{r.stderr}"
        outs[name] = run(x); os.unlink(x)
    if any(o.startswith("-") for o in outs.values()): return "diff", seed, "killed by a signal: " + repr(outs)
    if "timeout" in outs.values(): return ("timeout" if len(set(outs.values())) == 1 else "diff"), seed, repr(outs)
    if outs["dev"] != outs["dev-np"]: return "diff", seed, repr(outs)
    if "rel" in outs:
        # a loop that looks back only at its end (src/quick.fang) may name another place
        o = "integer overflow"; same = lambda x, y: x == y or o in x and o in y
        if not same(outs["rel"], outs["rel-np"]) or not same(outs["rel"], outs["dev"]): return "diff", seed, repr(outs)
    os.unlink(p)
    return ("trap" if outs["dev"].startswith("101") else "ok"), seed, ""
stat = {}; shown = 0
with cf.ThreadPoolExecutor(6) as ex:
    for kind, seed, msg in ex.map(one, range(seed0, seed0 + count)):
        stat[kind] = stat.get(kind, 0) + 1
        if kind in ("diff", "crash") and shown < 5: shown += 1; print(kind, f"{tmp}/p{seed}.fang", msg[:1500])
        if kind == "reject" and stat[kind] <= 2: print("rejected:", msg[:500])
print(stat); sys.exit(1 if stat.get("diff") or stat.get("crash") else 0)
