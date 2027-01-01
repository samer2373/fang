#!/usr/bin/env python3
"""Reading standard input: what was printed is out before the program waits, and lines that are there already cost no write each.
usage: input_test.py FANG [--dev|--release]"""
import subprocess, sys, os, tempfile, shutil, select
fang, mode = os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "--dev"
tmp = tempfile.mkdtemp(prefix="fang-input-"); bad = 0
def check(what, ok, *more):
    global bad
    if not ok: bad += 1; print("FAILED:", what, *more)
def build(name, src):
    p = f"{tmp}/{name}"; open(p + ".fang", "w", encoding="utf-8").write(src)
    r = subprocess.run([fang, "build", mode, p + ".fang", "-o", p], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout + r.stderr)
    return p
def start(p): return subprocess.Popen([p], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
def sees(p, want):
    """`want` comes while the program waits for more"""
    got = b""
    while len(got) < len(want) and select.select([p.stdout], [], [], 20)[0]:
        b = os.read(p.stdout.fileno(), 1000)
        if not b: break
        got += b
    check("prompt", got == want, got, want)
ask = build("ask", """fn main() {
    write("name? ")
    let a = read_line() ?? "-"
    write("age? ")
    let b = read_line() ?? "-"
    write("code? ")
    let c = read_bytes(3) ?? "-"
    write("rest? ")
    let d = read_stdin()
    print("{a}|{b}|{c}|{d}")
}
""")
p = start(ask)
sees(p, b"name? "); p.stdin.write(b"ann\r\n")
sees(p, b"age? "); p.stdin.write(b"7\n")
sees(p, b"code? "); p.stdin.write(b"xyz")
sees(p, b"rest? "); p.stdin.write(b"1\n2"); p.stdin.close()
sees(p, b"ann|7|xyz|1\n2\n"); p.wait(20)
# all at once: the rest begins behind what the lines took
r = subprocess.run([ask], input=b"ann\n7\nxyz1\n2", capture_output=True, timeout=20)
check("all at once", r.stdout == b"name? age? code? rest? ann|7|xyz|1\n2\n", r.stdout)
# a line that comes in two pieces, and two lines in one: both answers are out before it waits again
echo = build("echo", 'fn main() { while let l = read_line() { print("<{l}>") } }\n')
p = start(echo)
p.stdin.write(b"a\nb\nc"); sees(p, b"<a>\n<b>\n"); p.stdin.write(b"d\n"); sees(p, b"<cd>\n"); p.stdin.close(); check("end", p.wait(20) == 0)
# who looks whether something is there shows what was printed, too
poll = build("poll", """use "std/time"
fn main() {
    let a = read_line()!
    print("got {a}")
    let b = read_line()!
    print("got {b}")
    while not input_waiting() { sleep_ms(1) }
    print("then {read_line()!}")
}
""")
p = start(poll)
p.stdin.write(b"1\n2\n"); sees(p, b"got 1\ngot 2\n"); p.stdin.write(b"3\n"); sees(p, b"then 3\n"); p.stdin.close(); p.wait(20)
# many lines: as good as no system calls
if shutil.which("strace"):
    r = subprocess.run(["strace", "-f", "-c", "-e", "trace=write", "-o", f"{tmp}/calls", echo], input=b"some words\n" * 50000, capture_output=True, timeout=60)
    n = [int(l.split()[3]) for l in open(f"{tmp}/calls") if l.rstrip().endswith(" write")]
    if r.returncode == 0 and n: check("writes", n[0] < 100, n)
shutil.rmtree(tmp)
print("input:", "FAILED" if bad else "fine"); sys.exit(1 if bad else 0)
