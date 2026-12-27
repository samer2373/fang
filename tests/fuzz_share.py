#!/usr/bin/env python3
"""Random functions that hand lists around: parameters that change, slices that come in and go out, ways out in the middle, maps, loops.
The answers come from the same compiler built with `can_take` and `too_late` (src/last.fang) switched off, and every look at a list a copy, which copies whenever it is in doubt.
usage: fuzz_share.py FANG COUNT [SEED]"""
import random, re, shutil, subprocess, sys, os, tempfile, concurrent.futures as cf
fang, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]); seed0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); tmp = tempfile.mkdtemp(prefix="fang-fuzzs-")
PRE = """struct H { x: List<i64>, y: List<i64>, r: List<List<i64>>, m: Map<i64, List<i64>> }
struct K { s: []i64 }
enum E { Off, On(xs: List<i64>), Two(xs: List<i64>, ys: List<List<i64>>) }
struct T { v: List<i64>, kids: List<T> }
struct U { name: List<i64>, posts: List<i64>, e: E, o: ?List<i64>, h: H }
fn bump(mut xs: List<i64>, v: i64) -> List<i64> {
    set(mut xs, v)
    return xs
}
fn poke(r: &mut U, v: i64) { set(mut r.posts, v) }
fn over(r: &mut U, s: List<i64>) { r.posts = s }
fn both(xs: List<i64>, r: &mut U, v: i64) -> List<i64> {
    set(mut r.posts, v)
    set(mut r.name, v)
    return xs
}
fn grow(mut rs: List<List<i64>>, v: i64) -> i64 {
    if v % 3 == 0 and rs.len > 1 { rs.pop() } else { for i in 0..9 { rs.push([i]) } }
    return v
}
fn U.count(self) -> i64 { return self.posts.len }
fn count(e: E) -> i64 { return match e { .On(l) => l.len, .Two(l, m) => l.len + m.len, else => 0 } }
fn head(xs: []i64) -> []i64 { return xs[0..xs.len / 2 + xs.len % 2] }
fn tryit(xs: List<i64>, n: i64) -> ?List<i64> { return if n % 5 == 4 { none } else { xs } }
fn may(xs: List<i64>, n: i64) -> Result<List<i64>, str> {
    if n % 4 == 3 { return .Err("no") }
    return .Ok(xs)
}
fn id(xs: List<i64>) -> List<i64> { return xs }
fn at(rs: List<List<i64>>, i: i64) -> List<i64> { return if rs.len > 0 { rs[i % rs.len] } else { [] } }
fn set(mut xs: List<i64>, v: i64) { if xs.len > 0 { xs[v % xs.len] = v * 10 } else { xs.push(v) } }
fn sets(mut rs: List<List<i64>>, i: i64, v: i64) { if rs.len > 0 { set(mut rs[i % rs.len], v) } }
fn look(mut o: []i64, s: []i64) { o = s }
fn keep(k: &mut K, s: []i64) { k.s = s }
fn tree(d: i64, k: i64) -> T {
    var t = T{v: [d, k], kids: []}
    if d > 0 { for i in 0..2 { t.kids.push(tree(d - 1, k * 2 + i)) } }
    return t
}
fn T.kid(self, i: i64) -> ?T { return if i < self.kids.len { self.kids[i] } else { none } }
fn deep(mut t: T, v: i64) {
    set(mut t.v, v)
    if t.kids.len > 0 { deep(mut t.kids[v % t.kids.len], v / 2) }
}
"""
def alias(r, k):
    out = []; n = [0]; L = ["a", "b", "h.x", "h.y", "p"]; R = ["rows", "h.r", "q"]; ro = []; sli = r.random() < .35; sl = ["s", "o", "k.s"] if sli else []; full = ["u", "us", "e", "ho"]
    def lst():
        z = r.random()
        if z < .12: return f"[{r.randint(1, 9)}, {r.randint(1, 9)}]"
        if z < .2: return f"id({r.choice(L + ro)}{r.choice(['', '', '[..]', '.view()'])})"
        if z < .27: return f"(if n % 2 == 0 {{ {r.choice(L + ro)} }} else {{ {r.choice(L + ro)} }})"
        if z < .3: return r.choice(["(if n % 2 == 0 { let w = A; W } else { B })", "(if n % 3 == 0 { var w = A; set(mut w, 6); w } else { let w = B; w })", "(match n % 3 { 0 => A, 1 => { let w = B; W }, else => { var w: List<i64> = B; w.push(n); w } })", "(if n % 2 == 1 { set(mut A, 5); A } else { B })", "(if let w = u.o { set(mut A, 3); w } else { B })"]).replace("A", r.choice(L)).replace("B", r.choice(L + ro)).replace("W", r.choice(["w", "w", "id(w)"]))
        if z < .32: return f"at({r.choice(R)}, n)"
        if z < .36: return f"(try may({r.choice(L + ro)}, n))"
        if z < .39: return f"(h.m.get({r.randint(0, 3)}) ?? [])"
        # what the library hands out of something, or passes on
        if z < .45: return f"({r.choice(R)}.{r.choice(['first', 'last', 'first', 'pop'])}() ?? {r.choice(['[]', r.choice(L)])})"
        if z < .48: return r.choice(["must(res)", "must(res)", f"must(may({r.choice(L)}, 0))"])
        return r.choice(L + L + ro)
    def rl(): return r.choice(R + R + [f"[{lst()}, {lst()}]", f"[{lst()}]"]) if r.random() < .85 else r.choice(R) + r.choice([".view().map(|x| x)", ".view().filter(|x| x.len > 0)", ".view().map(|x| id(x))"])
    def ev(l=None): return r.choice([".On(@)", ".On(@)", ".Two(@, [@])", ".Two([1], [@])", ".Off"]).replace("@", l or lst())
    def pl(): return r.choice(["u", "us[0]", "us[1]", "us[n % 2]"])
    def looks(d, p, i):
        # something is looked at, changed under another name, and stored back; now and then with a use too much
        def noise(l, x=[]): return p + "    " + r.choice([f"print(\"{{{r.choice(x + full + ['u.name', 'u.posts', 'u.count()', 'us[0].posts', l])}}}\")", f"n += {r.choice(['u.count()', 'us[1].count()', 'count(e)', 'u.name.len'])} % 3", f"if n % 3 == {i % 3} {{ return .Ok({i}) }}", f"set(mut {r.choice(L)}, {i})"]) + "\n" if r.random() < .22 else ""
        if r.random() < .3:
            # the same thing under two references, and as a value beside one
            g = r.choice(["g1", "g1", "g2", "gs[0]", "gs[n % 2]"]); g2 = r.choice(["g1", "g2", "gs[1]"]); k = f"k{i}"; f = r.choice(["posts", "posts", "name", "h.x"]); y = r.random(); l = r.choice(L)
            ch = r.choice([f"poke({g2}, {i})", f"poke({g2}, {i})", f"over({g2}, {r.choice([l, g + '.name', g + '.' + f, '[6]'])})", f"set(mut {g2}.{f}, {i})", f"{g2}.{f} = {lst()}", f"{g2}.{f} = {g}.{f}"])
            if y < .35: return [p + f"{r.choice(['let', 'var'])} {k} = {g}.{f}", p + ch, p + f"print(\"{{{k}}}\")" if r.random() < .8 else p + f"{l} = {k}"]
            if y < .5: return [p + f"{r.choice([l + ' =', 'let ' + k + ' ='])} both({r.choice([g + '.' + f, l, g + '.name'])}, {g2}, {i})", p + f"poke({g}, {i})"]
            if y < .56: return [p + r.choice([f"us[n % 2] = {g}", f"u = {g}", f"var {k}: U = {g}\n{p}set(mut {k}.{f}, 4)\n{p}print(\"{{{k}.{f}}}\")", f"let {k}: U = {g}\n{p}{ch}\n{p}print(\"{{{k}}}\")"]), p + ch]
            if y < .62: return [p + f"for x{i} in {g}.{f} {{", p + f"    n = (n + x{i} + 1) % 40", p + f"    print(\"{{x{i}}}\")", p + "    " + ch, p + f"    if n > {r.choice([12, 25])} {{ break }}", p + "}"]
            if y < .74: return [p + f"match {g}.e {{", p + "    .On(l) => {", p + "        " + r.choice([ch, f"{g2}.e = {r.choice(['.On([3])', '.Off', '.On(' + l + ')'])}"]), p + "        " + r.choice([f"print(\"{{l}}\")", f"{l} = l"]), p + "    }", p + "    else => {}", p + "}"]
            if y < .84: return [p + f"rows.push({g}.{f})", p + ch]
            return [p + f"if rows.len > 0 {{ rows[{r.choice(['0', 'rows.len - 1', 'n % rows.len'])}].push(grow(mut {r.choice(['rows', 'q', 'rows'])}, {r.choice([i // 3 * 3 + 1, i])})) }}"] if r.random() < .3 else [p + f"us[n % 2].posts.push(grow(mut {r.choice(['rows', 'us[0].h.r'])}, {i}))"]
        if r.random() < .22:
            # a variable that walks through something
            k = f"c{i}"; l = r.choice(L); g = f"t{r.choice('tt2')}"; y = r.random()
            if y < .6:
                ty = "t"; start = r.choice([g, g, f"{g}.kids[0]", f"({g}.kid(1) ?? {g})"]); step = [f"if {k}.kids.len > 0 {{ {k} = {k}.kids[n % {k}.kids.len] }}", f"if {k}.kids.len > 1 {{ {k} = {k}.kids[1] }}", f"{k} = {k}.kid(n % 2) ?? {k}", f"if let z{i} = {k}.kids.first() {{ {k} = z{i} }}", f"for z{i} in {k}.kids {{ if z{i}.v.len > {r.choice([0, 2])} {{ {k} = z{i} }} }}", f"{k} = {r.choice(['tt', 't2', 'tree(1, 3)', k])}", f"if {g}.kids.len > 1 {{ {k} = {g}.kids[n % 2] }}"]; back = step[-1]
                use = [f'print("{{{k}}}")', f"rows.push({k}.v)", f"{l} = {k}.v", f"{g}.kids.push({k})", f"let w{i} = {k}.v", f"{r.choice(['tt', 't2'])} = {k}", f"n = (n + {k}.v.len) % 40"]; ch = [f"set(mut {g}.v, {i})", f"deep(mut {g}, {i})", f"deep(mut {g}, {i})", f"{g} = tree(2, {i})", f"{g}.kids = []", f"set(mut {l}, {i})"]; hurt = [f"set(mut {k}.v, {i})", f"deep(mut {k}, {i})", f"{k}.kids = []"]
            else:
                b = r.choice(R); ty = "l"; start = r.choice([f"at({b}, 0)", f"({b}.first() ?? [])", f"({b}.first() ?? [])", l, "u.posts", "h.x"]); step = [f"if {b}.len > 0 {{ {k} = {b}[n % {b}.len] }}", f"{k} = {r.choice(['u.posts', 'u.name', 'h.x', 'h.y', l, '[3]'])}", f"for z{i} in {b} {{ if z{i}.len > {k}.len {{ {k} = z{i} }} }}", f"{k} = {b}.last() ?? {k}"]; back = step[0]
                use = [f'print("{{{k}}}")', f"rows.push({k})", f"{l} = {k}", f"let w{i} = {k}", f"u.posts = {k}", f"n = (n + {k}.len) % 40"]; ch = [f"sets(mut {b}, n, {i})", f"set(mut u.posts, {i})", f"set(mut h.x, {i})", f"{b} = [[1]]", f"set(mut {l}, {i})"]; hurt = [f"set(mut {k}, {i})", f"{k}.push(5)", f"bump(mut {k}, 1)"]
            def some(q, pad): return [pad + r.choice(r.choice([step, step, use, use, use, ch] + ([hurt] if r.random() < .25 else []))) for _ in range(q)]
            b = [p + f"var {k} = {start}"] + some(r.randint(0, 2), p)
            if r.random() < .75: b += [p + f"for r{i} in 0..{r.choice([2, 3])} {{"] + some(r.randint(1, 4), p + "    ") + ([p + f"    if n % 3 == {i % 3} {{ {r.choice(['break', 'continue'])} }}"] if r.random() < .3 else []) + ([p + "    if n % 2 == 0 {"] + some(2, p + "        ") + [p + "    }"] if r.random() < .4 else []) + some(1, p + "    ") + ([p + "    " + ch[0], p + "    " + use[0], p + "    " + back] if r.random() < .4 else []) + [p + "}"]
            b += some(r.randint(0, 3), p)
            # each block of its own may only declare w once
            seen = False; c = []
            for t in b:
                if f"let w{i} =" in t:
                    if seen: continue
                    seen = True; pad = t[:len(t) - len(t.lstrip())]; c += [pad + "if n < 99 {", "    " + t, pad + "    " + r.choice(ch), pad + f'    print("{{w{i}}}")', pad + "}"]
                else: c.append(t)
            return c
        if r.random() < .15:
            # given away in one or the other branch, or in both, and maybe used behind them
            k = f"b{i}"; o = f"g{i}"; nd = f"n % 3 == {i % 3}"
            def way(d=1):
                z = r.random(); x = r.choice([k, k, k, o])
                if d and z < .2: return f"if n % 2 == {i % 2} {{ {way(0)} }} else {{ {way(0)} }}"
                if z < .5: return f"{r.choice(R)}.push({x})"
                if z < .6: return f"e = {r.choice(['.On(@)', '.Two(@, [@])', '.Two(@, [])']).replace('@', x)}"
                if z < .7: return f"{r.choice(L)} = {x}"
                if z < .8: return f"set(mut {x}, 7)"
                return r.choice([f'print("{{{x}}}")', f"us[0].posts = {x}", f"n = (n + {x}.len) % 40", f"hs.push(H{{x: {x}, y: {r.choice([k, o])}}})"])
            b = [p + f"var {k}: List<i64> = {r.choice([lst(), '[3, 4]'])}", p + f"var {o} = {r.choice([k, 'id([5])', lst()])}"]; y = r.random()
            if y < .4: b += [p + f"if {nd} {{ {way()} }} else {r.choice(['', 'if n > 3 { ' + way() + ' } else '])}{{ {way()} }}"]
            elif y < .6: b += [p + f"match n % 3 {{", p + f"    0 => {{ {way()} }}", p + f"    1 => rows.push({r.choice([k, o])}),", p + f"    else => {{ {way()} }}", p + "}"]
            elif y < .8: b += [p + f"rows.push(if {nd} {{ {r.choice([k, o, f'id({k})'])} }} else {{ {r.choice([k, o])} }})"]
            else: b += [p + f"hs.push(if {nd} {{ H{{x: {k}, y: {r.choice([k, o])}}} }} else {{ H{{x: {o}, r: [{k}]}} }})"]
            b += [p + r.choice([f"set(mut {k}, 8)", f"set(mut {o}, 9)", f'print("{{{r.choice([k, o])}}}")', f"sets(mut rows, rows.len - 1, {i})", f"if n % 2 == 1 {{ set(mut {k}, 5) }}"]) for _ in range(r.randint(0, 2))]
            if r.random() < .3: b = [p + f"for r{i} in 0..2 {{"] + ["    " + x for x in b] + [p + "}"]
            return b
        if r.random() < .12:
            # the fields of something go different ways
            k = f"d{i}"; v = [f"{k}.x", f"{k}.y", f"{k}.x", f"{k}.y", f"{k}.r[0]", l0 := r.choice(L)]
            b = [p + f"var {k} = {r.choice([f'H{{x: {lst()}, y: {lst()}, r: [{lst()}]}}', 'h', f'mix({r.choice(L)}, {r.choice(L)}, n)'])}"]
            for _ in range(r.randint(1, 5)): b.append(p + r.choice([f"set(mut {r.choice(v)}, {i})", f"rows.push({r.choice(v)})", f"{l0} = {r.choice(v)}", f"hs.push(H{{x: {r.choice(v)}, y: {r.choice(v)}, r: {r.choice([k + '.r', 'rows'])}}})", f"e = .Two({r.choice(v)}, {k}.r)", f'print("{{{k}.{r.choice("xyr")}}}")', f"u.posts = {r.choice(v)}", f"q = {k}.r"]))
            return b
        if r.random() < .12:
            # given away in an `if`, new behind it
            l = r.choice(L + ["u.posts", "h.x"]); g = r.choice([f"rows.push({l})", f"rows.push({l})", f"e = .On({l})", f"u.name = {l}", f"hs.push(H{{x: {l}}})"]); m = r.choice(["", "", "", f"print(\"{{{l}}}\")", f"n += {l}.len % 3", f"if n % 5 == 1 {{ return .Ok({i}) }}", f"var {l.split('.')[0]}x = 1", f"set(mut {l}, 2)"])
            b = [p + "    " + g] + ([p + "    " + m] if m and r.random() < .5 else [])
            if r.random() < .3: b = [p + f"    if n % 2 == {i % 2} {{"] + ["    " + x for x in b] + [p + "    }"] + r.choice([[], [p + f"    print(\"{{{l}}}\")"]])
            if r.random() < .15 and "." not in l: b = [p + f"    var {l}: List<i64> = {lst()}"] + b
            b = [p + f"if n % 3 != {i % 3} {{"] + b + [p + "}" + r.choice(["", "", f" else {{ {l}.push(4) }}", f" else if n > 5 {{ rows.push({l}) }}"])]
            if m and r.random() < .5: b.append(p + m)
            return b + [p + f"{l} = {r.choice(['[]', '[]', '[5, 5]', lst()])}", p + f"set(mut {l}, {i})"]
        if r.random() < .12:
            # another variable with the same name
            l = r.choice(["a", "b"]); c = r.random()
            if c < .5: return [p + f"if n % 2 == {i % 2} {{", p + f"    {r.choice([f'rows.push({l})', f'u.posts = {l}', f'e = .On({l})'])}", p + f"    var {l}: List<i64> = {lst()}", p + f"    {l} = [{i}]", p + f"    set(mut {l}, 3)", p + "}", p + f"set(mut {l}, {i})"]
            return [p + f"if n < 99 {{", p + "    let j = 0", p + f"    var k{i} = us[j]", p + f"    set(mut k{i}.posts, {i})", p + f"    let j = {r.choice([0, 1])}", p + f"    us[j] = k{i}", p + "}"]
        if r.random() < .3:
            w = pl(); k = f"k{i}"; l = r.choice(L); y = r.random(); v = r.choice([w + ".posts", w + ".name", w + ".h.x", l])
            if y < .3: # used again in the next round, and not after the loop
                return [p + f"{r.choice(['var', 'let'])} {k} = {r.choice([lst(), v])}", p + f"for t{i} in 0..{r.choice([2, 3])} {{", p + "    " + r.choice([f"rows.push({k})", f"{w}.posts = {k}", f"print(\"{{{k}}}\")", f"{l} = {k}", f"e = .On({k})"]), p + "    " + r.choice([f"sets(mut rows, rows.len - 1, {i})", f"set(mut {w}.posts, t{i})", f"set(mut {l}, t{i})", f"{w}.posts = [t{i}]"]), p + "}"]
            if y < .5: # used and changed in one statement
                c = r.choice([f"[{l}, bump(mut {l}, {i})]", f"[bump(mut {l}, {i}), {l}]", f"[{l}, {l}]", f"[{v}, bump(mut {l}, {i})]"])
                return [p + r.choice([f"rows = {c}", f"{w}.h.r = {c}", f"e = .Two({l}, {c})", f"q = {c}"]), p + r.choice([f"{l} = [7]", f"set(mut {l}, {i})"])]
            if y < .7: # the number of the element changes
                return [p + f"var j{i} = 0", p + f"var {k} = us[j{i}]", p + f"set(mut {k}.posts, {i})", p + r.choice([f"j{i} = 1", f"j{i} = 1", "n += 1"]), p + f"us[{r.choice([f'j{i}', f'(j{i} + 0)'])}] = {k}"]
            if y < .85: # the slice of a look outlives it
                if r.random() < .6:
                    b = [f"let z{i} = {r.choice(['K{s: head(' + k + ')}', '[head(' + k + ')]', 'K{s: ' + k + '[..]}'])}", r.choice([f"set(mut {v}, {i})", f"{v} = [6]", f"set(mut {w}.posts, {i})"]), f"print(\"{{z{i}}}\")"]
                    return [p + f"let {k} = {v}"] + ([p + t for t in b] if r.random() < .5 else [p + "if n < 9 {"] + [p + "    " + t for t in b] + [p + "}"])
                return [p + f"let {k} = {v}", p + f"let s{i} = {k}[..]", p + r.choice([f"set(mut {v}, {i})", f"{v} = [6]", f"set(mut {w}.posts, {i})"]), p + f"print(\"{{s{i}}}\")"]
            return [p + f"if let l = {w}.o {{", p + f"    let s{i} = {r.choice(['l[..]', w + '.o![..]'])}", p + f"    var {k} = l", p + f"    set(mut {k}, {i})", p + f"    {w}.o = {k}", p + f"    print(\"{{s{i}}}\")", p + "}"]
        z = r.random(); w = pl(); k = f"k{i}"; x = r.choice(["e", "e", w + ".e"])
        if z < .3: # an enum taken apart
            how = r.choice(["var K = l", "var K = l", "let K = id(l)", "var K: List<i64> = []\nK = l"]).replace("K", k).replace("\n", "\n" + p + "        ")
            ch = "" if how.startswith("let") else f"\n{p}        set(mut {k}, {i})"
            back = r.choice([f"{x} = {ev(k)}", f"{x} = {ev(k)}", f"{x} = {ev()}", f"rows.push({k})", f"{x} = .Two({k}, m)", f"{w} = us[1]"])
            tw = "m" if "Two(" in back and ", m)" in back else "_"
            arm = p + "        " + how + ch + "\n" + noise(k, ["l"]).replace(p + "    ", p + "        ", 1) + p + "        " + back + "\n" + noise(k, ["l"]).replace(p + "    ", p + "        ", 1)
            two = r.choice([arm.replace(k, k + "t"), p + f"        {x} = .Two(l, {r.choice(['m', '[l]', '[]'])})\n", p + f"        {x} = .On(at(m, n))\n"]); one = arm.replace(", m)", ", [l])")
            return [p + f"match {x} {{\n{p}    .On(l) => {{\n{one}{p}    }}\n{p}    .Two(l, m) => {{\n{two}{p}    }}\n{p}    .Off => {{ {x} = {ev()} }}\n{p}}}"]
        if z < .5: # something optional
            y = r.choice(["ho", w + ".o"]); g = r.choice(["l", "l", "k"]); how = f"var {k} = l\n{p}    set(mut {k}, {i})\n"
            return [p + f"if let l = {y} {{\n{p}    {how}{noise(k, ['l'])}{p}    {y} = {r.choice([k, k, 'none', lst()])}\n{noise(k, ['l'])}{p}}}" + r.choice(["", f" else {{ {y} = {lst()} }}"])]
        if z < .65: # an element, or one of its fields, out and in again
            j = r.choice(["0", "1", "n % 2"]); c = r.random()
            if c < .5: return [p + f"var {k} = us[{j}]", noise(k).replace(p + "    ", p, 1).rstrip("\n") or p + f"{k}.name.push(1)", p + f"set(mut {k}.posts, {i})", noise(k).replace(p + "    ", p, 1).rstrip("\n"), p + f"us[{r.choice([j, j, '0'])}] = {k}"]
            return [p + f"var {k} = {w}.posts", p + f"set(mut {k}, {i})", noise(k).replace(p + "    ", p, 1).rstrip("\n"), p + f"{w} = U{{name: {r.choice([w + '.name', w + '.posts', lst()])}, posts: {k}, e: {r.choice([w + '.e', ev()])}, o: {r.choice(['none', w + '.o'])}, h: {r.choice([w + '.h', 'h'])}}}"]
        if z < .75: # changed places
            a, b = r.sample(["0", "1", "n % 2"], 2); q = r.choice(["us", "us", "rows"]); g = "" if q == "us" else " % rows.len"
            sw = [f"let {k} = {q}[{a}{g}]", f"{q}[{a}{g}] = {q}[{b}{g}]", f"{q}[{b}{g}] = {k}"]
            return [p + t for t in sw] if q == "us" else [p + "if rows.len > 0 {"] + [p + "    " + t for t in sw] + [p + "}"]
        if z < .85: # looks that end before the change
            v = r.choice([w + ".posts", w + ".h.r", w + ".e", w])
            return [p + f"let {k} = {v}", p + f"print(\"{{{k}}}\")", p + r.choice([f"set(mut {w}.posts, {i})", f"{w}.posts = {lst()}", f"{w} = us[0]", f"{w}.e = {ev()}", f"sets(mut {w}.h.r, n, {i})"]), (p + f"print(\"{{{k}}}\")") if r.random() < .4 else ""]
        if z < .93: return [p + f"{w}.{r.choice(['posts', 'name', 'h.x'])} = {lst()}", p + f"set(mut {w}.{r.choice(['posts', 'name', 'h.y'])}, {i})"]
        return [p + r.choice([f"us[{r.choice('01')}] = {w}", f"u = {w}", f"{w}.h = h", f"h = {w}.h", f"rows.push({w}.posts)", f"e = {w}.e", f"a = {w}.name", f"ho = {w}.o"])]
    def st(d, ind, q, loop):
        for _ in range(q):
            p = " " * ind; z = r.random(); n[0] += 1; i = n[0]
            if r.random() < .3: out.extend(t for t in looks(d, p, i) if t.strip()); continue
            if z < .13: out.append(p + f"{r.choice(R)}.push({lst()})")
            elif z < .16: out.append(p + f"{r.choice(R)}.insert(0, {lst()})")
            elif z < .18: out.append(p + r.choice([f"res = .Ok({lst()})", f"h.m.set(n, {lst()})", f"h.m.entry({r.randint(0, 3)}, {lst()})", f"if rows.len > 1 {{ {r.choice(L)} = rows.remove(0) }}"]))
            elif z < .24:
                # given away, and a new value, maybe with a way out in between
                l = r.choice(L); out.append(p + f"{r.choice(R)}.push({l})")
                if r.random() < .4: out.append(p + f"if n % 3 == {r.choice([0, 1, 2])} {{ return .Ok({i}) }}")
                out.append(p + f"{l} = {r.choice(['[]', '[8, 9]', lst(), 'try may([5, 6], n)'])}")
            elif z < .30: out.append(p + f"h.m[{r.choice(['n', '1', '2'])}{r.choice(['', ', []', ', [4]', ', ' + r.choice(L)])}]{r.choice(['.push(6)', '.append(' + r.choice(L) + ')'])}" if r.random() < .5 else p + f"h.m[{r.choice(['n', '1', '2'])}] = {lst()}")
            elif z < .42: out.append(p + f"{r.choice(L)} = {r.choice([lst(), lst(), '[]', '[8, 9]'])}")
            elif z < .55: out.append(p + f"set(mut {r.choice(L)}, n + {i})")
            elif z < .60: out.append(p + f"sets(mut {r.choice(R)}, n, {i})")
            elif z < .64: out.append(p + f"{r.choice(R)} = {r.choice([rl(), '[]'])}")
            elif z < .70 and ind == 4: m = r.random() < .33; out.append(p + f"{'var' if m else 'let'} v{i}: List<i64> = {lst()}"); (L if m else ro).append(f"v{i}")
            elif z < .72: out.append(p + f"h = H{{x: {lst()}, y: {lst()}, r: {rl()}}}")
            elif z < .74: out.append(p + "hs.push(h)")
            elif z < .75: out.append(p + "n += 1")
            elif z < .78 and sli: out.append(p + r.choice(["o = L[..]", "o = head(L)", "look(mut o, L[..])", "keep(k, L[..])", "k.s = head(L)"]).replace("L", r.choice(L)))
            elif z < .80 and sli: out.append(p + f"let z{i} = {r.choice(['L[..]', 'head(L)', 'K{s: L[..]}', '[head(L)]']).replace('L', r.choice(L))}"); sl.append(f"z{i}") if ind == 4 else None
            elif z < .81: out.append(p + f"let u{i} = tryit({r.choice(L)}, n) else {{ return .Ok({i}) }}"); ro.append(f"u{i}") if ind == 4 else None
            elif z < .85 and d:
                w = f"w{i}"; out.append(p + f"for {w} in {r.choice(R)} {{"); ro.append(w); st(d - 1, ind + 4, 2, 1); out.append(p + f"    n = n + {w}.len"); out.append(p + f"    if n > 40 {{ {r.choice(['break', 'break', 'return .Ok(1)'])} }}"); ro.remove(w); out.append(p + "}")
            elif z < .87 and d:
                l = r.choice(L); out.append(p + f"for e{i} in {r.choice(['head(' + l + ')', l, l + '[..]'] if sli else [l])} {{"); st(d - 1, ind + 4, 2, 1); out.append(p + f"    n = (n + e{i}) % 50"); out.append(p + "}")
            elif z < .91 and d: out.append(p + f"for t{i} in 0..{r.choice([2, 3])} {{"); st(d - 1, ind + 4, 3, 1); out.append(p + "}")
            elif z < .96 and d: out.append(p + f"if n % {r.choice([2, 3])} == {r.choice([0, 1])} {{"); st(d - 1, ind + 4, 2, loop); out.append(p + (f"    return .Ok({i})\n" + p + "}" if r.random() < .3 else "}"))
            elif loop and z < .98: out.append(p + f"if n % 3 == {r.choice([0, 1, 2])} {{ {r.choice(['break', 'continue'])} }}")
            else: out.append(p + f"print(\"{{{r.choice(L + ro + R + sl)}}}\")")
    st(2, 4, r.randint(6, 14), 0)
    # any slice of whole numbers in reach makes the compiler careful with all lists of them: most functions have none
    f = f"fn k{k}(mut p: List<i64>, mut q: List<List<i64>>{', s: []i64, mut o: []i64, k: &mut K' if sli else ''}, n0: i64) -> Result<i64, str> {{\n    var n = n0\n    var a: List<i64> = [1, 2]\n    var b: List<i64> = [3]\n    var rows: List<List<i64>> = [[4], [5, 6]]\n    var h = H{{x: [1], y: [2, 3], r: [[7]]}}\n    var hs: List<H> = []\n    var e: E = .On([1, 2])\n    var ho: ?List<i64> = p\n    var u = U{{name: [1], posts: [2, 3], e: .On([4]), o: [5], h: h}}\n    var us: List<U> = [u, U{{name: p, posts: a, e: .Two(b, rows), o: none, h: h}}]\n    let g1 = new u\n    let g2 = g1\n    let gs = [g1, new us[1]]\n    var res: Result<List<i64>, str> = .Ok(p)\n    var tt = tree(3, 1)\n    var t2 = tree(2, 5)\n" + "\n".join(out)
    f += "\n    print(\"{a} {b} {rows} {h} {hs} {e} {ho} {u} {us} {g1} {gs[1]} {tt} {t2} " + " ".join("{%s}" % v for v in ro + sl) + "\")\n    set(mut p, 1)\n    sets(mut q, 0, 5)\n    print(\"{p} {q} {a} {b} {rows} {h} {hs} {e} {ho} {u} {us} {g1} {gs[1]}\")\n    return .Ok(0)\n}\n"
    g = f"fn go{k}(n: i64) {{\n    var p: List<i64> = [1, 1]\n    var q: List<List<i64>> = [[2], [3, 3]]\n    let first: List<i64> = [31, 32, 33]\n    var o = first[..]\n    let k = new K{{s: first[..]}}\n    let _ = k{k}(mut p, mut q, first[1..], mut o, k, n)\n    print(\"{{p}} {{q}} {{o}} {{k.s}}\")\n    set(mut p, 3)\n    sets(mut q, 1, 3)\n    print(\"{{p}} {{q}} {{o}} {{k.s}}\")\n}}\n"
    if not sli: g = g.replace("    let first: List<i64> = [31, 32, 33]\n    var o = first[..]\n    let k = new K{s: first[..]}\n", "").replace(", first[1..], mut o, k, n)", ", n)").replace(" {o} {k.s}", "")
    return mix(r) + f + g
def mix(r):
    # what is returned holds fields of what is about to go
    V = ["z.x", "z.y", "z.x", "z.y", "z.r[0]", "a", "b", "w", "[1]", "z.h.x", "z.h.y"]; R = ["z.r", "z.r", "[z.x]", "[a, z.y]", "[]", "z.h.r"]
    ops = ["set(mut z.x, 1)", "set(mut z.y, 2)", "let q = z.x", 'print("{w}")', "z.x = b", "z.y = w", "sets(mut z.r, 0, 4)", "z.r.push(z.x)", "z.h.x = z.x"]
    ret = lambda: f"return {'H{x: ' + r.choice(V) + ', y: ' + r.choice(V) + ', r: ' + r.choice(R) + '}' if r.random() < .8 else 'z.h'}"
    b = r.sample(ops, r.randint(0, 4)); b.insert(r.randint(0, len(b)), f"if n % 3 == 1 {{ {ret()} }}"); k = r.randint(0, len(b))
    b.insert(k, f"let w = {r.choice(['z.x', 'z.y', 'a', 'z.h.x'])}"); b = [x for j, x in enumerate(b) if j >= k or "w" not in x.replace("rows", "") and "print" not in x]
    return "struct Z { x: List<i64>, y: List<i64>, r: List<List<i64>>, h: H }\nfn mix(a: List<i64>, b: List<i64>, n: i64) -> H {\n    var z = Z{x: a, y: b, r: [a, [n]], h: H{x: [n, 7], y: a, r: [b]}}\n" + "".join(f"    {x}\n" for x in b) + f"    {ret()}\n}}\n"
def run(a, t=60): return subprocess.run(a, capture_output=True, text=True, timeout=t)
def one(s):
    r = random.Random(s); src = PRE; good = 0
    # one function a program, so that one the compiler refuses does not hide others
    # some of the changes are made in a `par for`: each iteration in its own element
    def par(m): return f"par for p in 0..{m[1]}.len {{ if {m[1]}[p].len > 0 {{ {m[1]}[p][0] += p + {m[3]} }} }}" if r.random() < .4 else m[0]
    src += re.sub(r"sets\(mut ([a-z]\w*(?:\.\w+)*), ([^,()]+), (\w+)\)", par, alias(r, 0)) + "fn main() { for i in 0..4 { go0(i) } }\n"; p = f"{tmp}/{s}.fang"; open(p, "w").write(src); res = []
    for w, c, m in (("safe", safe, "--dev"), ("dev", fang, "--dev")) + ((("release", fang, "--release"),) if s % 10 == 0 else ()):
        x = f"{tmp}/{s}{w}"; q = run([c, "build", "--quiet", m, p, "-o", x])
        if q.returncode:
            if w == "safe":
                why.extend(x for x in q.stderr.split("\n") if x.startswith("error")); os.unlink(p); return "refused"
            return f"{p}: {w} does not compile\n{q.stderr[:600]}"
        q = run(["prlimit", "--as=2000000000", x], 20); os.unlink(x); res.append((q.returncode, q.stdout, q.stderr.split("\n")[0]))
    # a tree that doubles in every round
    if any("out of memory" in x[2] for x in res): os.unlink(p); return
    for x in res[1:]:
        if x != res[0]:
            a, b = x[1].split("\n") + [str(x)[-200:]], res[0][1].split("\n") + [str(res[0])[-200:]]; i = next(i for i in range(min(len(a), len(b))) if a[i] != b[i])
            return f"{p}, line {i} of the output\n   got {a[i][:400]}\n  want {b[i][:400]}"
    os.unlink(p)
# the compiler that copies when in doubt
src = f"{tmp}/safe-src"; subprocess.run(["cp", "-r", f"{root}/src", f"{root}/std", f"{root}/docs", f"{root}/examples", src + "/"], check=True) if os.makedirs(src) is None else None
text = open(f"{src}/src/last.fang").read()
for mark in ("fn Comp.can_take(mut self, n: i64) -> bool {\n", "fn Comp.too_late(mut self, v: View, i: i64) -> bool {\n"): assert mark in text; text = text.replace(mark, mark + "    if self.guess >= 0 { return false }\n")
open(f"{src}/src/last.fang", "w").write(text)
text = open(f"{src}/src/check.fang").read()
for a, b in (("    let r = self.origin(init)\n    if r < 0 {", "    let r = -1\n    if r < 0 {"), ("i: i64, d: FnDecl, inst: i64) -> bool {\n    let o = self.origin(arg)\n", "i: i64, d: FnDecl, inst: i64) -> bool {\n    if self.guess >= 0 { return true }\n    let o = self.origin(arg)\n"),
    # nothing that comes out of a call counts as new, and what the library takes is always a copy
    ("        .Call => {\n            if nd.flag == 4 { return true }\n", "        .Call => {\n            if self.guess >= 0 { return false }\n"),
    ("if self.keeps(d, pt) { arg = self.own(arg) }", "if self.files[d.file].is_std and d.recv != 0 { arg = self.own(arg) }")): assert text.count(a) == 1, a; text = text.replace(a, b)
open(f"{src}/src/check.fang", "w").write(text)
safe = f"{tmp}/safe"; q = run([fang, "build", "--quiet", "--dev", f"{src}/src/main.fang", "-o", safe]); assert q.returncode == 0, q.stderr
bad = refused = 0; why = []
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for m in ex.map(one, range(seed0, seed0 + count)):
        if m == "refused": refused += 1
        elif m:
            bad += 1
            if bad <= 4: print("--- " + m)
if count and refused * 3 > count: bad += 1; print("too many programs are refused: the generator does not fit the language any more")
print(f"{count - max(bad, 0) - refused} of {count - refused} programs share nothing they should not, {refused} refused")
for w in sorted(set(why))[:6]: print("  refused:", w[:160])
if not bad: shutil.rmtree(tmp)
sys.exit(bad > 0)
