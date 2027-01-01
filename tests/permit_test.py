#!/usr/bin/env python3
"""What a program may do and files that others could get at: ways round --allow and --env, links under names that can be foreseen, rights of new files, damaged
stores made to do harm, scripts of Windows. usage: permit_test.py FANG --dev|--release"""
import subprocess, sys, os, tempfile, shutil, stat
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; top = tempfile.mkdtemp(prefix="fang-permit-"); bad = []; n = 0
linux = sys.platform == "linux"; win = os.name == "nt"; clean = {k: v for k, v in os.environ.items() if k not in ("FANG_INSIDE", "FANG_SECRET")}
def put(name, text):
    os.makedirs(os.path.dirname(f"{top}/{name}"), exist_ok=True); open(f"{top}/{name}", "w", encoding="utf-8", newline="").write(text)
def go(name, args, src=None, rc=0, says="", env={}, stdin=None):
    global n; n += 1
    if src is not None: put("p.fang", src)
    try: r = subprocess.run([fang, *args], cwd=top, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**clean, **env}, input=stdin)
    except subprocess.TimeoutExpired: bad.append(f"{name}: too slow"); return None
    if r.returncode != rc or says not in r.stdout + r.stderr: bad.append(f"{name}: exit {r.returncode}, wanted {rc} and `{says}`\n{(r.stdout + r.stderr)[-700:]}")
    return r
def run(name, allow, src, *rest, **k): return go(name, ["run", mode, *allow, "p.fang", *rest], src, **k)
def ok(name, yes, what=""):
    global n; n += 1
    if not yes: bad.append(f"{name}: {what}")
put("in/a", "A"); put("in/deep/b", "B"); put("secret", "S")
LINKS = 'use "std/fs"\nfn main() { print("{is_link("in/loop")} {(walk("in") ?? []).len}") }\n'
if not win:
    os.symlink(".", f"{top}/in/loop"); os.symlink("../secret", f"{top}/in/link"); os.symlink("in/deep", f"{top}/side")
    for a in ([], ["--allow", "read"], ["--allow", "read,write"], ["--allow", "read=in"] if linux else []): run(f"links {a}", a, LINKS, says="true 3" if "read=in" not in a else "true ")
if linux:
    # what is read while compiling
    for what, allow, rc in (("secret", "read=in", 1), ("in/link", "read=in", 1), ("in/../secret", "read=in", 1), ("side/../../secret", "read=in", 1), ("side/../deep/b", "read=in", 0), ("in/a", "read=in", 0), ("in/a", "read=in/a", 0), ("in/a", "read=in/deep", 1), ("in/deep/b", "read=./in/", 0), ("secret", "read", 0), ("secret", "read=in,read", 0), ("secret", "write=in", 1)):
        run(f"embed {what} {allow}", ["--allow", allow], f'fn main() {{ print(embed("{what}").len) }}\n', rc=rc, says="1" if rc == 0 else "not-allowed")
    go("embed from standard input", ["run", mode, "--allow", "read=in", "-"], rc=1, says="outside of what it may read", stdin='fn main() { print(embed("secret")) }\n')
    # the last --allow counts
    READ = 'fn main() { print(read_file("secret") ?? "no") }\n'
    run("twice, less", ["--allow", "read", "--allow", "read=in"], READ, says="no\n"); run("twice, more", ["--allow", "read=in", "--allow", "read"], READ, says="S\n")
    # the variables of the program that started this one
    PARENT = 'fn main() {\n    let up = (read_file("/proc/self/stat") ?? "").split(\' \')[3]\n    print("{(read_file("/proc/{up}/environ") ?? "").contains("hunter2")} {(read_file("/proc/{up}/stat") ?? "").len > 0} {(read_file("/proc/self/environ") ?? "").contains("hunter2")}")\n}\n'
    if os.path.exists("/sys/kernel/security/lsm") and "landlock" in open("/sys/kernel/security/lsm").read():
        for a in ("read", "read,write", "read,net,connect"): run(f"environment of the parent, {a}", ["--allow", a, "--env", "none"], PARENT, says="false true false", env={"FANG_SECRET": "hunter2"})
# The lock itself, for when the check before it is wrong: a compiler whose library hands out system calls. Only where that takes two seconds.
here = os.path.dirname(os.path.abspath(__file__)); import platform
if linux and platform.machine() == "x86_64" and mode == "--dev":
    for d in ("src", "std", "docs", "examples"): shutil.copytree(f"{here}/../{d}", f"{top}/k/{d}")
    with open(f"{top}/k/std/net.fang", "a", encoding="utf-8") as f: f.write('fn raw_try(n: i64, a: i64, b: i64, e: str, size: i64) -> i64 { return __syscall(n, a, b, 0, 0, if e == "" { 0 } else { __ptr(e.bytes) }, size) }\n')
    go("a compiler with holes", ["build", "--dev", "k/src/main.fang", "-o", "holes"]); whole, fang = fang, f"{top}/holes"
    RAW = r"""use "std/net"
fn main() {
    for f in [1, 2, 10, 16, 17, 38, 40] { write(if raw_try(41, f, 1, "", 0) > 0 { "y" } else { "n" }) }
    let u = raw_try(41, 2, 2, "", 0)
    write(" {raw_try(44, u, 0, "\x02\0\0\x35\x7f\0\0\x01\0\0\0\0\0\0\0\0", 16) == -1}")
    var open = 0
    for n in [46, 59, 62, 86, 88, 90, 92, 101, 133, 157, 165, 257, 272, 307, 310, 311, 316, 321, 322, 425, 426, 434, 435, 437, 438, 440, 1073741825] { if raw_try(n, -1, 0, "", 0) != -1 { open += 1 } }
    print(" {open}")
}
"""
    for a, want in (("none", "nnnnnnn"), ("read,write", "nnnnnnn"), ("net", "nyynnnn"), ("connect", "nyynnnn"), ("window", "ynnnnnn"), ("window,connect", "yyynnnn")): run(f"system calls, {a}", ["--allow", a], RAW, says=f"{want} true 0\n")
    fang = whole
# tests run without the lock: nobody is to believe otherwise
TEST = 'fn main() {}\ntest "t" { assert read_file("secret") != none }\n'
if linux: go("test, one folder", ["test", mode, "--allow", "read=in", "p.fang"], TEST, 2, "not with test")
go("test, one computer", ["test", mode, "--allow", "connect=localhost", "p.fang"], TEST, 2, "not with test")
go("test, all", ["test", mode, "--allow", "read", "p.fang"], TEST, 0, "no second lock"); go("test, none", ["test", mode, "--allow", "none", "p.fang"], TEST, 1, "not-allowed")
# files
REPLACE = '''use "std/fs"
fn main() {
    print(replace_file("conf", "new"))
    print("{read_file("conf") ?? ""} {(list_dir(".") ?? []).filter(|f| f.contains("conf.tmp")).len}")
}
'''
run("replace", [], REPLACE, says="true\nnew 0\n")
if not win:
    os.chmod(f"{top}/conf", 0o640); run("replace again", [], REPLACE, says="true\nnew 0\n"); ok("rights stay", stat.S_IMODE(os.stat(f"{top}/conf").st_mode) == 0o640)
    put("victim", "mine")
    run("a link under the name of before", [], 'use "std/fs"\nfn main() {\n    let _ = run_process(["ln", "-s", "victim", "conf.tmp{process_id()}"])\n    print("{replace_file("conf", "new")} {read_file("victim") ?? ""}")\n}\n', says="true mine\n")
    put("f.fang", "fn main() {\nprint(1)\n}\n"); os.chmod(f"{top}/f.fang", 0o600); go("format", ["fmt", "f.fang"]); ok("rights after fmt", stat.S_IMODE(os.stat(f"{top}/f.fang").st_mode) == 0o600)
# stores
STORE = '''use "std/store"
fn main() {
    let a = args()
    if a[1] == "new" {
        let s = must(open_store("s.db"))
        let _ = s.put("k", "password")
        s.close()
        let t = read_file("s.db")!
        let _ = write_file("s.db", t[..t.len - 3])
    } else if a[1] == "big" {
        let s = must(open_store("big.db"))
        for i in 0..40 { let _ = s.put("k", "{i}".repeat(50000)) }
        print("{s.get("k")!.len} {file_len() < 1500000}")
    } else { match open_store(a[1]) { .Ok(s) => print("opened {s.len()}"), .Err(e) => print(e) } }
}
fn file_len() -> i64 { return read_file("big.db")!.len }
'''
run("half a record", [], STORE, "new"); run("is kept aside", [], STORE, "s.db", says="opened 0")
ok("kept", b"passw" in open(f"{top}/s.db.lost", "rb").read())
if not win:
    ok("rights of .lost", stat.S_IMODE(os.stat(f"{top}/s.db.lost").st_mode) == 0o600)
    os.remove(f"{top}/s.db.lost"); os.remove(f"{top}/s.db"); os.symlink("victim", f"{top}/s.db.lost")
    run("half a record again", [], STORE, "new"); run("a link as .lost", [], STORE, "s.db", says="opened 0"); ok("victim of .lost", open(f"{top}/victim", "rb").read() == b"mine")
    os.symlink("victim", f"{top}/big.db.new")
run("rewritten", [], STORE, "big", says="100000 true"); ok("victim of .new", win or open(f"{top}/victim", "rb").read() == b"mine")
MAKE = '''//! looks inside the standard library
use "std/store"
fn words(v: []i64) -> str {
    var b = List<u8>{}
    for x in v { for i in 0..8 { b.push((x >> (i * 8) & 255) as u8) } }
    return b.str()
}
fn main() {
    for i, r in [[0, 1 << 40, 0], [0, 0, 1 << 20], [0, -30, 0], [0, 0, -2], [0, 1, 0], [0, 0, 9223372036854775807], [0, 0, 0]] {
        let body = "{words([-2, 24])}{words(r)}"
        let _ = write_file("evil{i}.db", "{__MAGIC}{words([__checksum(body) as i64])}{body}")
    }
}
'''
run("make damaged stores", [], MAKE, env={"FANG_INSIDE": "1"})
for i in range(7): run(f"damaged store {i}", [], STORE, f"evil{i}.db", says="is damaged at byte 8" if i < 6 else "opened 1")
if mode == "--release":
    # each of its bytes seems to begin a record of a megabyte: minutes of looking, once
    import struct
    open(f"{top}/slow.db", "wb").write(b"FANGDB1\n" + struct.pack("<qqq", 0, -5, 0) + struct.pack("<q", 1 << 20) * (1 << 19)); run("slow store", [], STORE, "slow.db", says="is damaged at byte 8")
if win:
    put("show.bat", "@echo off\r\necho [%1]\r\n")
    BAT = 'fn main() {\n    for a in ["a b", "x&echo bad", "x|echo bad", "^a", "q\\"&echo bad", "%PATH%", "a\\necho bad", "", "c:\\\\d e\\\\"] {\n        for p in ["./show.bat", "./show.bat. ."] {\n            let r = run_capture([p, a], "")\n            print("{r.code} {r.out.trim()}")\n        }\n    }\n}\n'
    r = run("scripts", [], BAT); want = [f'0 ["{a}"]' for a in ("a b", "x&echo bad", "x|echo bad", "^a") for _ in "12"] + ["-1 "] * 6 + ['0 [""]'] * 2 + ['0 ["c:\\d e\\\\"]'] * 2
    ok("scripts", r.stdout.splitlines() == want, r.stdout)
    ENV = 'fn main() {\n    let r = run_capture(["cmd.exe", "/c", "set"], "")\n    print("{r.code} {r.out.contains("hunter2")} {r.out.contains("KEEP_ME=yes")}")\n}\n'
    run("environment of started programs", ["--env", "KEEP_ME"], ENV, says="0 false true", env={"FANG_SECRET": "hunter2", "KEEP_ME": "yes"})
for b in bad: print(b)
print(f"permit {mode}: {n - len(bad)} passed, {len(bad)} failed")
shutil.rmtree(top, ignore_errors=True); sys.exit(1 if bad else 0)
