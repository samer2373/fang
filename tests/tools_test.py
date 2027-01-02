#!/usr/bin/env python3
"""The compiler's own commands on the system it runs on: run, check, hunt, grade, fmt, --allow, the web server, the example app."""
import subprocess, sys, os, tempfile, json, shutil, concurrent.futures as cf
os.environ["FANG_INSIDE"] = "1"        # tls.fang, net.fang and regex_probe.fang look inside the library
fang = os.path.abspath(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); t = tempfile.mkdtemp(prefix="fang-tools-"); bad = []; n = 0; os.environ["TMPDIR"] = t
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
win = os.name == "nt"; linux = sys.platform == "linux"
def tool(name, args, rc, *wants, **k):
    global n; n += 1
    if "input" in k: k["input"] = k["input"].encode()  # bytes, so that Python leaves the ends of lines alone
    try: r = subprocess.run([fang, *args], capture_output=True, timeout=240, cwd=here, **k)
    except subprocess.TimeoutExpired: bad.append(f"{name}: too slow"); return ""
    r.stdout, r.stderr = (x.decode("utf-8", "replace").replace("\r", "") for x in (r.stdout, r.stderr)); text = r.stdout + r.stderr
    if r.returncode != rc or any(w not in text for w in wants): bad.append(f"{name}: exit {r.returncode}, wanted {rc} and {wants}\n{text[-1500:]}")
    return r.stdout
tool("check", ["check", "std.fang"], 0, "ok")
tool("run", ["run", "../examples/wordcount.fang"], 0, "3", input="a b a a\n")
tool("lines from Windows", ["run", "../examples/wordcount.fang"], 0, "3 a", input="a b a\r\na\r\n")
tool("run release", ["run", "--release", "../examples/wordcount.fang"], 0, "3", input="a b a a\n")
open(f"{t}/deep.fang", "w", encoding="utf-8").write("fn f(n: i64) -> i64 { return if n == 0 { 0 } else { f(n + 1) * 3 + f(n + 2) } }\nfn main() { print(f(1)) }\n")
tool("stack overflow", ["run", f"{t}/deep.fang"], 101, "stack overflow")
open(f"{t}/args.fang", "w", encoding="utf-8").write('fn main() {\n    var a = args()\n    a.remove(0)\n    print(a.join("|"))\n    print(env("FANG_X") ?? "none")\n    while true {\n        let l = read_line() else { break }\n        print("<{l}>")\n    }\n    exit(7)\n}\n')
tool("arguments", ["run", f"{t}/args.fang", "a b", 'q"x', "back\\", "back\\\\ s\\", "", "é✓"], 7, 'a b|q"x|back\\|back\\\\ s\\||é✓\nyes\n<one>\n<two é>\n', input="one\r\ntwo é", env={**os.environ, "FANG_X": "yes"})
rep = [json.loads(l) for l in tool("hunt", ["hunt", "hunt_bugs.fang", "--json"], 1).splitlines() if l.startswith("{")]
for f, (status, small) in json.loads(open(f"{here}/hunt_bugs.json", encoding="utf-8").read()).items():
    n += 1; g = [r for r in rep if r["function"] == f]
    if f == "peek" and not linux: status = "unclear"        # it reads a file, and only Linux can stop that
    if not g or g[0]["status"] != status or small not in g[0]["test"]: bad.append(f"hunt {f}: wanted {status} {small}, got {g}")
tool("grade", ["hunt", "../examples/hunt.fang", "--grade"], 0, "ok ", "planted bugs caught")
tool("allow none", ["run", "--allow", "none", "power.fang"], 1, "not-allowed")
for e in ("sheet", "voxel", "sql", "search"): tool(f"example {e}", ["test", f"../examples/{e}/main.fang"], 0, "ok")
tool("allow window", ["check", "--allow", "window", "window.fang"], 0, "ok")  # what opening one needs is part of it
tool("allow no window", ["check", "--allow", "read", "window.fang"], 1, "not-allowed", "--allow window")
os.environ["FANG_SECRET"] = "hunter2"
tool("env wiped", ["run", "--env", "LANG", "power_env.fang"], 0, "- ")
tool("env none", ["run", "--env", "none", "power_env.fang"], 1, "not-allowed")
n += 1; r = subprocess.run([fang, "run", "--allow", "connect=localhost", "-"], input='use "std/net"\nfn main() { print(match connect("example.com", 80) { .Ok(c) => "yes", .Err(e) => e }) }', capture_output=True, text=True, encoding="utf-8")
if "does not let this program connect to example.com:80" not in r.stdout: bad.append(f"one computer: {r.stdout}{r.stderr}")
del os.environ["FANG_SECRET"]
tool("allow read", ["run", "--allow", "read", "power.fang"], 0, "2999997", *(["locked true"] if linux else ["no second lock"]))
open(f"{t}/f.fang", "w", newline="", encoding="utf-8").write('fn main() {\nif true {\nprint("x")\n}\n}\n'); tool("fmt", ["fmt", f"{t}/f.fang"], 0); n += 1
if open(f"{t}/f.fang", encoding="utf-8").read() != 'fn main() {\n    if true {\n        print("x")\n    }\n}\n': bad.append("fmt did not format")
# a web server over real sockets, and the example app: accounts, sessions, storage, a crash
def script(name, args, want):
    try: r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, env={**os.environ, "FANG": fang.replace("\\", "/")})
    except subprocess.TimeoutExpired as e: bad.append(f"{name}: too slow {(e.stdout or b'')[-600:]}"); return
    if r.returncode or want not in r.stdout: bad.append(f"{name}: exit {r.returncode}\n{r.stdout[-1200:]}{r.stderr[-1200:]}")
sh = r"C:\Program Files\Git\bin\bash.exe" if win else "sh"
# what a crash says: the way there
open(f"{t}/way.fang", "w", encoding="utf-8").write("""struct Cart { items: List<i64> }
fn Cart.price(self, i: i64) -> i64 { return self.items[i] }
fn total(c: Cart, n: i64) -> i64 {
    var t = 0
    for i in 0..n { t += c.price(i) }
    return t
}
fn deep(n: i64) -> i64 { return if n == 0 { 0 } else { deep(n + 1) * 3 + deep(n + 2) } }
fn main() {
    var out = [0; 900]
    match args()[1] {
        "index" => { print(total(Cart{items: [1, 2]}, 3)) }
        "threads" => { par for i in 0..900 { out[i] = total(Cart{items: [1, 2]}, i + 3) } }
        else => { print(deep(1)) }
    }
}
""")
tool("way of a crash", ["run", "--release", f"{t}/way.fang", "index"], 101, "index 2 out of bounds", "way.fang:5 in total\n", "way.fang:12 in main\n")
tool("way of a crash in a thread", ["run", "--release", f"{t}/way.fang", "threads"], 101, "index 2 out of bounds", "way.fang:5 in total\n", "way.fang:13 in main\n")
for k in ("index", "threads"):
    n += 1; r = subprocess.run([fang, "run", "--release", f"{t}/way.fang", k], capture_output=True)
    if r.stderr.count(b"in total") != 1 or b"in Cart.price" in r.stderr: bad.append(f"way of a crash, {k}: {r.stderr.decode()}")
tool("way of a deep crash", ["run", "--release", f"{t}/way.fang", "deep"], 101, "stack overflow", "way.fang:8 in deep\n")
# the same in programs laid out differently: a call whose bytes look like two once hid all callers behind it, in one program of ten
import random
from concurrent.futures import ThreadPoolExecutor
def layout(k):
    r = random.Random(k); many = r.randint(20, 40); bad_one = r.randint(many - 12, many - 1); src = "fn at(xs: []i64, i: i64) -> i64 { return xs[i] }\n"
    for j in range(many):
        src += f"fn f{j}(xs: []i64, n: i64) -> str {{\n    var s = \"{'x' * r.randint(0, 9)}\"\n    for i in 0..n {{ s = \"{{s}}{{i * {r.randint(1, 9999)}}}{'y' * r.randint(0, 30)}\" }}\n"
        src += f"    if n == {j + 100} {{ print(at(xs, n)) }}\n    return s" + (f" + f{j - 1}(xs, n)" if j else "") + "\n}\n"
    open(f"{t}/layout{k}.fang", "w").write(src + f"fn main() {{ print(f{many - 1}([1, 2], {bad_one + 100})) }}\n")
    r = subprocess.run([fang, "run", "--release", f"{t}/layout{k}.fang"], capture_output=True, text=True)
    got = [x.rsplit(" in ", 1)[1] for x in r.stderr.splitlines() if "called from" in x]
    want = ([f"f{j}" for j in range(bad_one, many)] + ["main"])[:12]
    return "" if got == want else f"callers in layout {k}: {got} instead of {want}"
with ThreadPoolExecutor(4) as pool:
    for x in pool.map(layout, range(24)):
        n += 1
        if x: bad.append(x)
# where the time goes: the line that takes it, the function around it, a program that crashes, one in several threads
if linux:
    open(f"{t}/spend.fang", "w", encoding="utf-8").write("""struct Word { text: str }
fn place(words: List<Word>, w: str) -> i64 {
    for i, x in words { if x.text == w { return i } }
    return -1
}
fn heavy(words: List<Word>, n: i64) -> i64 {
    var t = 0
    for i in 0..n { t += place(words, "word{i % 9000}") }
    return t
}
fn light(n: i64) -> i64 {
    var t = 0
    for i in 0..n { t = t *% 31 +% i }
    return t
}
fn main() {
    var words = List<Word>{}
    for i in 0..9000 { words.push(Word{text: "word{i}"}) }
    print(heavy(words, 40000) + light(20000000) > 0)
    var out = [0; 64]
    if args().len > 1 { par for i in 0..64 { out[i] = heavy(words, 4000) } }
    print(words[out[0]].text)
}
""")
    for how in ("one thread", "threads"):
        out = subprocess.run([fang, "profile", f"{t}/spend.fang"] + (["x"] if how == "threads" else []), capture_output=True, text=True); n += 1
        rows = [x.split() for x in out.stderr.replace("\x1b", " ").splitlines()]; part = {}
        for r in rows:
            if len(r) == 3 and r[0].endswith("%"): part[r[2]] = (float(r[0][:-1]), float(r[1][:-1]))
        top = next((" ".join(r) for r in rows if len(r) > 2 and r[0].endswith("%")), "")
        ok = out.returncode == (101 if how == "threads" else 0) and "spend.fang:3" in top and part.get("main", (0, 0))[0] > 90 and part.get("place", (0, 0))[1] > 70 and part.get("heavy", (0, 100))[1] < 25
        # next to nothing of one thread may end up outside (on arm64 the last steps of a function did, until 1.3)
        if how == "one thread": ok = ok and not any("(outside" in " ".join(r) and float(r[0][:-1]) > 4 for r in rows if r and r[0].endswith("%"))
        if not ok: bad.append(f"profile, {how}: exit {out.returncode}\n{out.stdout}{out.stderr}")
    open(f"{t}/hoard.fang", "w").write("""fn hoard(n: i64) -> List<List<i64>> {
    var out: List<List<i64>> = []
    for i in 0..n { out.push([i; 1000]) }
    return out
}
fn busy(n: i64) -> i64 {
    var t = 0
    for i in 0..n { t = t *% 31 +% i }
    return t
}
fn main() { print(hoard(6000).len + busy(300000000) % 2) }
""")
    out = subprocess.run([fang, "profile", "--memory", f"{t}/hoard.fang"], capture_output=True, text=True); n += 1
    part = {r[2]: float(r[1][:-1]) for r in (x.split() for x in out.stderr.replace("\x1b", " ").splitlines()) if len(r) == 3 and r[1].endswith("%")}
    if out.returncode or part.get("hoard", 0) < 80 or "busy" in part: bad.append(f"profile --memory: exit {out.returncode}\n{out.stdout}{out.stderr}")
scripts = [
    ("what a program may do", [sys.executable, f"{here}/permit_test.py", fang, "--release"], " 0 failed"),
    ("web server", [sys.executable, f"{here}/http_test.py", fang, "--release"], "ok"),
    ("work beside the server", [sys.executable, f"{here}/http_work_test.py", fang, "--release"], "checks passed"),
    ("connections out", [sys.executable, f"{here}/net_test.py", fang, "--release"], "all fine"),
    ("encryption", [sys.executable, f"{here}/tls_test.py", fang, "--release"], "checks passed"),
    ("reading headers of C", [sys.executable, f"{here}/bind_test.py", fang], "checks passed"),
    ("habits from other languages", [sys.executable, f"{here}/habits_test.py", fang], "0 failed"),
    ("editors", [sys.executable, f"{here}/lsp_test.py", fang], "0 failed"),
    ("https server", [sys.executable, f"{here}/https_test.py", fang, "--release"], "checks passed"),
    ("live connections over https", [sys.executable, f"{here}/over_tls.py", fang, "http_live_test.py", "--release"], "checks passed"),
    ("the other end", [sys.executable, f"{here}/live_test.py", fang, "--release"], "checks passed"),
    ("calls", [sys.executable, f"{here}/fetch_test.py", fang, "--release"], "checks passed"),
    ("live connections", [sys.executable, f"{here}/http_live_test.py", fang, "--release"], "checks passed"),
    ("live chat", [sys.executable, f"{here}/../examples/chat/test.py", fang], "all fine"),
    ("stock and orders", [sys.executable, f"{here}/../examples/stock/test.py", fang, "1", "1500"], "all fine"),
    ("example app", [sh, f"{here}/../examples/tasks/test.sh".replace("\\", "/")], "all fine"),
]
n += len(scripts)
with cf.ThreadPoolExecutor(max(2, min(6, (os.cpu_count() or 4) // 2))) as ex: list(ex.map(lambda a: script(*a), scripts))
for b in bad: print(b)
print(f"tools: {n - len(bad)} passed, {len(bad)} failed"); shutil.rmtree(t, ignore_errors=True); sys.exit(bool(bad))
