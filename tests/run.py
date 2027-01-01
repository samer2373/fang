#!/usr/bin/env python3
"""Fang's test runner: language tests, compile errors and run-time traps on both backends."""
import subprocess, sys, os, re, json, socket, tempfile, time, shutil, concurrent.futures as cf
os.environ["FANG_INSIDE"] = "1"        # tls.fang, net.fang and regex_probe.fang look inside the library
fang = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./fang")
here = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(prefix="fang-tests-")
os.environ["TMPDIR"] = tmp  # what the programs and scripts started here leave behind goes away with it
os.environ.pop("DISPLAY", None)  # no test opens a window on the screen of whoever runs this
bad = []
def cases(name):
    out = []
    for part in open(f"{here}/{name}", encoding="utf-8").read().split("### ")[1:]:
        head, body = part.split("\n", 1)
        out.append((head.strip(), body))
    return out
def fail(kind, i, want, got, src):
    bad.append(f"{kind} #{i}: wanted `{want}`\n--- source\n{src}--- got\n{got}\n")
def one_error(a):
    i, (code, src) = a
    p = f"{tmp}/e{i}.fang"; open(p, "w", encoding="utf-8").write(src)
    r = subprocess.run([fang, "check", p, "--json"], capture_output=True, text=True, encoding="utf-8", timeout=60)
    code, _, says = code.partition(": ")     # `### code: words that the advice has`
    if r.returncode != 1 or f'"code":"{code}"' not in r.stdout or says not in r.stdout: fail("error", i, code, r.stdout + r.stderr, src)
def one_trap(a):
    i, mode, (msg, src) = a
    p = f"{tmp}/t{i}{mode}.fang"; open(p, "w", encoding="utf-8").write(src)
    r = subprocess.run([fang, "build", mode, p, "-o", p[:-5]], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode: return fail("trap " + mode, i, msg, r.stdout + r.stderr, src)
    r = subprocess.run([p[:-5]], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 101 or msg not in r.stderr: fail("trap " + mode, i, msg, f"exit {r.returncode}: {r.stdout}{r.stderr}", src)
errs = list(enumerate(cases("errors.txt")))
traps = [(i, m, c) for i, c in enumerate(cases("traps.txt")) for m in ("--dev", "--release")]
with cf.ThreadPoolExecutor(8) as ex:
    list(ex.map(one_error, errs)); list(ex.map(one_trap, traps))
n = len(errs) + len(traps)
def one_file(a):
    f, m = a
    r = subprocess.run([fang, "test", m, f"{here}/{f}"], capture_output=True, text=True, encoding="utf-8", timeout=300)
    if r.returncode: bad.append(f"{f} {m}\n{r.stdout[-400:]}{r.stderr}")
    return r.stdout.count("ok\033")
with cf.ThreadPoolExecutor(8) as ex:
    n += sum(ex.map(one_file, [(f, m) for f in sorted(x for x in os.listdir(here) if x.endswith(".fang")) for m in ("--dev", "--release", "-g") if m != "-g" or f in ("rows.fang", "lambdas.fang", "lang.fang", "extern.fang", "slices.fang")]))
# hunting, grading and permissions
def tool(name, args, rc, *wants, no=()):
    global n; n += 1
    r = subprocess.run([fang, *args], capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=here); t = r.stdout + r.stderr
    if r.returncode != rc or any(w not in t for w in wants) or any(w in t for w in no): bad.append(f"{name}: exit {r.returncode}, wanted {rc} and {wants}\n{t[:1500]}")
    return r.stdout
rep = [json.loads(l) for l in tool("hunt", ["hunt", "hunt_bugs.fang", "--json"], 1).splitlines()]
want = json.loads(open(f"{here}/hunt_bugs.json", encoding="utf-8").read())
n += len(want)
for f, (status, small) in want.items():
    g = [r for r in rep if r["function"] == f]
    if not g or g[0]["status"] != status or small not in g[0]["test"]: bad.append(f"hunt {f}: wanted {status} {small}, got {g}")
for r in rep:                                   # every suggested test must compile and fail
    if r["status"] == "bug" and r["function"] != "spin":
        n += 1; p = f"{tmp}/h.fang"; open(p, "w", encoding="utf-8").write(open(f"{here}/hunt_bugs.fang", encoding="utf-8").read() + "\n" + r["test"])
        if subprocess.run([fang, "test", p], capture_output=True, timeout=60).returncode != 101: bad.append(f"suggested test for {r['function']} does not fail:\n{r['test']}")
tool("grade", ["hunt", "../examples/hunt.fang", "--grade"], 0, "ok ", "planted bugs caught")
tool("the README's example", ["hunt", "../examples/split.fang"], 1, "after 1 input:", "let people: i64 = 2")
tool("audit", ["audit", "power.fang"], 0, "main -> helper -> load -> read_file", no=("run other",))
tool("allow none", ["run", "--allow", "none", "power.fang"], 1, "not-allowed")
os.environ["FANG_SECRET"] = "hunter2"
tool("env open", ["run", "--allow", "read", "power_env.fang"], 0, "hunter2 true true", "warning", "main -> env")
tool("env named", ["run", "--allow", "read", "--env", "HOME", "power_env.fang"], 0, "- true false", no=("warning",))
tool("env named release", ["run", "--release", "--env", "HOME,LANG", "power_env.fang"], 0, "- true false")
tool("env none", ["run", "--env", "none", "power_env.fang"], 1, "not-allowed", "main -> env")
tool("env wrong", ["run", "--env", "A=b", "power_env.fang"], 2, "--env takes none")
del os.environ["FANG_SECRET"]
for a in (["help"], ["--help"], ["run", "--help"], ["build", "-h"]): tool(f"help {a}", a, 0, "fang run   FILE")
tool("allow read", ["run", "--allow", "read", "power.fang"], 0, "locked true 2999997")
tool("allow read release", ["run", "--release", "--allow", "read", "power.fang"], 0, "locked true 2999997")
tool("allow write only", ["run", "--allow", "write", "power_files.fang"], 1, "not-allowed")
tool("allow files", ["run", "--allow", "read,write", "power_files.fang"], 0, "files fine 4950")
tool("allow files release", ["run", "--release", "--allow", "read,write", "power_files.fang"], 0, "files fine 4950")
if os.path.exists("/bin/true"): tool("allow run", ["run", "--allow", "run", "power_run.fang"], 0, "started 0 text"); tool("allow run only", ["run", "--allow", "read", "power_run.fang"], 1, "not-allowed")
# one folder, one computer
part = f"{tmp}/part"; l = socket.create_server(("127.0.0.1", 0)); port = l.getsockname()[1]
for m in ("--dev", "--release"):
    shutil.rmtree(part, ignore_errors=True); os.makedirs(f"{part}/in"); os.makedirs(f"{part}/out"); os.symlink("../secret", f"{part}/in/link")
    for f, t in (("in/a", "A"), ("secret", "S"), ("one", "1")): open(f"{part}/{f}", "w").write(t)
    n += 1; r = subprocess.run([fang, "run", m, "--allow", f"read={part}/in,read={part}/one,write={part}/out,connect=LOCALHOST:{port}", "power_part.fang", part, str(port)], capture_output=True, text=True, cwd=here)
    if r.stdout.replace(str(port), "PORT") != open(f"{here}/power_part.out").read() or r.returncode: bad.append(f"power_part {m}: {r.stdout}{r.stderr}")
# the kernel keeps the port even if the library has forgotten it, and a program outside of everything starts and computes
n += 1; r = subprocess.run([fang, "run", "--allow", "read,connect=127.0.0.1:1", "-"], input='//! looks inside the standard library\nuse "std/net"\nfn main() {{ print(match __race("127.0.0.1", {}, ["\\x7f\\0\\0\\x01"], clock_ns() + 2000000000) {{ .Ok(c) => "yes", .Err(e) => e }}) }}'.format(port), capture_output=True, text=True, env={**os.environ, "FANG_INSIDE": "1"})
if "not permitted" not in r.stdout: bad.append(f"kernel lock of a port: {r.stdout}{r.stderr}")
for what, want in ((f"read={part}/nix", "there is no such file"), ("write=/nix/x,read", "make it first")): tool(f"allow {what}", ["run", "--allow", what + ",read=.,write=.,net,connect", "power_files.fang"], 3, want)
for what, want in (("run,read=.", "kept by the Linux kernel"), ("net=80", "only read=DIR"), ("read=", "only read=DIR"), ("connect=a:x", "is not a port"), ("connect=a:65536", "is not a port"), ("read=`", "only read=DIR")): tool(f"allow {what}", ["run", "--allow", what, "power.fang"], 2, want)
tool("allow part elsewhere", ["build", "--target", "windows-x64", "--allow", "read=.", "power.fang", "-o", f"{tmp}/w"], 2, "there are only read and write")
n += 1; r = subprocess.run([fang, "run", "-", "x", "y"], input='fn main() { print("{args().len} {read_stdin().len}") }', capture_output=True, text=True)
if r.stdout != "3 0\n": bad.append(f"run -: {r.stdout}{r.stderr}")
n += 1; r = subprocess.run([fang, "check", "-"], input='fn main() { print(x) }', capture_output=True, text=True)
if r.returncode != 1 or "-:1:19" not in r.stdout + r.stderr: bad.append(f"check -: {r.stdout}{r.stderr}")
tool("server not allowed", ["run", "--allow", "read,write,run", "http_server.fang"], 1, "not-allowed", "use the network")
tool("audit server", ["audit", "http_server.fang"], 0, "accept network connections", "read files", no=("run other",))
for m in ([], ["--release"]): tool("allow read in parts", ["run", *m, "--allow", "read", "power_parts.fang"], 0, "parts fine true")
tool("parts not allowed", ["run", "--allow", "write", "power_parts.fang"], 1, "not-allowed", "open_lines")
tool("no lock", ["run", "power.fang"], 0, "locked false")
# a call that can never be right is refused by whatever is asked, not only by `check`
broken = f"{tmp}/broken.fang"; open(broken, "w").write('fn pos(x: i64) -> i64 requires x > 0 { return x }\nfn main() { print("{6 * 7} begins"); print(pos(0)) }\n')
for how in (["check"], ["run"], ["run", "--release"], ["build", "--dev", "-o", f"{tmp}/b"], ["run", "--no-prove"]): tool("broken contract, " + " ".join(how[:2]), [*how, broken], 1, "contract-broken", no=("42 begins",))
# what begins with `__` belongs to its file, whatever it is
open(f"{tmp}/acct.fang", "w").write("struct Acct { __n: i64, name: str }\nenum Tok { __Hidden(i64), Open }\nfn acct() -> Acct { return Acct{__n: 1, name: \"a\"} }\nfn Acct.__secret(self) -> i64 { return self.__n }\nfn Acct.open(self) -> i64 { return self.__secret() }\nfn tok() -> Tok { return .__Hidden(3) }\n")
for i, (use, code, say) in enumerate((("acct().open()", 0, "1"), ("acct().__secret()", 1, "`__"), ("acct().__n", 1, "can only be used in the file"), ("Tok.__Hidden(3)", 1, "`__"), ("match tok() { .__Hidden(n) => n, .Open => 0 }", 1, "`__"), ("match tok() { .Open => 0, else => 5 }", 0, "5"))):
    f = f"{tmp}/uses{i}.fang"; open(f, "w").write(f'use "acct"\nfn main() {{ print({use}) }}\n'); tool("private " + use[:12], ["run", f], code, say)
# the test that `hunt` writes compiles
f = f"{tmp}/hunted.fang"; open(f, "w").write("fn parse(x: i64) -> Result<i64, str> ensures x != 0 { .Ok(x) }\nfn main() { }\n")
tool("hunt a result", ["hunt", f, "--runs", "100"], 1, "let _ = parse(x)")
# what a crash says: the way there, once, whatever fails and however many threads
crash = f"{tmp}/crash.fang"; open(crash, "w", encoding="utf-8").write('''use "std/json"
struct Cart { items: List<i64> }
fn Cart.price(self, i: i64) -> i64 { return self.items[i] }
fn total(c: Cart, n: i64) -> i64 {
    var t = 0
    for i in 0..n { t += c.price(i) }
    return t
}
fn deep(n: i64) -> i64 { return if n == 0 { 0 } else { deep(n + 1) * 3 + deep(n + 2) } }
fn main() {
    let c = Cart{items: [1, 2]}
    var out = [0; 900]
    match args()[1] {
        "index" => { print(total(c, 3)) }
        "must" => { print(must(read_json<Cart>("nope")).items.len) }
        "sort" => {
            var xs = [3, 1, 2]
            xs.sort_by(|a, b| c.price(a) < b)
        }
        "deep" => { print(deep(1)) }
        "full" => {
            var all = List<Cart>{}
            while true { all.push(c) }
        }
        "threads" => { par for i in 0..900 { out[i] = total(Cart{items: [1, 2]}, i + 3) } }
        "twice" => {
            print(first("{c.items.len}"))
            print(first(args()[1]))
        }
        else => { par for i in 0..900 { out[i] = deep(i + 1) } }
    }
}
fn first(s: str) -> i64 { return s.parse_int()! }
test "adds up" { assert(total(Cart{items: [1]}, 2) == 1) }
''')
import platform
linux = sys.platform == "linux" and platform.machine() in ("x86_64", "aarch64")
def crashed(what, *wants, no=(), **how):
    for m in ("--dev", "--release"):
        global n; n += 1
        r = subprocess.run([fang, "run", m, crash, what], capture_output=True, text=True, encoding="utf-8", timeout=120, **how)
        t = r.stderr.replace(crash, "crash"); w = wants if m == "--dev" else wants[:1] if not linux else wants[:3] if what == "deep" else wants
        if r.returncode != 101 or t.count("fang: ") != 1 or any(x not in t for x in w) or any(x in t for x in no): bad.append(f"crash {what} {m}: exit {r.returncode}\n{t[:1500]}")
crashed("index", "crash:3:55: index 2 out of bounds", "\n    called from crash:6 in total\n    called from crash:14 in main\n")
crashed("must", "fang: panic: ", "\n    called from crash:15 in main\n")
crashed("twice", "crash:33:", "\n    called from crash:28 in main\n", no=("crash:27 in",))
crashed("sort", "crash:3:55: index 2 out of bounds", "\n    called from crash:18 in lambda\n", "\n    called from crash:18 in main\n")
crashed("deep", "fang: stack overflow", "\n    called from crash:9 in deep\n", " more ...\n", "\n    called from crash:20 in main\n")
crashed("full", "out of memory", "\n    called from crash:23 in main\n", env={**os.environ, "FANG_MEMORY": "100", "FANG_TIDY": ""})
if linux:
    # the same in a program that is linked with the system's C library, and from another thread
    n += 1; open(f"{tmp}/crashc.fang", "w", encoding="utf-8").write('extern "c" { fn abs(x: i32) -> i32 }\n' + open(crash, encoding="utf-8").read().replace("fn main() {", "fn main() { print(abs(-4 as i32))"))
    r = subprocess.run([fang, "run", "--release", f"{tmp}/crashc.fang", "index"], capture_output=True, text=True, encoding="utf-8", timeout=120)
    if "crashc.fang:7 in total\n    called from" not in r.stderr or "crashc.fang:15 in main" not in r.stderr: bad.append(f"crash with C: {r.stdout}{r.stderr}")
    crashed("threads", "crash:3:55: index 2 out of bounds", "\n    called from crash:6 in total\n    called from crash:25 in main\n")
if sys.platform == "linux":
    import resource
    def unlimited(): resource.setrlimit(resource.RLIMIT_STACK, (resource.getrlimit(resource.RLIMIT_STACK)[1],) * 2)
    crashed("deep", "fang: stack overflow", preexec_fn=unlimited)
crashed("threads", "crash:3:55: index 2 out of bounds")
crashed("deep threads", "fang: stack overflow")
tool("a failing test", ["test", crash], 101, "adds up \033[31mfailed\033[0m\n", "crash.fang:3:55: index 1 out of bounds", "in total", 'in test "adds up"')
# loops that read what the round before stored, texts that grow in place and texts taken apart piece by piece give what version 1.0.0 gave; the last line of `pieces` stops the program
for name, code in (("text_parts", 0), ("pieces", 101), ("carry", 0), ("alike", 101), ("chains", 101), ("into", 0), ("stays", 0), ("par_memory", 0), ("let_else_view", 0), ("lines_go_on", 0), ("fill_copy", 0)):
    want = open(f"{here}/{name}.out", encoding="utf-8").read()
    for m in ("--dev", "--release"):
        n += 1; subprocess.run([fang, "build", m, f"{here}/{name}.fang", "-o", f"{tmp}/{name}"], timeout=120)
        for limit in ("", "400"):
            r = subprocess.run([f"{tmp}/{name}"], capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "FANG_MEMORY": limit})
            if r.returncode != code or r.stdout != want: bad.append(f"{name} {m} {limit}: {r.returncode} {r.stdout[-300:]}{r.stderr}")
# indices that are checked once before the loop: the same results, and fifteen stops with the place and the words of a check in the loop
want = open(f"{here}/ends.out", encoding="utf-8").read()
for m in (["--dev"], ["--release"], ["--release", "--no-prove"]):
    n += 1; subprocess.run([fang, "build", *m, f"{here}/ends.fang", "-o", f"{tmp}/ends"], timeout=120)
    got = ""
    for i in range(16):
        r = subprocess.run([f"{tmp}/ends", str(i)], capture_output=True, text=True, encoding="utf-8", timeout=120)
        # release builds may leave out the lines of callers that were put in place
        said = [l for l in r.stderr.splitlines() if "called from" not in l]
        got += "\n".join([f"-- {i}", *r.stdout.splitlines(), *(re.sub(r"trap at .*ends\.fang", "trap at ends.fang", l) for l in said), f"exit {r.returncode}"]) + "\n"
    if got != want: bad.append(f"ends {m}: {got}")
# big lists that grow side by side: the same with and without plenty of address space, and no copies of them are left behind
want = open(f"{here}/big_lists.out", encoding="utf-8").read()
open(f"{tmp}/side.fang", "w", encoding="utf-8").write('struct Two { a: List<i64>, b: List<i64> }\nfn main() {\n    var t = Two{a: [], b: []}\n    for i in 0..5000000 { t.a.push(i); t.b.push(i * 2) }\n    print("{t.a[4999999] + t.b[77]}")\n}\n')
for m in ("--dev", "--release"):
    n += 1; subprocess.run([fang, "build", m, f"{here}/big_lists.fang", "-o", f"{tmp}/big_lists"], timeout=120)
    for limit in ("", "400"):
        r = subprocess.run([f"{tmp}/big_lists"], capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "FANG_MEMORY": limit})
        if r.returncode or r.stdout != want: bad.append(f"big lists {m} {limit}: {r.returncode} {r.stdout}{r.stderr}")
    if linux and platform.machine() == "x86_64":
        n += 1; subprocess.run([fang, "build", m, f"{tmp}/side.fang", "-o", f"{tmp}/side"], timeout=120)
        p = subprocess.Popen([f"{tmp}/side"], stdout=subprocess.PIPE); out = p.stdout.read(); _, st, use = os.wait4(p.pid, 0); p.returncode = st
        if st or out != b"5000153\n" or use.ru_maxrss > 150 << 10: bad.append(f"side by side {m}: {st} {out} {use.ru_maxrss} KB, 80 MB are needed")
# files read part by part take the same little memory however large they are
# (not as one text: what this process has needed counts for those it starts, also in the tests below)
with open(f"{tmp}/big.csv", "w", encoding="utf-8") as f: f.writelines(f'{i},"name {i}",{i % 7}\n' for i in range(1000000))
big = f"{tmp}/big.csv".replace(os.sep, "/")
open(f"{tmp}/reads.fang", "w", encoding="utf-8").write(f"""use "std/fs"
use "std/csv"
fn main() {{
    var n = 0
    for l in open_lines("{big}")! {{ n += l.len }}
    for r in csv_reader("{big}")! {{ n += r[2].parse_int()! }}
    print(n)
}}
""")
want = sum(len(f'{i},"name {i}",{i % 7}') + i % 7 for i in range(1000000))
# What a program took at most: its exit code, what it said, KB. A small process starts it, as Linux counts the memory of who starts a program as the program's own.
def most_memory(x):
    r = subprocess.run([sys.executable, "-S", "-c", """import os, subprocess, sys
p = subprocess.Popen([sys.argv[1]], stdout=subprocess.PIPE, text=True); said = p.stdout.read(); _, code, used = os.wait4(p.pid, 0); p.returncode = code
print(code, used.ru_maxrss); print(said, end="")""", x], capture_output=True, text=True, timeout=120)
    first, _, said = r.stdout.partition("\n"); code, kb = first.split()
    return int(code), said, int(kb)
for m in ("--dev", "--release"):
    n += 1; subprocess.run([fang, "build", m, f"{tmp}/reads.fang", "-o", f"{tmp}/reads"], timeout=120)
    r = subprocess.run([f"{tmp}/reads"], capture_output=True, text=True, timeout=120); kb = 0
    if linux:
        # started by a small process: what this one has needed would count for the program
        kb = int(subprocess.run([sys.executable, "-c", "import os, sys; p = os.posix_spawn(sys.argv[1], sys.argv[1:], os.environ, file_actions=[(os.POSIX_SPAWN_OPEN, 1, '/dev/null', os.O_WRONLY, 0)]); print(os.wait4(p, 0)[2].ru_maxrss)", f"{tmp}/reads"], capture_output=True, text=True, timeout=120).stdout)
    if r.returncode or r.stdout != f"{want}\n" or kb > 20 << 10: bad.append(f"reading in parts {m}: {r.returncode} {r.stdout}{r.stderr} {kb} KB")
os.remove(big)
# one test that fails does not keep the others from running, and one that ends the program has not passed
import shutil; shutil.copy(f"{here}/failing.txt", f"{tmp}/failing.fang")
for m in ("--dev", "--release"):
    tool("several failing tests " + m, ["test", m, f"{tmp}/failing.fang"], 101, "3 passed, \033[31m4 failed\033[0m:\n  call\n  both\n  deep\n  leaves\n", "add(1, 2) == 4 }\n    left:  3\n", "    left:  hello\\nworld\n    right: hello 3\n", 'fang: test "leaves" ended the program', "last \033[32mok")
r = subprocess.run([fang, "test", "--json", f"{tmp}/failing.fang"], capture_output=True, text=True, encoding="utf-8", timeout=60)
n += 1; got = [json.loads(l) for l in r.stdout.splitlines()]
if r.returncode != 101 or [g["status"] for g in got].count("passed") != 3 or {"test": "leaves", "status": "ended"} not in got or len(got) != 7: bad.append(f"test --json: {r.returncode} {r.stdout}")
open(f"{tmp}/why.fang", "w", encoding="utf-8").write('fn main() {\n    let a = [1, 2]\n    assert a.len == 2, "never"\n    assert a.len > 2 or\n        a[0] > 1, "only {a.len}: {a}"\n}\n')
for m in ("--dev", "--release"): tool("assert with a text " + m, ["run", m, f"{tmp}/why.fang"], 101, "assertion failed: only 2: [1, 2]\n", "why.fang:4 in main")
tool("some of the tests", ["test", "--only", "one", f"{tmp}/failing.fang"], 0, "one \033[32mok\033[0m\n1 passed\n")
tool("none of the tests", ["test", "--only", "nine", f"{tmp}/failing.fang"], 2, "has `nine` in its name")
open(f"{tmp}/cmd.fang", "w", encoding="utf-8").write('use "std/args"\nstruct Serve { port: i64 }       // options\nstruct Add { kind: str, rest: List<str> }\nfn main() {\n    match read_command([["serve", "Runs the server."], ["add", "Adds a job."]], "A queue of jobs.") {\n        "serve" => { print(read_args(Serve{port: 8080}, "Runs the server.")) }\n        else => { print(read_args(Add{kind: "sum"}, "Adds a job.")) }\n    }\n}\n')
tool("commands", ["run", f"{tmp}/cmd.fang", "add", "a", "--kind", "x"], 0, "Add{kind: x, rest: [a]}"); tool("list of commands", ["run", f"{tmp}/cmd.fang", "--help"], 0, "COMMAND [OPTIONS]\n\n  serve  Runs the server.\n  add    Adds a job.\n")
tool("no such command", ["run", f"{tmp}/cmd.fang", "serv"], 2, "did you mean `serve`?"); tool("options of a command", ["run", f"{tmp}/cmd.fang", "serve", "--port", "x"], 2, "cmd serve: `--port` needs")
tool("debugger names", ["build", "-g", "debug_names.fang", "-o", f"{tempfile.gettempdir()}/fang-g{os.getpid()}"], 0); tool("debug the compiler", ["build", "-g", "../src/main.fang", "-o", f"{tempfile.gettempdir()}/fang-g{os.getpid()}"], 0)
os.path.exists(f"{tempfile.gettempdir()}/fang-g{os.getpid()}") and os.unlink(f"{tempfile.gettempdir()}/fang-g{os.getpid()}")
# a web server over real sockets, on both backends and inside the lock; random programs
took = []
def script(name, *a):
    t = time.time()
    r = subprocess.run([sys.executable, f"{here}/{name}", fang, *a], capture_output=True, text=True, encoding="utf-8", timeout=900)
    if r.returncode: bad.append(f"{name} {a}\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    took.append((time.time() - t, " ".join([name, *a])))
scripts = [("http_unread_test.py", "--dev"), ("http_unread_test.py", "--release"), ("http_test.py", "--dev"), ("http_test.py", "--release"), ("http_test.py", "--release", "net,read,write"), ("http_hosts_test.py", "--dev"), ("http_hosts_test.py", "--release"), ("over_tls.py", "http_hosts_test.py", "--release"), ("table_room.py", "401"), ("table_room.py", "1201", "--release"), ("http_work_test.py", "--dev"), ("http_work_test.py", "--release"), ("http_work_test.py", "--release", "net,read,write"), ("crash_test.py", "12"), ("permit_test.py", "--dev"), ("permit_test.py", "--release"), ("packages_test.py",), ("tricks_test.py",), ("mcp_test.py",), ("mcp_test.py", "--dev"), ("store_full_test.py", "--dev", "20"), ("store_full_test.py", "--release", "20", "4"), ("store_power_test.py", "5", "150"), ("http_slow_test.py", "--dev"), ("http_slow_test.py", "--release"), ("http_live_test.py", "--dev"), ("http_live_test.py", "--release"), ("http_live_test.py", "--release", "net,read,write"), ("../examples/chat/test.py",), ("../examples/stock/test.py", "1", "6000"), ("../examples/postgres/test.py",), ("bind_test.py",), ("tls_lies_test.py", "--dev"), ("tls_lies_test.py", "--release"), ("steady_test.py",), ("library_test.py",), ("acme_test.py", "--dev"), ("acme_test.py", "--release"), ("postgres_test.py", "--dev"), ("postgres_test.py", "--release"), ("net_test.py", "--dev"), ("net_test.py", "--release"), ("net_test.py", "--release", "connect"), ("tls_test.py", "--dev"), ("tls_test.py", "--release", "connect"), ("revoked_test.py", "--dev"), ("revoked_test.py", "--release", "connect"), ("https_test.py", "--dev"), ("https_test.py", "--release", "net,read"), ("over_tls.py", "http_test.py", "--release"), ("over_tls.py", "http_work_test.py", "--dev"), ("over_tls.py", "http_live_test.py", "--dev"), ("over_tls.py", "http_live_test.py", "--release"), ("over_tls.py", "http_slow_test.py", "--release"), ("live_test.py", "--dev"), ("live_test.py", "--release", "connect"), ("fetch_test.py", "--dev"), ("fetch_test.py", "--release", "connect"), ("wipe_test.py", "--dev"), ("wipe_test.py", "--release"),
    ("fuzz_math.py", "2000"), ("fuzz_sort.py", "60"), ("sha_test.py",), ("fuzz_find.py", "3000"), ("fuzz_floats.py", "20000"), ("fuzz_values.py", "150"), ("fuzz_values.py", "60", "1", "scratch"), ("fuzz.py", "60"), ("fuzz_share.py", "150"), ("fuzz_callee.py", "60"), ("fuzz_mixed.py", "12"), ("fuzz_views.py", "400"), ("fuzz_par.py", "300"), ("table_views.py",), ("table_lent.py",), ("table_lend.py", "--release", "167"), ("table_lend.py", "67"), ("table_apart.py",), ("table_reach.py",), ("table_race.py",), ("table_values.py",), ("table_names.py",), ("table_fields.py", "--dev", "23"), ("table_fields.py", "--release", "401"), ("table_names.py", "--release", "20"), ("pairs.py",), ("fuzz_sums.py", "25"), ("regex_test.py", "10000"), ("image_test.py", "600"), ("image_test.py", "1500", "2", "--release"), ("zip_test.py", "500"), ("zip_test.py", "300", "2", "--release"), ("regex_test.py", "5000", "2", "--release"), ("fuzz_syntax.py", "600"), ("fuzz_patterns.py", "300"), ("fuzz_rows.py", "120"), ("fuzz_alike.py", "30"), ("fuzz_tidy.py", "60"), ("fuzz_refs.py", "60"), ("fuzz_fields.py", "150"), ("fuzz_texts.py", "150"), ("fuzz_carry.py", "60"), ("fuzz_index.py", "20"), ("fuzz_chains.py", "25"), ("input_test.py", "--dev"), ("input_test.py", "--release"), ("storm.py",), ("fuzz_strangers.py", "10")]
# many at once, but never more than half of the processors: some of them measure time
n += len(scripts)
with cf.ThreadPoolExecutor(max(4, min(10, (os.cpu_count() or 4) // 2))) as ex: list(ex.map(lambda a: script(*a), scripts))
if "--times" in sys.argv: print("\n".join(f"{t:6.1f} s {name}" for t, name in sorted(took)[:-9:-1]))
for m in ("--dev", "--release"): tool("notes " + m, ["test", m, "../examples/notes/main.fang"], 0)
# the example app, a new app made from it, and the formatter
for d in (f"{here}/../examples/tasks", f"{tmp}/newapp"):
    n += 1
    if d.startswith(tmp): subprocess.run([fang, "new", d], capture_output=True)
    r = subprocess.run(["sh", f"{d}/test.sh"], capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "FANG": fang})
    if r.returncode or "all fine" not in r.stdout: bad.append(f"app {d}\n{r.stdout[-800:]}{r.stderr[-800:]}")
# output that cannot be written is an error, and closed standard input or output does not confuse child programs
open(f"{tmp}/o.fang", "w", encoding="utf-8").write('fn main() {\n    print("x")\n    let o = run_capture(["cat"], "y")\n    eprint("{o.code} {o.out}")\n}\n')
for m in ("--dev", "--release"):
    subprocess.run([fang, "build", m, f"{tmp}/o.fang", "-o", f"{tmp}/o"])
    for redirect, rc, want in (("> /dev/full", 1, "0 y\nfang: the output could not be written\n"), ("<&-", 0, "0 y\n"), ("<&- >&-", 0, "0 y\n"), (">&-", 0, "0 y\n")):
        n += 1; r = subprocess.run(["bash", "-c", f"{tmp}/o {redirect}"], capture_output=True, text=True, encoding="utf-8")
        if r.returncode != rc or r.stderr != want: bad.append(f"output {m} {redirect}: {r}")
# parallel float totals: the same digits from both backends and from any number of threads
n += 2; got = {(m, t): subprocess.run([fang, "run", *m.split(), f"{here}/sums.fang"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_THREADS": t}).stdout for m, t in (("--dev", "1"), ("--release", "1"), ("--release", "5"), ("--release --fast-fp", "1"), ("--release --fast-fp", "7"))}
if len({v for (m, _), v in got.items() if "fast" not in m}) != 1 or got["--dev", "1"].count("\n") < 30: bad.append(f"sums: release differs from dev")
if got["--release --fast-fp", "1"] != got["--release --fast-fp", "7"]: bad.append("sums: the number of threads changes the result")
open(f"{tmp}/w.fang", "w", encoding="utf-8").write("fn row(b: List<i64>, i: i64) -> List<i64> {\n    var out = b\n    out.push(i)\n    return out\n}\nfn main() {\n    var b = List<i64>{}\n    for i in 0..20000 { b = row(b, i) }\n    print(b.len)\n}\n")
open(f"{tmp}/nomain.fang", "w", encoding="utf-8").write("fn f() {}\n"); tool("no main", ["run", f"{tmp}/nomain.fang"], 1, "nomain.fang:1:1")
# all modules together: their private names must not clash
everything = "".join(f'use "std/{f[:-5]}"\n' for f in sorted(os.listdir(f"{here}/../std")) if f.endswith(".fang") and f not in ("core.fang", "heap.fang", "hunt.fang"))
open(f"{tmp}/all_std.fang", "w", encoding="utf-8").write(everything + "fn main() { print(1) }\n")
tool("all modules together", ["check", f"{tmp}/all_std.fang"], 0)
open(f"{tmp}/no_std.fang", "w", encoding="utf-8").write('use "std/nothing"\nfn main() {}\n')
tool("all modules are listed", ["check", f"{tmp}/no_std.fang"], 1, *(f[:-5] for f in os.listdir(f"{here}/../std") if f.endswith(".fang") and f not in ("core.fang", "heap.fang", "hunt.fang")))
open(f"{tmp}/new.fang", "w").write("""use "std/http"
use "std/store"
fn handle(req: Request, db: Store) {
    let _ = db.put("hits", "1")
    let n = req.work(|| 42) else { return }
    req.text("{n}")
}
fn main() {
    let db = memory_store()
    let srv = must(listen(0))
    while true { handle(srv.next(), db) }
}
""")
tool("happens twice", ["check", "--json", f"{tmp}/new.fang"], 0, '"warning":true,"code":"twice"')
open(f"{tmp}/once.fang", "w").write(open(f"{tmp}/new.fang").read().replace('    let _ = db', '    if not req.again() { let _ = db').replace('"1")', '"1") }'))
tool("happens once", ["check", "--json", f"{tmp}/once.fang"], 0, no=("twice",))
open(f"{tmp}/zero.fang", "w").write('extern "c" { fn strlen(s: str) -> i64 }\nfn main() { print(strlen("a\\0b")) }\n')
tool("zero byte for C", ["check", "--json", f"{tmp}/zero.fang"], 1, '"code":"c-text"')
open(f"{tmp}/never.fang", "w").write('fn pos(x: i64) -> i64 requires x > 0 { return x }\nfn main() { print(pos(-5)) }\n')
tool("never fulfilled", ["check", "--json", f"{tmp}/never.fang"], 1, '"code":"contract-broken"')
open(f"{tmp}/pair.fang", "w").write('struct P { a: i64 }\nfn larger<T>(a: T, b: T) -> T { return if a < b { b } else { a } }\nfn main() { print(larger(P{a: 1}, P{a: 2})) }\n')
tool("who asked", ["check", "--json", f"{tmp}/pair.fang"], 1, "in `larger<P>`, called at", "pair.fang:3")
tool("copies warning", ["check", "--json", f"{tmp}/w.fang"], 0, '"warning":true,"code":"copies","at":')
open(f"{tmp}/w2.fang", "w", encoding="utf-8").write("fn main() {\n    var m = Map<i64, List<i64>>{}\n    for i in 0..9 {\n        var l = m.get(i % 2) ?? []\n        l.push(i)\n        m.set(i % 2, l)\n    }\n    print(m)\n}\n")
tool("copies out of a map", ["check", "--json", f"{tmp}/w2.fang"], 0, '"code":"copies","at":', "out of the map to put it back", "w2.fang:6:")
open(f"{tmp}/w3.fang", "w", encoding="utf-8").write("struct Work { dist: [mut]i64 }\nfn far(xs: List<i64>, mut w: Work) -> i64 {\n    w.dist[0] = 7\n    return xs[0]\n}\nfn main() {\n    let xs = [1, 2, 3]\n    var w = Work{dist: [0; 3]}\n    print(far(xs, mut w) + xs[1])\n}\n")
open(f"{tmp}/w4.fang", "w").write("fn main() {\n    let xs = [\"a=1\", \"b\"]\n    let ys = [\"b\"]\n    for l in xs { if not ys.has(l[0..l.index('=') ?? 0]) { print(l) } }\n}\n")
tool("a character is not a change", ["copies", f"{tmp}/w4.fang"], 0, "0 place(s) copy")
tool("copies for a kept slice", ["check", "--json", f"{tmp}/w3.fang"], 0, '"code":"copies","at":', "copies all of `xs`", "gets a `Work`", "w3.fang:9:")
if sys.platform == "linux":
    # the compiler once copied its whole state at every `if` of its own source and took all the memory there was
    n += 1
    p = subprocess.Popen([fang, "emit-c", "--generic", f"{here}/../src/main.fang"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    most = 0
    while p.poll() is None:
        try: most = max(most, int(open(f"/proc/{p.pid}/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE"))
        except (OSError, IndexError): pass
        if most > 1 << 30: p.kill()
        time.sleep(0.005)
    if p.returncode or most > 1 << 30: bad.append(f"the compiler translates itself: exit {p.returncode}, {most >> 20} MB")
tool("list of copies", ["copies", "--json", f"{tmp}/w.fang"], 0, '"code":"copy","at":', "w.fang:2:15", "copies this `List<i64>`")
for m in ("--dev", "--release"):
    # a loop gives back what its rounds made
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{tmp}/w.fang", "-o", f"{tmp}/w"])
    r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "50"})
    if r.stdout != "20000\n": bad.append(f"memory of a loop {m}: {r}")
    # without that, it stops at the limit instead of taking all memory
    off = {**os.environ, "FANG_TIDY": "off"}
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{tmp}/w.fang", "-o", f"{tmp}/w"], env=off)
    r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "50"})
    if r.returncode != 101 or "out of memory" not in r.stderr: bad.append(f"memory limit {m}: {r}")
    n += 1; r = subprocess.run([fang, "build", m, "--quiet", f"{here}/no_copies.fang", "-o", f"{tmp}/w"], env=off); r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "50"})
    if r.stdout != "1 20000\n42080000\n20000 20000 20001\n40000 40000 40000 20000 40000\n": bad.append(f"no copies {m}: {r}")
    # recursion that writes into a list of its caller, and one beside it that only reads
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{here}/recursion.fang", "-o", f"{tmp}/w"]); r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "70"})
    if r.stdout != "832040\n1346269 1346269\n8192 [86]\n1015 2147482846\n": bad.append(f"recursion {m}: {r}")
    # the same with objects that lead to each other
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{here}/ref_memory.fang", "-o", f"{tmp}/w"])
    r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "60"})
    if r.stdout != "9000030 n2999999 n2999998 3 n2999998 true\n": bad.append(f"memory of a loop with references {m}: {r}")
    # long texts that grow: no copy of them in each round, and the room they have is gone when the memory is given back
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{here}/text_grow.fang", "-o", f"{tmp}/w"], env=off)
    r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "150"})
    if r.stdout != "400000 2888890 200000 2288890 1241267\n": bad.append(f"growing texts {m}: {r}")
    for tidy in ("off", "0", "2500", "1048576"):
        n += 1; subprocess.run([fang, "build", m, "--quiet", f"{here}/text_room.fang", "-o", f"{tmp}/w"], env={**os.environ, "FANG_TIDY": tidy})
        r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8")
        if r.stdout != "0\n0\n3001 3001 3001\n": bad.append(f"room of a growing text {m} {tidy}: {r}")
    # where nothing can be given back, looking for it does not take the room that the program itself just needs
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{here}/ref_tight.fang", "-o", f"{tmp}/w"])
    r = subprocess.run([f"{tmp}/w"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_MEMORY": "93"})
    if r.stdout != "4499998500000\n": bad.append(f"little room for references {m}: {r}")
# room that a list does not use yet: with FANG_MEMORY lists get less of it, so look at what the program really took
if sys.platform == "linux":
    n += 1; subprocess.run([fang, "build", "--release", "--quiet", f"{here}/tidy_room.fang", "-o", f"{tmp}/w"])
    code, said, kb = most_memory(f"{tmp}/w")
    if code or said != "3805075 111393271 50001\n" or kb > 60 << 10: bad.append(f"a list with room in a loop: {code} {said} {kb} KB")
# loops as people write them: each makes far more than 40 MB, and what it needs is little
def gives_back(a):
    i, m, (name, src) = a; p = f"{tmp}/gb{i}{m}"; open(p + ".fang", "w", encoding="utf-8").write(src); out = []
    for tidy, room in (("off", "3000"), ("", "40"), ("off", "40")):
        b = subprocess.run([fang, "build", m, "--quiet", p + ".fang", "-o", p], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_TIDY": tidy})
        q = subprocess.run([p], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "FANG_MEMORY": room}); out.append((b.returncode or q.returncode, q.stdout))
    if out[0] != out[1] or out[0][0] != 0 or out[2][0] != 101: bad.append(f"gives back {m}, {name}: {out}")
with cf.ThreadPoolExecutor(4) as ex: n += len(list(ex.map(gives_back, [(i, m, c) for i, c in enumerate([x.split("\n", 1) for x in open(f"{here}/give_back.txt", encoding="utf-8").read().split("//// ")[1:]]) for m in ("--dev", "--release")])))
# a parser that calls itself for each parenthesis: more than the 8 MB that a stack has by default
open(f"{tmp}/deepc.fang", "w", encoding="utf-8").write('fn depth(s: str, mut at: i64) -> i64 {\n    if at >= s.len { return 0 }\n    at += 1\n    let d = depth(s, mut at)\n    return d + 1\n}\nfn main() {\n    var at = 0\n    print(depth("(".repeat(300_000), mut at))\n}\n')
# in a release build a function whose last act is to call itself keeps no place for it, though it makes a text each time
open(f"{tmp}/tail.fang", "w", encoding="utf-8").write('fn go(n: i64, s: str) -> i64 {\n    if n == 0 { return s.len }\n    return go(n - 1, "{n % 1000}")\n}\nfn see(n: i64, s: str) {\n    if n % 1000000 == 0 { print("at {n} {s}") }\n    if n > 0 { see(n - 1, "{n % 1000}") }\n}\nfn a(n: i64, s: str) -> bool { return if n == 0 { s.len == 1 } else { b(n - 1, "{n % 10}") } }\nfn b(n: i64, s: str) -> bool { return if n == 0 { s.len == 2 } else { a(n - 1, "{n % 10}") } }\nfn main() {\n    print(go(3000000, ""))\n    see(1000000, "")\n    print(a(1000000, ""))\n}\n')
tool("last calls", ["run", "--release", f"{tmp}/tail.fang"], 0, "1\nat 1000000 \nat 0 1\ntrue\n")
for m in ("--dev", "--release"): tool(f"deep calls {m}", ["run", m, f"{tmp}/deepc.fang"], 0, "300000\n")
# packed for others, and installed from there; what was changed on the way is refused
if linux:
    own = "linux-x64" if platform.machine() == "x86_64" else "linux-arm64"; n += 1; rel = f"{tmp}/ships/tool"; os.makedirs(f"{rel}/src")
    open(f"{rel}/src/main.fang", "w").write('fn main() { print("hello {args().len}") }\n'); open(f"{rel}/NOTE", "w").write("a note\n"); said = []
    for way in ("dist", "again"): said.append(subprocess.run([fang, "release", "src/main.fang", "--target", own, "--with", "NOTE", "--url", "https://example.com/v1/", "-o", way], capture_output=True, text=True, cwd=rel, timeout=120))
    file = f"{rel}/dist/tool-{own}.tar.gz"; same_bytes = os.path.exists(file) and open(file, "rb").read() == open(file.replace("dist", "again"), "rb").read()
    env = {**os.environ, "INSTALL_FROM": f"file://{rel}/dist", "INSTALL_DIR": f"{rel}/bin"}
    if said[0].returncode or not same_bytes: bad.append(f"release: {said}")
    else:
        names = subprocess.run(["tar", "tzf", file], capture_output=True, text=True).stdout
        if names != "tool/tool\ntool/NOTE\n": bad.append(f"release holds {names}")
        import shutil
        if shutil.which("curl"):
            a = subprocess.run(["sh", f"{rel}/dist/install.sh"], capture_output=True, text=True, env=env); b = subprocess.run([f"{rel}/bin/tool"], capture_output=True, text=True).stdout
            open(file, "ab").write(b"x"); c = subprocess.run(["sh", f"{rel}/dist/install.sh"], capture_output=True, text=True, env=env)
            if a.returncode or b != "hello 1\n" or c.returncode != 1 or "checksum" not in c.stderr: bad.append(f"install: {a} {b} {c}")
    tool("release to a strange address", ["release", "fib.fang", "--url", "https://x.com/$(id)"], 1, "beginning with https://")
# the Tab key: the shell asks the program; where there is a bash, as it does
for m in ("--dev", "--release"):
    n += 1; subprocess.run([fang, "build", m, "--quiet", f"{here}/completes.fang", "-o", f"{tmp}/queue"], timeout=120); got = []
    for words in ([""], ["s"], ["serve", "--p"], ["serve", "--mode", ""], ["serve", "--mode", "s"], ["serve", "--port", ""], ["add", "x"], ["no", ""]):
        r = subprocess.run([f"{tmp}/queue", "--completing", *words], capture_output=True, text=True, timeout=20); got.append((r.returncode, [l.split("\t")[0] for l in r.stdout.splitlines()]))
    if got != [(0, ["serve", "add"]), (0, ["serve"]), (0, ["--port"]), (0, ["fast", "slow", "careful"]), (0, ["slow"]), (0, []), (0, []), (0, [])]: bad.append(f"completions {m}: {got}")
    if linux:
        r = subprocess.run(["bash", "-c", 'PATH=$1:$PATH; eval "$(queue --completions bash)"; COMP_WORDS=(queue serve --m); COMP_CWORD=2; _queue queue; echo "${COMPREPLY[*]}"', "x", tmp], capture_output=True, text=True, timeout=20)
        if r.stdout != "--mode\n": bad.append(f"completions in bash {m}: {r}")
        # what the shell runs holds the name of the file, which can be anything
        odd = f"{tmp}/$(touch hacked);q"; shutil.copy(f"{tmp}/queue", odd); r = subprocess.run([odd, "--completions", "bash"], capture_output=True, text=True, timeout=20)
        if r.returncode != 2 or r.stdout or "completions need" not in r.stderr: bad.append(f"completions of an odd name {m}: {r}")
import glob
# a thread has so many places for what the runtime keeps; a number beyond them would write into the next thread
n += 1; room = int(re.search(r"i64 slot\[(\d+)\]", open(f"{here}/../src/prelude.c", encoding="utf-8").read())[1])
far = {int(x) for f in glob.glob(f"{here}/../src/*.*") + glob.glob(f"{here}/../std/*.fang") for x in re.findall(r"\b(?:__slot|__set_slot|__own_font|rt_get|rt_set)\((\d+)", open(f, encoding="utf-8").read())}
if max(far) >= room: bad.append(f"slots: {max(far)} is used, there are {room}")
tool("formatted", ["fmt", "--check", *[f for f in glob.glob(f"{here}/../src/*.fang") + glob.glob(f"{here}/../std/*.fang")]], 0)
open(f"{tmp}/f.fang", "w", encoding="utf-8").write("fn main() {\nif true {\n\t\tprint(\"{ if true { 1 } else { 2 } }\")   \n\n\n\n}\n  }\n")
tool("format", ["fmt", f"{tmp}/f.fang"], 0)
if open(f"{tmp}/f.fang", encoding="utf-8").read() != 'fn main() {\n    if true {\n        print("{ if true { 1 } else { 2 } }")\n    }\n}\n': bad.append("format: " + open(f"{tmp}/f.fang", encoding="utf-8").read())
tool("guide", ["guide"], 0, "# The Fang language")
tool("version", ["version"], 0, "fang ")
for a in (["guide.py", fang], ["fuzz_lists.py", fang, "12", "5"]):       # the programs in the guide; lists, sets and maps against Python
    r = subprocess.run([sys.executable, f"{here}/{a[0]}", *a[1:]], capture_output=True, text=True, encoding="utf-8"); n += 1
    if r.returncode: bad.append(a[0] + ": " + r.stdout[-800:] + r.stderr[-300:])
n += 1; r = subprocess.run([fang, "check", f"{here}/whole.fang"], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FANG_INSIDE": "1"})
if r.returncode or int(r.stdout.split(" functions")[0].split()[-1]) < 1200: bad.append("whole.fang: " + r.stdout[-800:] + r.stderr)
r = subprocess.run([sys.executable, f"{here}/crowd_test.py", fang], capture_output=True, text=True, encoding="utf-8"); n += 1
if r.returncode: bad.append("crowd_test.py: " + r.stdout + r.stderr)
r = subprocess.run([sys.executable, f"{here}/powers.py"], capture_output=True, text=True, encoding="utf-8"); n += 1
if r.returncode: bad.append("powers.py: " + r.stdout)
open(f"{tmp}/inside.fang", "w", encoding="utf-8").write("//! looks inside the standard library\nfn main() { print(__spawn([\"ls\"], [0, 1, 2], \"\")) }\n")
env = {k: v for k, v in os.environ.items() if k != "FANG_INSIDE"}; n += 1
r = subprocess.run([fang, "check", f"{tmp}/inside.fang"], capture_output=True, text=True, encoding="utf-8", env=env)
if r.returncode != 1 or "private" not in r.stdout + r.stderr: bad.append("inside: " + r.stdout + r.stderr)
for code, what in (("private_dir().len", "write"), ('run_patiently(["ls"])', "run"), ('must(lookup_all("a")).len', "connect"), ('is_link("/")', "read")):
    open(f"{tmp}/way.fang", "w", encoding="utf-8").write(f'use "std/compiler"\nuse "std/net"\nuse "std/fs"\nfn main() {{ print({code}) }}\n')
    tool(f"no way out: {what}", ["check", "--allow", "none", f"{tmp}/way.fang"], 1, "not-allowed")
# the numbers of loops and of functions that are used as values must not meet in the C text
open(f"{tmp}/numbers.fang", "w", encoding="utf-8").write("fn ap(f: fn(i64) -> i64, x: i64) -> i64 { return f(x) }\n" + "".join(f"fn g{i}(x: i64) -> i64 {{ return x + {i} }}\n" for i in range(900)) + "".join(f"fn h{i}() -> i64 {{\n var o = [0; 40]\n par for i in 0..40 {{ o[i] += {i} }}\n return o.sum()\n}}\n" for i in range(4)) + "fn last() -> i64 {\n var t = 0\n" + "".join(f" t += ap(g{i}, 1)\n" for i in range(900)) + " return t\n}\nfn main() { print(" + "".join(f"h{i}() + " for i in range(4)) + "last()) }\n")
for m in ("--dev", "--release"): tool("numbers " + m, ["run", m, f"{tmp}/numbers.fang"], 0, "405690")
for b in bad: print(b)
print(f"{n - len(bad)} passed, {len(bad)} failed")
if not bad: shutil.rmtree(tmp, ignore_errors=True)
sys.exit(bool(bad))
