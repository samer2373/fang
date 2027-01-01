#!/usr/bin/env python3
"""Sources that somebody else wrote and that mean no good: what they can do to whoever checks, builds, audits or packs them. usage: tricks_test.py FANG"""
import json, os, re, subprocess, sys, tempfile, shutil
fang = os.path.abspath(sys.argv[1]); t = tempfile.mkdtemp(prefix="fang-tricks-"); bad = []; n = 0; nt = os.name == "nt"
if sys.platform == "linux": import resource
def fence(): sys.platform == "linux" and resource.setrlimit(resource.RLIMIT_DATA, (3 << 30, 3 << 30))
def go(*a, cwd=t, **k):
    try: r = subprocess.run([fang, *a], cwd=cwd, capture_output=True, timeout=40, preexec_fn=None if nt else fence, **k)
    except subprocess.TimeoutExpired: return 999, "too slow"
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
def put(name, text): os.makedirs(os.path.dirname(f"{t}/{name}"), exist_ok=True); open(f"{t}/{name}", "wb").write(text if isinstance(text, bytes) else text.encode())
def check(name, got, rc, *wants, no=()):
    global n; n += 1
    if got[0] != rc or any(w not in got[1] for w in wants) or any(w in got[1] for w in no): bad.append(f"{name}: exit {got[0]}, wanted {rc}, {wants} and not {no}\n{got[1][:600]!r}")
# messages for a terminal: nothing in them moves the cursor, sets a title or hides what comes next
own = re.compile("\x1b\\[[0-9;]*m")
def clean(name, got, rc, *wants):
    check(name, got, rc, *wants); left = own.sub("", got[1])
    if re.search("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", left): bad.append(f"{name}: {left!r}")
E = "\x1b]0;owned\x07\x1b[2J"
for i, src in enumerate((f"fn main() {{\n    let x = 1 {E}\n}}\n", f'fn main() {{\n    print("a{E}b" + 1)\n}}\n', f'use "x{E}"\nfn main() {{}}\n', f'use "std/{E}"\nfn main() {{}}\n', f'fn main() {{ print(embed("x{E}")) }}\n', 'fn main() { let \u202ex = 1 }\n', "fn main() { nope() } // \x9b2J \u2066\n")):
    put("esc.fang", src); clean(f"a terminal, {i}", go("check", "esc.fang"), 1); r = go("check", "--json", "esc.fang")
    if r[1].startswith("{"): json.loads(r[1].splitlines()[0])
# what an editor shows differently from what is compiled
put("turned.fang", "fn main() {\n    let ok = true // \u202e } gnp\u2066 hi\n    print(ok)\n}\n"); clean("turned text", go("run", "turned.fang"), 0, "warning", "U+202E", "turned.fang:2:22", "true")
put("line.fang", b"fn main() {\n    print(1) // and then\r    print(2)\n}\n"); check("half a line end", go("check", "line.fang"), 0, "hidden-line", "line.fang:2:25")
put("windows.fang", b"fn main() {\r\n    print(1)\r\n}\r\n"); check("lines of Windows", go("check", "windows.fang"), 0, no=("warning",))
put("arabic.fang", "// \u0645\u0631\u062d\u0628\u0627\nfn main() { print(\"\u05e9\u05dc\u05d5\u05dd \u200f!\") }\n"); check("writing that goes left by itself", go("check", "arabic.fang"), 0, no=("warning",))
# sizes, constants and types that grow with every line
put("huge.fang", "struct A { x: [16777216]i64 }\nstruct B { x: [16777216]A }\nstruct C { x: [65536]B, y: i64 }\nfn main() {\n    var c = C{}\n    c.x[5].x[7].x[9] = 4\n    print(c.y)\n}\n")
for m in ("--dev", "--release"): check(f"a value of more bytes than can be counted {m}", go("run", m, "huge.fang"), 1, "type-size")
put("huge.fang", "struct A { x: [16777216]i64 }\nstruct B { x: [32]A, y: i64 }\nfn main() {\n    var c = List<B>{}\n    c.push(B{})\n    c[0].x[31].x[5] = 4\n}\n"); check("4 GB and 8 bytes", go("run", "huge.fang"), 1, "type-size")
big = lambda *k: "struct A { x: [16777216]i64 }\nfn f(n: i64) -> i64 {\n" + "".join(f"    var v{i} = [A{{}}; {x}]\n    v{i}[n].x[n] = 1\n" for i, x in enumerate(k)) + "    return v0[n].x[n]\n}\nfn main() {\n    if args().len > 1 { print(f(args().len)) }\n    print(1)\n}\n"
if sys.platform == "linux" and os.uname().machine == "x86_64": put("frame.fang", big(15, 15, 2).replace("var v0 =", "var v0: [15]A =").replace("var v1 =", "var v1: [15]A =").replace("var v2 =", "var v2: [2]A =")); check("variables of 4 GB", go("run", "--dev", "frame.fang"), 1, "type-size", "the variables of this function", "frame.fang:2:4")
twice = "".join(f"struct S{i} {{ a: S{i+1}, b: S{i+1} }}\n" for i in range(60)) + "struct S60 { x: i64 }\n"
for i, use in enumerate(("    print(s == s)\n", "    print(1)\n", "    print(s)\n")): put("twice.fang", f"{twice}fn main() {{\n    var s = S0{{}}\n{use}}}\n"); check(f"twice and twice again {i}", go("check", "twice.fang"), 1, "type-size")
put("twice.fang", twice.replace("S60", "S22").split("struct S22 { a")[0] + "struct S22 { x: i64 }\nfn main() {\n    var s = S0{}\n    print(1)\n}\n"); check("twice, 22 times", go("check", "twice.fang"), 0)
put("sum.fang", "const A0 = \"aaaaaaaaaaaaaaaa\"\n" + "".join(f"const A{i+1} = A{i} + A{i}\n" for i in range(40)) + "fn main() { print(A40.len) }\n"); check("a constant that doubles", go("check", "sum.fang"), 1, "const-size")
put("sum.fang", "const A0 = \"a\"\n" + "".join(f"const A{i+1} = A{i} + A{i}\n" for i in range(8)) + "fn main() { print(A8.len) }\n"); check("one that doubles 8 times", go("run", "sum.fang"), 0, "256")
put("fan.fang", "".join(f"fn g{i}<T>(x: T) -> i64 {{ return g{i+1}([x]) + g{i+1}((x, x)) }}\n" for i in range(30)) + "fn g30<T>(x: T) -> i64 { return 1 }\nfn main() { print(g0(1)) }\n"); check("functions for ever more types", go("check", "fan.fang"), 1, "endless-types")
# the audit: as JSON it cannot be made to say something else, and it names what a link stands for
put("audit/in", "x"); put("audit/a.fang", 'fn main() { print(embed("in\\",\\"z\\":\\"")) }\n')
if not nt:
    put("outside", "hunter2"); put('audit/in","z":"', "x"); r = go("audit", "--json", "a.fang", cwd=f"{t}/audit"); check("audit, names with quotes", r, 0); rows = [json.loads(l) for l in r[1].splitlines()]
    if [x["via"] for x in rows if x["power"] == "embed"] != ['in","z":"']: bad.append(f"audit: {rows}")
    os.symlink("../outside", f"{t}/audit/link"); put("audit/l.fang", 'fn main() { print(embed("link")) }\n'); real = os.path.realpath(f"{t}/outside"); check("audit, a link", go("audit", "l.fang", cwd=f"{t}/audit"), 0, f"embed link (that is {real})")
    # `read=DIR` is this folder and the program's own
    os.makedirs(f"{t}/audit/docs"); check("embed beside what is allowed", go("check", "--allow", "read=docs", "l.fang", cwd=f"{t}/audit"), 1, "not-allowed", real); check("embed what is allowed", go("check", "--allow", "read=docs,read=..", "l.fang", cwd=f"{t}/audit"), 0); check("embed, all allowed", go("check", "--allow", "read", "l.fang", cwd=f"{t}/audit"), 0)
    put("audit/o.fang", 'fn main() { print(embed("in")) }\n'); check("embed beside itself", go("check", "--allow", "read=docs", "o.fang", cwd=f"{t}/audit"), 1, "not-allowed"); check("embed the one file that is allowed", go("check", "--allow", "read=in", "o.fang", cwd=f"{t}/audit"), 0)
    # pipes and devices that are called like sources
    os.mkfifo(f"{t}/pipe.fang"); os.symlink("/dev/zero", f"{t}/zero"); put("wait.fang", 'use "pipe"\nfn main() { print("{embed("zero").len} bytes") }\n'); check("a pipe and a device", go("run", "wait.fang"), 0, "0 bytes")
    put("typed.fang", 'fn main() { print("typed") }\n'); check("a program from a pipe", go("run", "/dev/stdin", input=open(f"{t}/typed.fang", "rb").read()), 0, "typed")
    # a file name is no C
    name = 'a"\nint main;\n#line 1 "b.fang'; put(name, 'fn main() {\n    print("odd")\n}\n'); check("a name with a piece of C", go("build", "-g", name, "-o", "odd"), 0)
    # packing: links do not take a stranger's file along, and are not written through
    put("pack/p.fang", 'fn main() { print("p") }\n'); put("precious", "mine"); os.symlink("../outside", f"{t}/pack/README.md"); put("pack/LICENSE", "MIT"); os.makedirs(f"{t}/pack/dist"); os.symlink("../../precious", f"{t}/pack/dist/SHA256SUMS")
    own_kind = {"linux": "linux-", "darwin": "macos-"}.get(sys.platform, "linux-") + ("arm64" if os.uname().machine in ("arm64", "aarch64") else "x64")
    check("release", go("release", "p.fang", "--target", own_kind, cwd=f"{t}/pack"), 0, "README.md is a link to")
    names = subprocess.run(["tar", "tzf", f"{t}/pack/dist/p-{own_kind}.tar.gz"], capture_output=True, text=True).stdout.split(); n += 2
    if names != ["p/p", "p/LICENSE"]: bad.append(f"release took {names}")
    if open(f"{t}/precious").read() != "mine": bad.append("release wrote through a link")
for b in bad: print(b)
print(f"tricks: {n} checked, {len(bad)} failed"); shutil.rmtree(t, ignore_errors=True); sys.exit(bool(bad))
