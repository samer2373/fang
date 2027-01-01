#!/usr/bin/env python3
"""`show(ys[0..6], grow(mut ys))`: a slice waits while a later argument lets its list grow and writes to it. What `show` sees must not depend on how much room
the list had: see `firm_up` in src/views.fang. Every place of a list with every way to take the slice, to hand it over and to change the list; in each program
the same list with no room, some, a lot, and as the newest thing in memory, where it can grow without moving. All must say the same.
To see that this finds something, let `firm_up` return at once.
usage: table_room.py FANG [--release] [EVERY] [--was FANG_1_0: what that one took must still be taken, and when nothing moves the answers must be the same]"""
import os, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
args = sys.argv[1:]; was = os.path.abspath(args[args.index("--was") + 1]) if "--was" in args else None
if was: del args[args.index("--was"):args.index("--was") + 2]
fang = os.path.abspath(args[0]); mode = "--release" if "--release" in args else "--dev"; every = int(([a for a in args[1:] if a.isdigit()] or ["1"])[0])
tmp = tempfile.mkdtemp(prefix="fang-room-")
PRE = '''struct In { k: i64, xs: List<T> }
struct Out { xs: List<T>, in: In, rows: List<List<T>>, all: List<In>, m: Map<i64, List<T>>, two: [2]List<T>, r: &mut In}
struct V { n: i64, s: []T }
struct Two { s: []T, n: i64 }
// room: 0 none, 1 some, 2 a lot, 3 as it comes; 4 to 7 the same, but the newest thing in memory
fn mk(room: i64) -> List<T> {
    var xs: List<T> = []
    if room % 4 == 2 { for i in 0..50 { xs.push(AT(i)) } } else { for i in 0..6 { xs.push(AT(i)) } }
    xs.truncate(6)
    if room % 4 == 0 { xs = [AT(0), AT(1), AT(2), AT(3), AT(4), AT(5)] }
    if room % 4 == 1 { xs.push(AT(6)); xs.push(AT(7)); xs.push(AT(8)); xs.truncate(6) }
    return xs
}
fn behind(room: i64) -> i64 {
    if room >= 4 { return 0 }
    var zs: List<i64> = []
    for i in 0..20 { zs.push(i) }
    return zs.len - 20
}
fn out(room: i64) -> Out {
    var o = Out{xs: mk(0), in: In{k: 1, xs: mk(0)}, rows: [mk(0), mk(0)], all: [In{k: 1, xs: mk(0)}, In{k: 2, xs: mk(0)}], two: [mk(0), mk(0)], r: new In{k: 1, xs: mk(0)}}
    o.m[1] = mk(0)
    return o
}
fn show(s: []T, n: i64) -> str { return "{s} {n}" }
fn show_n(n: i64, s: []T, m: i64) -> str { return "{n} {s} {m}" }
fn show_v(v: V, n: i64) -> str { return "{v.s} {v.n} {n}" }
fn show_two(t: Two) -> str { return "{t.s} {t.n}" }
fn show_all(s: [][]T, n: i64) -> str { return "{s[0]} {s[1]} {n}" }
fn V.told(self, n: i64) -> str { return "{self.s} {self.n} {n}" }
fn some(xs: []T) -> []T { return xs[0..xs.len - 1] }
fn of_in(x: In) -> []T { return x.xs[0..3] }
fn of_out(o: Out) -> []T { return PLACE[0..3] }
fn of_far(o: &mut Out) -> []T { return PLACE[0..3] }
fn first(mut xs: List<T>) -> []T { xs[1] = AT(50); return xs[0..3] }
fn twice(n: i64) -> i64 { return n * 2 }
fn push1(mut xs: List<T>) -> i64 { xs.push(AT(7)); xs[0] = AT(99); return xs.len }
fn push9(mut xs: List<T>) -> i64 { for i in 0..90 { xs.push(AT(i)); xs[i % 6] = AT(99) }; return xs.len }
fn put(mut xs: List<T>) -> i64 { xs[1] = AT(77); return xs.len }
fn both(mut xs: List<T>) -> i64 { xs[2] = AT(77); xs.push(AT(7)); xs[1] = AT(99); xs.push(AT(8)); xs[0] = AT(98); return xs.len }
fn empty(mut xs: List<T>) -> i64 { xs.clear(); for i in 0..9 { xs.push(AT(60 + i)) }; return xs.len }
fn front(mut xs: List<T>) -> i64 { xs.insert(0, AT(40)); xs[1] = AT(99); return xs.len }
fn less(mut xs: List<T>) -> i64 { let _ = xs.pop(); xs.push(AT(7)); xs.push(AT(8)); xs[1] = AT(99); return xs.len }
fn maybe(mut xs: List<T>) -> i64 { if xs.len > 100 { xs.push(AT(1)) }; xs[1] = AT(99); return xs.len }
fn in_out(mut o: Out) -> i64 { return both(mut PLACE) }
fn in_far(o: &mut Out) -> i64 { return both(mut PLACE) }
fn Out.more(mut self) -> i64 { let n = both(mut SELF); return n }
fn nth(n: i64) -> i64 { return n }
'''
PLACES = ["o.xs", "o.in.xs", "o.rows[1]", "o.all[nth(1)].xs", "o.m[1]", "o.two[1]", "o.r.xs"]
GETS = ["P[0..3]", "P.view()", "P", "P[0..5][1..4]", "some(P)", "some(P[0..5])", "some(some(P))", "if P.len > 3 { P[0..3] } else { P[0..1] }", "first(mut P)", "of_out(o)", "P[2..]", "V{n: 1, s: P[0..3]}.s", "FAR"]
USES = ["show(GET, GROW)", "show(GET, 1 + GROW)", "show_n(1, GET, GROW)", "show_v(V{n: 1, s: GET}, GROW)", "show_v(V{s: GET, n: GROW}, 1)", "show_two(Two{s: GET, n: GROW})", "show_all([GET, P[0..2]], GROW)", "V{n: 1, s: GET}.told(GROW)", "show(GET, GROW) + show(GET, GROW)", "show(GET, twice(GROW))",
        "show(GET, if room >= 0 {\n        GROW\n    } else { 1 })", "show(some(GET[0..]), GROW)", "sh(GET, GROW)", "show_n(GROW, GET, GROW)", "show(GET, GROW + GROW)"]
GROWS = ["push1(mut P)", "push9(mut P)", "put(mut P)", "both(mut P)", "empty(mut P)", "front(mut P)", "less(mut P)", "maybe(mut P)", "in_out(mut o)", "o.more()", "if P.len > 3 {\n        P.push(AT(7))\n        P[0] = AT(99)\n        5\n    } else { 1 }", "IN_FAR"]
HOLDS = [("fn C(room: i64) {\n    var o = out(room)\n    P = mk(room)\n    BODY\n}", "C(room)"), ("fn C(mut o: Out, room: i64) {\n    P = mk(room)\n    BODY\n}", "var o = out(room)\n        C(mut o, room)"), ("fn C(o: &mut Out, room: i64) {\n    P = mk(room)\n    BODY\n}", "C(new out(room), room)"), ("fn C(room: i64) {\n    var os = [out(room)]\n    P = mk(room)\n    BODY\n}", "C(room)")]
KINDS = [("i64", "{0}"), ("u8", "({0}) as u8"), ("str", 't({0})')]
def program(place, get, use, grow, hold, kind):
    c, call = hold
    o = "os[0]" if "var os" in c else "o"
    if "nth" in place and "mut P" in get: return None        # the one thing that is left: the place cannot be worked out twice
    far = "&mut Out" in c
    if get == "FAR" or grow == "IN_FAR":
        if not far: return None
        get, grow = get.replace("FAR", "of_far(o)"), grow.replace("IN_FAR", "in_far(o)")
    if get == "P[2..]": get = "P[2..]"
    body = "let n = behind(room)\n    " + ("let sh = |s: []T, n: i64| show(s, n)\n    " if "sh(" in use.replace("show(", "") else "") + "print(" + use.replace("GROW", grow).replace("GET", get) + ")\n    print(P)\n    if n > 0 { print(n) }"
    c = c.replace("BODY", body)
    c = re.sub(r"(?<![\w.])o(?=[.,)])", o, c) if o != "o" else c
    text = PRE + c.replace("P ", o + place[1:] + " ").replace("P\n", o + place[1:] + "\n")
    text = re.sub(r"(?<!\w)P(?!\w)", lambda m: o + place[1:], text).replace("PLACE", place).replace("SELF", "self" + place[1:])
    t, at = kind
    text += "fn t(n: i64) -> str { return \"<{n}>\" }\nfn main() {\n    for room in 0..8 {\n        print(\"room {room}\")\n        " + call + "\n    }\n}\n"
    text = re.sub(r"AT\(((?:[^()]|\([^()]*\))*)\)", lambda m: at.format(m.group(1)), text)
    text = text.replace("List<T>", f"List<{t}>").replace("[]T", f"[]{t}")
    return text
cases = []
for a, p in enumerate(PLACES):
    for b, g in enumerate(GETS):
        for c, u in enumerate(USES):
            for d, w in enumerate(GROWS):
                for e, h in enumerate(HOLDS):
                    x = program(p, g, u, w, h, KINDS[(a + b + c + d + e) % 3])
                    if x: cases.append((u.count("GROW"), f"{p} | {g} | {u} | {w} | hold {e} | {KINDS[(a + b + c + d + e) % 3][0]}", x))
n_all = len(cases); cases = cases[::every]
def run(f, i, text):
    p = f"{tmp}/{os.path.basename(f)}{i}.fang"; open(p, "w").write(text)
    r = subprocess.run([f, "run", mode, p], capture_output=True, text=True, timeout=240); os.remove(p)
    return r.returncode, r.stdout, r.stderr
def one(k):
    i, (grows, name, text) = k
    code, out, err = run(fang, i, text)
    if code:
        why = re.search(r"error\S*?\[(?:\x1b\[\d*m)?([\w-]+)", re.sub(r"\x1b\[[\d;]*m", "", out + err)); why = why.group(1) if why else "stopped"
        if was and run(was, i, text)[0] == 0: return "bad", name + ": 1.0 takes it, now: " + re.sub(r"\x1b\[[\d;]*m", "", (out + err))[:500], text
        return ("no", why, None) if why in ("stale-view", "aliased-mut") else ("bad", name + ": " + re.sub(r"\x1b\[[\d;]*m", "", out + err)[:600], text)
    parts = [x.split("\n", 1)[1] for x in out.split("room ")[1:]]
    if len(parts) != 8 or any(x != parts[0] for x in parts): return "bad", name + ":\n" + out, text
    if was and grows == 1:      # (two: the first one makes room)
        c, o, _ = run(was, i, text)
        if c == 0 and o.split("room ")[1].split("\n", 1)[1] != parts[0]: return "bad", name + ": with no room 1.0 says\n" + o.split("room ")[1] + "now\n" + parts[0], text
    return "ok", "", None
ok, no, bad = 0, {}, []
with cf.ThreadPoolExecutor(4) as ex:
    for what, why, text in ex.map(one, enumerate(cases)):
        if what == "ok": ok += 1
        elif what == "no": no[why] = no.get(why, 0) + 1
        else:
            bad.append(why)
            if len(bad) <= 5: print("WRONG", why); open(f"{tmp}/bad{len(bad)}.fang", "w").write(text)
if not bad: shutil.rmtree(tmp)
print(f"table_room {mode[2:]}: {len(cases)} of {n_all} programs, {ok} say the same whatever room there is, {sum(no.values())} refused {no}, {len(bad)} wrong" + (f", see {tmp}" if bad else ""))
sys.exit(1 if bad else 0)
