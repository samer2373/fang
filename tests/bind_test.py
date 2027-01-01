#!/usr/bin/env python3
"""`fang bind`: tests/bind/odd.h is read, and every kind of thing in it used; then headers of the system. usage: bind_test.py FANG"""
import os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-bind-"); done = 0
for f in ("odd.h", "odd.c", "use.fang"): shutil.copy(f"{here}/bind/{f}", tmp)
def go(*a): r = subprocess.run([fang, *a], cwd=tmp, capture_output=True, text=True, encoding="utf-8", timeout=200); return r.returncode, re.sub("\x1b\\[[0-9;]*m", "", r.stdout + r.stderr)
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info); sys.exit(1)
    done += 1
c, o = go("bind", "odd.h", "./odd.c", "-o", "odd.fang"); ok("bind", c == 0 and "28 functions, 12 types, 25 constants; 3 functions" in o, o)
c, o = go("test", "use.fang"); ok("use", c == 0 and o.count(" ok") == 7, o)
c, o = go("test", "--release", "use.fang"); ok("use, optimized", c == 0 and o.count(" ok") == 7, o)
c, o = go("check", "odd.fang"); ok("all of it", c == 0 or o.count("error[") == 1 and "no-main" in o, o)
c, o = go("bind", "odd.h", "odd", "--", "-DODD_H"); ok("nothing in it", c == 1 and "declares nothing" in o, o)
c, o = go("bind", "no_such.h", "x"); ok("no such header", c == 1 and "cannot read no_such.h" in o, o)
c, o = go("bind", "odd.h"); ok("usage", c == 1 and "usage" in o, o)
# macros that name each other twice, or hand each other on, become millions of words: left out, and quickly
deep = "int f(int x);\n#define A0 1+1\n" + "".join(f"#define A{i} A{i-1}+A{i-1}\n" for i in range(1, 30)) + "#define D(x) x+x\n#define E " + "D(" * 26 + "1" + ")" * 26 + "\n#define P0(x, y) x+x+y\n" + "".join(f"#define P{i}(x, y) P{i-1}(P{i-1}(x, y), y)\n" for i in range(1, 9)) + "#define BIG P8(1, 2)\n#define SMALL P1(1, 2)\n#define SELF SELF+1\n"
open(f"{tmp}/deep.h", "w").write(deep); t0 = time.time(); c, o = go("bind", "deep.h", "c", "-o", "deep.fang"); took = time.time() - t0
made = open(f"{tmp}/deep.fang").read() if c == 0 else ""
ok("macros that double", c == 0 and "20 macros would become more than 10000 words" in o and "const A11 = 4096" in made and "const SMALL = 10\n" in made and not re.search("const (A12|E|BIG) ", made) and "BIG" in made, o + made)
ok("and not for long", took < 20, took)
# whatever the headers of this system contain, what comes out must be right Fang, and the C compiler has compared all structs
def system(h):
    n = re.sub(r"\W", "_", h) + ".fang"; c, o = go("bind", h, "c", "-o", n)
    if c: return h, False, o
    c, p = go("check", n); return h, c == 0 or p.count("error[") == 1 and "no-main" in p, o + p[:2000]
names = ["stdio.h", "stdlib.h", "string.h", "math.h", "time.h", "signal.h", "locale.h", "errno.h", "fcntl.h"] + (["windows.h", "winsock2.h", "io.h"] if os.name == "nt" else ["unistd.h", "sys/stat.h", "sys/socket.h", "netdb.h", "dirent.h", "pthread.h", "poll.h", "termios.h", "sys/mman.h", "netinet/in.h", "dlfcn.h", "sys/time.h", "pwd.h"])
for h, good, o in ThreadPoolExecutor(4).map(system, names): ok(h, good, o)
shutil.rmtree(tmp, ignore_errors=True); print(f"{done} checks passed")
