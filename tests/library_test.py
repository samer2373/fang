#!/usr/bin/env python3
"""Libraries: `fang build --lib`, used from Python, C, C++ and JavaScript. Mistakes, threads, copies of the process, hostile arguments, memory, two at once.
usage: library_test.py FANG [native|wasm]     without zig or node the part for WebAssembly is left out, and it says so"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); only = sys.argv[2] if len(sys.argv) > 2 else ""
WIN, MAC = sys.platform == "win32", sys.platform == "darwin"
tmp = tempfile.mkdtemp(prefix="fang-library-"); bad = []; n = [0]
def run(*a, **k):
    try: return subprocess.run(a, cwd=k.pop("cwd", tmp), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, **k)
    except subprocess.TimeoutExpired as e: return subprocess.CompletedProcess(a, -99, "", "too slow: " + str(e.stdout)[-300:])
def check(name, ok, more=""):
    n[0] += 1
    if not ok: bad.append(f"{name}: {more}")
FAST = r'''// The average. Of nothing it is 0.
export fn mean(xs: []f64) -> f64 {
    if xs.len == 0 { return 0.0 }
    var t = 0.0
    for x in xs { t += x }
    return t / xs.len as f64
}
/// A "name" for \ addresses */ """
export fn slug(s: str) -> str {
    var b = List<u8>{}
    for c in s.lower().bytes { if c >= 'a' and c <= 'z' or c >= '0' and c <= '9' { b.push(c) } else if b.len > 0 and b[b.len - 1] != '-' { b.push('-') } }
    return b.str()
}
export fn add(a: i64, b: i64) -> i64 { return a + b }
export fn at(xs: []i32, i: i64) -> i32 { return xs[i] }
export fn scale(xs: [mut]f32, by: f32) { for i in 0..xs.len { xs[i] *= by } }
export fn spoil(xs: [mut]i64) {
    xs[0] = 7
    xs[xs.len] = 1
}
export fn onto(to: [mut]f64, from: []f64) { for i in 0..to.len { to[i] = from[i] } }
export fn evens(n: i64) -> List<i64> {
    var out = List<i64>{}
    for i in 0..n { out.push(i * 2) }
    return out
}
export fn half(n: i64) -> ?i64 { return if n % 2 == 0 { n / 2 } else { none } }
export fn yes(a: ?bool, b: bool) -> ?bool { return if let x = a { x and b } else { none } }
export fn first(s: ?str, or_else: str) -> ?str { return if let t = s { if t == "" { none } else { t } } else { or_else } }
export fn maybe(xs: ?[]u16, x: ?f32, n: ?i8) -> ?List<u16> {
    let ys = xs else { return none }
    var out = List<u16>{}
    for y in ys { out.push(y) }
    if let v = x { out.push(v as u16) }
    if let v = n { out.push(v as u16) }
    return out
}
export fn cut(s: str, a: i64, b: i64) -> str { return s[a..b] }
export fn flip(b: []u8) -> List<u8> {
    var out = List<u8>{}
    for x in b { out.push(255 - x) }
    return out
}
export fn deep(n: i64) -> i64 { return if n == 0 { 0 } else { deep(n - 1) + 1 } }
export fn need(n: u8) -> u8 requires n > 2 { return n }
export fn inner(xs: []i64, i: i64) -> i64 requires i >= 0, i < xs.len { return xs[i] }
export fn total(xs: []i64) -> i64 {
    var t = 0
    par for i in 0..xs.len { t += xs[i] }
    return t
}
export fn all_in(xs: []i64, k: i64) -> i64 {
    var t = 0
    par for i in 0..xs.len { t += xs[xs[i] * k] }
    return t
}
// every part of the loop needs memory and may go deep
export fn heavy(n: i64, limit: i64) -> i64 {
    var t = 0
    par for i in 0..n {
        let xs = [i; 1000]
        t += xs[999] + deep(if i == limit { 1 << 40 } else { 10 })
    }
    return t
}
export fn eat(mb: i64) -> i64 {
    var xs = [1 as u8; mb << 20]
    xs[7] = 2
    return xs.len
}
export fn work(n: i64) -> i64 {
    var x: u64 = 1
    for i in 0..n { x = x *% 6364136223846793005 +% 1 }
    return (x >> 60) as i64
}
export fn lambda(int: i64, int_len: ?[]f64) -> f64 { return if let x = int_len { x.len as f64 } else { int as f64 } }
export fn leave(code: i64) { exit(code) }
export fn stop(why: str) { panic(why) }
export fn say(s: str, fail: bool) {
    print("say {s}")
    if fail { panic("after that") }
}
export fn u(a: u64, b: u32, c: u16, d: i16, e: i32) -> u64 { return a +% b as u64 +% c as u64 +% (d as i64) as u64 +% (e as i64) as u64 }
export fn home() -> ?str { return env("FANG_LIBRARY_TEST") }
export fn words(s: str) -> i64 {
    var m = Map<str, i64>{}
    for w in s.split(' ') { m[w] = (m[w] ?? 0) + 1 }
    return m.len()
}
export fn nothing() {}
fn main() { print(mean([1.0, 2.0])) }
'''
OTHER = r'''// another library with functions of the same names
export fn add(a: i64, b: i64) -> i64 { return a * 1000 + b }
export fn total(xs: []i64) -> i64 {
    var t = 0
    par for i in 0..xs.len { t += xs[i] * 2 }
    return t
}
export fn error_(s: str) -> str { return "<{s}>" }
export fn stop(why: str) { panic("other: {why}") }
'''
def write(name, text):
    with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="\n") as f: f.write(text)
def build(src, out, *a): return run(fang, "build", "--lib", *a, src, "-o", out)

# ---- Python
HEAD = r'''
import array, ctypes, gc, os, random, sys, threading, time
import fast, other
def fails(kind, f, *a, has=""):
    try: r = f(*a)
    except BaseException as e:
        assert type(e) is kind and has in str(e), f"{f.__name__}{str(a)[:80]}: wanted {kind.__name__} `{has}`, got {type(e).__name__} `{e}`"
        return str(e)
    raise AssertionError(f"{f.__name__}{str(a)[:80]}: wanted {kind.__name__}, got {str(r)[:80]}")
def same(a, b): assert a == b and type(a) is type(b), (a, b)
def memory():
    gc.collect()
    if not os.path.exists("/proc/self/status"): import subprocess; return int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True).stdout) / 1024
    for l in open("/proc/self/status"):
        if l.startswith("VmRSS"): return int(l.split()[1]) / 1024
E = fast.FangError
'''
PY = {}
PY["values"] = r'''
same(fast.mean([1, 2, 3.5, 1.5]), 2.0); same(fast.mean([]), 0.0); same(fast.mean((1, 2)), 1.5); same(fast.mean(range(5)), 2.0); same(fast.mean(x for x in [4.0]), 4.0)
same(fast.slug("Hello you, Wörld"), "hello-you-w-rld"); same(fast.slug(""), ""); same(fast.slug("a\0b"), "a-b")
same(fast.add(2**63 - 1, 0), 2**63 - 1); same(fast.add(-2**63, 0), -2**63); same(fast.at([1, -2**31], 1), -2**31); same(fast.add(True, 1), 2)
a = array.array("f", [1, 2, 3]); same(fast.scale(a, 2), None); same(list(a), [2.0, 4.0, 6.0])
same(fast.scale(array.array("f"), 2), None); odd = memoryview(bytearray(17)); odd = odd[1 + (-ctypes.addressof(ctypes.c_char.from_buffer(odd)) % 8):][:0].cast("f"); same(fast.scale(odd, 2), None); same(fast.mean(odd), 0.0); b = bytearray(8); fast.onto(memoryview(b).cast("d"), [1.0]); same(memoryview(b).cast("d")[0], 1.0)
same(fast.evens(4), [0, 2, 4, 6]); same(fast.evens(0), []); same(fast.half(6), 3); same(fast.half(5), None)
same([fast.yes(x, y) for x in (None, True, False) for y in (True, False)], [None, None, True, False, False, False])
same([fast.first(x, "zö") for x in (None, "", "q\0r")], ["zö", None, "q\0r"])
same(fast.maybe(None, None, None), None); same(fast.maybe([], None, None), []); same(fast.maybe([65535], 2.5, -1), [65535, 2, 65535]); same(fast.maybe([1], None, 3), [1, 3])
same(fast.flip(b"\0\1"), b"\xff\xfe"); same(fast.flip([255, 0]), b"\0\xff"); same(fast.flip(bytearray()), b"")
same(fast.lambda_(3, None), 3.0); same(fast.lambda_(3, []), 0.0); same(fast.lambda_(int=4, int_len=[1, 2]), 2.0)
same(fast.u(2**64 - 1, 2**32 - 1, 65535, -32768, -2**31), (2**64 - 1 + 2**32 - 1 + 65535 - 32768 - 2**31) % 2**64); same(fast.nothing(), None)
same(fast.total(array.array("q", range(3_000_000))), 2999999 * 1500000); same(fast.deep(1000), 1000); same(fast.words("a b a  b"), 3); same(fast.inner([5, 6], 1), 6)
assert "average" in fast.mean.__doc__ and "mean(xs: []f64) -> f64" in fast.mean.__doc__ and "addresses" in fast.slug.__doc__
# no copies: what is given is what is read, and a view keeps it from being resized meanwhile, but not after that
big = array.array("d", bytes(8 * 4_000_000)); t = time.perf_counter(); fast.mean(big); big.append(1.0); assert time.perf_counter() - t < 1
t = bytearray(b"abc"); fast.flip(t); t.append(1)
try: fast.onto(t, [1.0])
except TypeError: pass
t.append(1)
'''
PY["numpy"] = r'''
try: import numpy as np
except ImportError: print("without NumPy"); sys.exit()
x = np.arange(6, dtype=np.float64); same(fast.mean(x), 2.5); same(fast.mean(x[::2]), 2.0); same(fast.mean(x.astype(">f8")), 2.5); same(fast.mean(x.astype("i4")), 2.5)
x.flags.writeable = False; same(fast.mean(x), 2.5); fails(TypeError, fast.onto, x, x)
y = np.zeros(4, np.float32) + 1; fast.scale(y, np.float32(3)); same(y.tolist(), [3.0] * 4); fast.scale(y[1:3], 2); same(y.tolist(), [3.0, 6.0, 6.0, 3.0]); fails(TypeError, fast.scale, y[::2], 1)
fails(ValueError, fast.mean, np.zeros((2, 2)), has="2 dimensions"); fails(TypeError, fast.at, np.zeros(3), 0); same(fast.at(np.arange(3, dtype=np.int32), np.int64(2)), 2); same(fast.total(np.arange(10)), 45)
same(fast.yes(np.bool_(True), True), True); odd = np.frombuffer(bytes(1) + np.arange(3.0).tobytes(), dtype=np.float64, offset=1); same(fast.mean(odd), 1.0)
'''
PY["refused"] = r'''
fails(OverflowError, fast.add, 2**63, 0, has="add: a: "); fails(OverflowError, fast.add, 0, -2**63 - 1, has="add: b: "); fails(OverflowError, fast.need, 256); fails(OverflowError, fast.need, -1)
fails(OverflowError, fast.u, -1, 0, 0, 0, 0); fails(OverflowError, fast.u, 0, 0, 0, 32768, 0); fails(OverflowError, fast.maybe, [65536], None, None); fails(OverflowError, fast.maybe, [1], None, 128)
for x in (1.5, "1", None, b"1", [1]): fails(TypeError, fast.add, x, 1, has="a whole number is needed")
for x in ("1", None, b"1", [1]): fails(TypeError, fast.scale, array.array("f"), x)
for x in (1, None, b"a", ["a"]): fails(TypeError, fast.slug, x, has="slug: s: str is needed")
for x in (1, 0, "", None): fails(TypeError, fast.yes, True, x)
fails(UnicodeEncodeError, fast.slug, "\ud800")
for x in (1, None, "abc", [1, "a"], [None], {1: 2}.items(), object()): fails(TypeError, fast.mean, x, has="mean: xs: ")
fails(TypeError, fast.at, [1.0], 0); fails(OverflowError, fast.at, [2**31], 0); fails(TypeError, fast.at, array.array("d", [1]), 0)
fails(ValueError, fast.mean, memoryview(bytes(32)).cast("d", [2, 2]), has="2 dimensions"); same(fast.mean(memoryview(array.array("d", range(6)))[::2]), 2.0)
fails(TypeError, fast.scale, [1.0], 2, has="writes into it"); fails(TypeError, fast.scale, array.array("d", [1]), 2, has="'f' (32 bits)"); fails(TypeError, fast.scale, bytes(4), 2); fails(TypeError, fast.scale, memoryview(bytes(8)).cast("f"), 2)
fails(TypeError, fast.scale, memoryview(array.array("f", range(6)))[::2], 2); d = array.array("d", [1, 2, 3]); fails(ValueError, fast.onto, d, d, has="lies in the same memory"); m = memoryview(d)
fast.onto(m[:1], m[1:]); same(d[0], 2.0); fails(ValueError, fast.onto, m[:2], m[1:])
class Liar:
    def __index__(self): raise RuntimeError("no")
    def __iter__(self): raise RuntimeError("no")
fails(RuntimeError, fast.add, Liar(), 1); fails(RuntimeError, fast.mean, Liar())
class Inside:                                  # numbers that call the library while they are read
    def __iter__(self):
        for i in range(3): yield fast.add(i, 1)
same(fast.mean(Inside()), 2.0)
# straight at the compiled functions, as a mistaken program would
f = fast._lib.fast_slug; f.argtypes = [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_void_p]; r = ctypes.c_void_p(); k = ctypes.c_int64(); why = fast._lib.fast_error
def raw(b, size): return f(b, size, ctypes.byref(r), ctypes.byref(k))
for b, size, has in ((b"a", -1, b"negative"), (None, 3, b"null pointer"), (b"a", 2**62, b"too large")): same(raw(b, size), 2); assert has in why() and why().startswith(b"slug: s: "), why(); same(r.value, None)
same(f(b"a", 1, None, ctypes.byref(k)), 2); same(f(b"a", 1, ctypes.byref(r), None), 2); same(raw(None, 0), 0); same(ctypes.string_at(r.value, 1), b"\0"); fast._lib.fast_free(r); fast._lib.fast_free(None)
g = fast._lib.fast_mean; b = ctypes.create_string_buffer(32); d = ctypes.c_double(); same(g(ctypes.addressof(b) + 1, 1, ctypes.byref(d)), 2); assert b"multiple" in why()
# what is UTF-8 is what Python says it is
rnd = random.Random(5); parts = [b"a", b"abcdefgh", "é".encode(), "€".encode(), "😀".encode(), b"\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe0\x80\x80", b"\xf0\x80\x80\x80", b"\xff", b"\xc3", b"\xe2\x82", b"\xf0\x9f\x98", b"\xf4\x8f\xbf\xbf", b"\xed\x9f\xbf"]
seen = [0, 0]
for i in range(40000):
    b = b"".join(rnd.choice(parts[:5] if rnd.random() < .8 else parts) for _ in range(rnd.randrange(9))) if i % 2 else bytes(rnd.choice((rnd.randrange(256), rnd.randrange(0x80, 0xc0), rnd.randrange(0xe0, 0xf5))) for _ in range(rnd.randrange(1, 5)))
    try: b.decode(); ok = 0
    except UnicodeDecodeError: ok = 2
    assert raw(b, len(b)) == ok, b
    seen[ok // 2] += 1
    if not ok: fast._lib.fast_free(r)
assert min(seen) > 5000, seen
'''
PY["mistakes"] = r'''
for _ in range(300):
    same(fails(E, fast.add, 2**62, 2**62), "fast.fang:14:49: integer overflow"); same(fails(E, fast.at, [1, 2, 3], 7), "fast.fang:15:51: index 7 out of bounds (len 3)")
    fails(E, fast.at, [1], -1); fails(E, fast.need, 2, has="precondition failed"); fails(E, fast.inner, [1, 2], 2, has="precondition failed"); fails(E, fast.inner, [], 0); fails(E, fast.cut, "abc", 2, 1)
    same(fails(E, fast.stop, "no ö"), "panic: no ö"); same(fails(E, fast.stop, ""), "panic: "); same(fails(E, fast.leave, 0), "the library called exit(0)"); same(fails(E, fast.leave, 107), "the library called exit(107)"); same(fast.add(1, 2), 3)
for _ in range(20): fails(E, fast.deep, 10**9, has="stack overflow"); same(fast.deep(1000), 1000)
xs = array.array("q", range(300_000))
for _ in range(30):
    fails(E, fast.all_in, xs, 3, has="out of bounds (len 300000)"); same(fast.all_in(xs, 1), sum(xs)); fails(E, fast.heavy, 2000, 1500, has="stack overflow"); same(fast.heavy(2000, -1), 1999000 + 20000)
fails(E, fast.eat, 100_000, has="out of memory"); fails(E, fast.eat, 1 << 40); same(fast.eat(1), 1 << 20)
a = array.array("q", [1, 2]); fails(E, fast.spoil, a); same(a[0], 7)          # what was written before the mistake stays written
s = fails(E, fast.stop, "é" * 3000); assert s.startswith("panic: éé") and 900 < len(s.encode()) < 1000 and s.endswith("é")
fails(UnicodeDecodeError, fast.cut, "aé", 0, 2); same(fast.cut("aé", 0, 1), "a"); same(fails(other.FangError, other.stop, "x"), "panic: other: x")
'''
PY["output"] = r'''
fast.say("a", False); os.write(1, b"host\n"); fails(E, fast.say, "b", True, has="panic: after that"); os.write(1, b"host\n"); fast.say("c" * 70000, False); os.write(1, b"end\n")
'''
PY["memory"] = r'''
if sys.platform == "win32": sys.exit()          # (nobody to ask without packages)
def calls(n):
    for i in range(n):
        fast.slug("Some Words To Use"); fast.evens(50); fast.add(i, 1); fast.mean([1.0, 2.0]); fast.words("a b c a")
        if i % 10 == 0:
            try: fast.at([1], 5)
            except E: pass
            try: fast.total(xs)
            except E: pass
            try: fast.slug("\udc00")
            except ValueError: pass
xs = array.array("q", range(2000)); calls(5000); before = memory(); calls(95_000); middle = memory(); calls(95_000); after = memory()          # more than a million calls
assert min(middle - before, after - middle) < 1.5, (before, middle, after)
fast.eat(700); fast.eat(700); big = memory(); assert big - before < 100, (before, big)          # and what one large call took is given back
'''
PY["threads"] = r'''
xs = array.array("q", range(200_000)); want = sum(xs); wrong = []; start = threading.Barrier(12)
def one(k):
    try:
        start.wait(); r = random.Random(k)
        for i in range(1500):
            c = r.randrange(6)
            if c == 0: same(fast.add(k, i), k + i)
            elif c == 1: same(fails(E, fast.stop, f"{k} {i}"), f"panic: {k} {i}")
            elif c == 2: same(fast.slug(f"A {k} {i}"), f"a-{k}-{i}")
            elif c == 3: same(other.error_(f"{k}"), f"<{k}>")
            elif c == 4 and i % 9 == 0: same(fast.total(xs), want); same(other.total(xs), want * 2)
            elif c == 5 and i % 9 == 0: fails(E, fast.all_in, xs, 2 + k, has="out of bounds"); fails(E, fast.deep, 10**9, has="stack overflow")
    except BaseException as e: wrong.append(f"{k}: {type(e).__name__} {e}")
for size in (0, 256 << 10):                    # as Python makes them, and with little stack
    threading.stack_size(size); ts = [threading.Thread(target=one, args=(k,)) for k in range(12)]; [t.start() for t in ts]; [t.join() for t in ts]; assert not wrong, wrong[:3]
# a long call does not hold up the rest of the program
seen = []; t = threading.Thread(target=lambda: seen.append(fast.work(400_000_000))); t0 = time.perf_counter(); t.start(); k = 0
while t.is_alive(): k += 1; time.sleep(0.001)
assert k > 5 or time.perf_counter() - t0 < .05, k
'''
PY["copies"] = r'''
if not hasattr(os, "fork"): sys.exit()
import warnings; warnings.simplefilter("ignore")
xs = array.array("q", range(300_000)); want = sum(xs); same(fast.total(xs), want); same(other.total(xs), want * 2)
def child():
    pid = os.fork()
    if pid == 0:
        try:
            same(fast.total(xs), want); same(other.total(xs), want * 2); fails(E, fast.all_in, xs, 3); fails(E, fast.stop, "x"); same(fast.total(xs), want); same(fast.slug("A b"), "a-b"); os._exit(0)
        except BaseException as e: os.write(2, str(e).encode()); os._exit(1)
    end = time.time() + 60
    while time.time() < end:
        p, st = os.waitpid(pid, os.WNOHANG)
        if p: assert st == 0, st; return
        time.sleep(0.002)
    os.kill(pid, 9); raise AssertionError("the copy of the process hangs")
for _ in range(5): child()
stop = []                                      # also while other threads are in the middle of a call
def busy():
    while not stop: fast.total(xs); fast.work(200_000)
t = threading.Thread(target=busy); t.start()
try:
    for _ in range(40): child()
finally: stop.append(1); t.join()
same(fast.total(xs), want)
'''
PY["little room"] = r'''
try: import resource
except ImportError: sys.exit()
if sys.platform != "linux": sys.exit()
used = int(open("/proc/self/statm").read().split()[0]) * 4096; resource.setrlimit(resource.RLIMIT_AS, (used + (3 << 30), resource.RLIM_INFINITY))
xs = array.array("q", range(300_000)); same(fast.total(xs), sum(xs)); same(fast.slug("A b"), "a-b"); fails(E, fast.eat, 3000, has="out of memory"); same(fast.add(1, 1), 2)
keep = bytearray(700 << 20); threading.Thread(target=print).start()           # most of it is left for the host
'''
PY["environment"] = r'''
os.environ["FANG_LIBRARY_TEST"] = "one"; same(fast.home(), "one")
for i in range(2000): os.environ[f"X{i % 50}"] = "y" * i
os.environ["FANG_LIBRARY_TEST"] = "two"; same(fast.home(), "one")
'''
PY["loaded again"] = r'''
if sys.platform == "win32": sys.exit()
import _ctypes, importlib
xs = array.array("q", range(300_000))
for i in range(5): same(fast.total(xs), sum(xs)); _ctypes.dlclose(fast._lib._handle); importlib.reload(fast)
time.sleep(0.05); same(fast.total(xs), sum(xs))
'''
PY["many"] = r'''
# the room that Linux keeps for variables of threads in what is loaded later is small, and everybody's
import importlib.util, shutil
if sys.platform != "linux": sys.exit()
xs = array.array("q", range(100_000))
for i in range(40):
    d = os.path.join(os.path.dirname(fast.__file__), f"many{i}"); os.makedirs(d); shutil.copy(fast.__file__, d); shutil.copy(os.path.join(os.path.dirname(fast.__file__), "libfast.so"), d)
    s = importlib.util.spec_from_file_location(f"fast{i}", os.path.join(d, "fast.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); same(m.add(i, 1), i + 1)
    if i % 10 == 0: same(m.total(xs), sum(xs))
'''
# ---- C and C++
C = r'''
#include "fast.h"
#include "other.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef _WIN32
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <sys/resource.h>
#include <unistd.h>
static void mine(int n) { (void)n; }
static struct { struct { void *f; int flags, in_mask; } acts[32]; stack_t stack; struct rlimit limit; int flags[3]; } was, now;
static void look(int i) {
  memset(i ? &now : &was, 0, sizeof was);
  for (int n = 1; n < 32; n++) { // (the rest of it is not always written)
    struct sigaction a; sigaction(n, 0, &a); (i ? &now : &was)->acts[n].f = (void *)a.sa_handler; (i ? &now : &was)->acts[n].flags = a.sa_flags;
    for (int m = 1; m < 32; m++) (i ? &now : &was)->acts[n].in_mask += sigismember(&a.sa_mask, m) << (m % 20);
  }
  sigaltstack(0, i ? &now.stack : &was.stack); getrlimit(RLIMIT_STACK, i ? &now.limit : &was.limit);
  for (int k = 0; k < 3; k++) (i ? &now : &was)->flags[k] = fcntl(k, F_GETFL) + 1000 * fcntl(k, F_GETFD);
}
static __thread int own = 5;
static void *thread(void *x) {
  for (int i = 0; i < 2000; i++) { int64_t r; char w[40], *s; int64_t n; int l = snprintf(w, sizeof w, "%d %d", (int)(size_t)x, i); own = i;
    assert(!fast_add(i, 1, &r) && r == i + 1); assert(fast_stop(w, l) == FAST_FAILED); assert(!strcmp(fast_error() + 7, w)); assert(!fast_slug(w, l, &s, &n) && n == l); fast_free(s); assert(own == i); }
  return 0;
}
#endif
int main(void) {
#ifndef _WIN32
  signal(SIGSEGV, mine); signal(SIGPIPE, mine); signal(SIGUSR1, mine); look(0);
#endif
  double xs[4] = {1, 2, 3, 6}, d = 0; int64_t n = 0, k = 0, many[50000], *list; char *s; bool there;
  assert(!fast_mean(xs, 4, &d) && d == 3); assert(!fast_mean(NULL, 0, &d) && d == 0); assert(!fast_mean((double *)((char *)xs + 1), 0, &d) && d == 0); assert(fast_mean(NULL, 1, &d) == FAST_REFUSED); assert(fast_mean(xs, -1, &d) == FAST_REFUSED); assert(fast_mean(xs, 4, NULL) == FAST_REFUSED);
  assert(!fast_slug("Hello you", 9, &s, &n) && n == 9 && !strcmp(s, "hello-you")); fast_free(s);
  assert(fast_slug("\xff", 1, &s, &n) == FAST_REFUSED && !s && !n && strstr(fast_error(), "UTF-8"));
  assert(fast_at((const int32_t *)many, 2, 2, (int32_t *)&k) == FAST_FAILED && strstr(fast_error(), "out of bounds"));
  assert(!fast_evens(3, &list, &n) && n == 3 && list[2] == 4); fast_free(list); assert(!fast_half(3, &k, &there) && !there); assert(!fast_half(4, &k, &there) && there && k == 2);
  assert(!fast_first(NULL, 0, "x", 1, &s, &n, &there) && there && n == 1); fast_free(s); assert(!fast_first("", 0, "x", 1, &s, &n, &there) && !there && !s);
  float f = 2.5f; int8_t i8 = -1; uint16_t u = 7, *us; assert(!fast_maybe(&u, 1, &f, &i8, &us, &n, &there) && there && n == 3 && us[1] == 2 && us[2] == 65535); fast_free(us);
  assert(fast_deep(1000000000, &k) == FAST_FAILED); assert(fast_onto(xs, 2, xs + 1, 2) == FAST_REFUSED); assert(!fast_onto(xs, 2, xs + 2, 2) && xs[1] == 6);
  for (int i = 0; i < 50000; i++) many[i] = i;
  for (int i = 0; i < 200; i++) { assert(!fast_total(many, 50000, &k) && k == 1249975000); assert(!other_total(many, 50000, &k) && k == 2499950000); assert(fast_all_in(many, 50000, 2, &k) == FAST_FAILED); }
  assert(fast_lambda(1, NULL, 0, &d) == 0 && d == 1); assert(!other_add(1, 2, &k) && k == 1002); fflush(stdout);
#ifndef _WIN32
  pthread_t t[8]; for (size_t i = 0; i < 8; i++) assert(!pthread_create(&t[i], 0, thread, (void *)i));
  for (int i = 0; i < 8; i++) pthread_join(t[i], 0);
  look(1); assert(!memcmp(&was, &now, sizeof was));
#endif
  puts("fine"); return 0;
}
'''
CPP = '#include "fast.h"\n#include "other.h"\nint main() { int64_t r; return fast_add(1, 2, &r) || r != 3 || other_add(1, 2, &r) || r != 1002; }\n'
# calls from within a call, by way of C
BACK = r'''extern "back.c" { fn back_there(x: i64) -> i64 }
export fn outer(x: i64) -> i64 { return back_there(x) + 1 }
'''
BACK_C = "#include <stdint.h>\nint back_outer(int64_t, int64_t *);\nint64_t back_there(int64_t x) { int64_t r = 0; return x == 0 ? 10 : 100 + back_outer(0, &r); }\n"

ERRORS = [
    ("struct P { a: i64 }\nexport fn P.x(self) -> i64 { return self.a }", "a method cannot be exported"), ("export fn f<T>(x: T) -> T { return x }", "a function for any type"),
    ("export fn f(x: List<f64>) -> i64 { return x.len }", "take a slice, `[]f64`"), ("export fn f(x: ?List<f64>) {}", "take a slice, `[]f64`"), ("struct P { a: i64 }\nexport fn f(x: P) {}", "`P` cannot come from"),
    ("struct P { a: i64 }\nexport fn f() -> P { return P{} }", "`P` cannot go to"), ("export fn f() -> List<str> { return [] }", "lists of numbers (`List<f64>`)"), ("export fn f(x: []bool) {}", "`[]bool` cannot come"),
    ("export fn f(x: ??i64) {}", ""), ("export fn f(x: fn(i64) -> i64) {}", "cannot come from"), ("export fn f(x: &i64) {}", "cannot come from"), ("export fn f(mut x: i64) { x = 1 }", "cannot lend its variable"),
    ("fn f() {}", "nothing here is for other languages"), ("export fn free() {}", "a function `free` already"), ("export fn _a() {}", "cannot begin with `_`"), ("export struct P { a: i64 }", "only functions are exported"),
    ('export fn f() { run_process(["ls"]) }', "a library cannot start other programs: f -> run_process"), ('fn g() -> str { return read_line() ?? "" }\nexport fn f() -> str { return g() }', "a library cannot read standard input"),
    ('use "std/work"\nexport fn f() -> i64 { return at_once(3, 2, |i| i).len }', "a library cannot copy the process"), ('export fn f(s: str) -> i64 { return s.nothing() }', "nothing"),
]
def one_error(a):
    i, (src, want) = a; write(f"e{i}.fang", src + "\n"); r = build(f"e{i}.fang", f"e{i}"); out = r.stdout + r.stderr
    check(f"error {i}", r.returncode == 1 and want in out and "C compiler" not in out, f"wanted `{want}` for\n{src}\n{out[:600]}")
def one_py(a):
    name, text = a; p = f"t_{name.replace(' ', '_')}.py"; write(p, HEAD + text); r = run(sys.executable, "-X", "faulthandler", p, env={**os.environ, "PYTHONPATH": tmp, "PYTHONIOENCODING": "utf-8"})
    ok = r.returncode == 0
    if name == "output": ok = ok and r.stdout.replace("\r", "") == "say a\nhost\nsay b\nhost\nsay " + "c" * 70000 + "\nend\n"
    check(f"Python, {name}", ok, f"exit {r.returncode}\n{r.stdout[-500:]}{r.stderr[-2500:]}")
def compiler(plus=False):
    given = os.environ.get("FANG_TEST_CC")
    if given: return given.split()
    for c in () if WIN else (("clang++", "g++") if plus else ("clang", "gcc")):
        if shutil.which(c): return [c]
    return [sys.executable, "-m", "ziglang", "c++" if plus else "cc"]
def one_c(a):
    name, text, flags, plus = a; exe = f"{name}.exe"; write(name, text)
    libs = ["fast.dll", "other.dll"] if WIN else [f"-Wl,-rpath,{tmp}", "-L.", "-lfast", "-lother", "-pthread", "-lm"]
    b = run(*compiler(plus), "-g", "-Wall", "-Wextra", "-Werror", "-UNDEBUG", *flags, name, "-o", exe, *libs)
    if b.returncode: return check(name, False, b.stderr[-1500:])
    r = run(os.path.join(tmp, exe)); check(name, r.returncode == 0, f"exit {r.returncode} {r.stdout[-300:]}{r.stderr[-800:]}")
def permissions():
    write("reads.fang", 'export fn f() -> ?str { return read_file("reads.fang") }\n'); r = build("reads.fang", "reads", "--allow", "none"); check("--allow none", r.returncode == 1 and "can read files: f -> read_file" in r.stderr + r.stdout, r.stdout + r.stderr)
    r = build("reads.fang", "reads", "--allow", "read"); check("--allow read", r.returncode == 0 and "no second lock" in r.stderr, r.stdout + r.stderr)
    r = build("reads.fang", "reads", "--allow", "read=x"); check("--allow read=x", r.returncode == 2 and "cannot be used with --lib" in r.stderr, r.stderr); r = build("reads.fang", "reads", "--env", "HOME"); check("--env", r.returncode == 2, r.stderr)
    r = run(sys.executable, "-c", "import reads; assert reads.f().startswith('export')", env={**os.environ, "PYTHONPATH": tmp}); check("a library that reads", r.returncode == 0, r.stderr)
    r = run(fang, "audit", "reads.fang"); check("audit", r.returncode == 0 and "f -> read_file" in r.stdout, r.stdout + r.stderr)
    for name in ("a-b", "1a", "pthread_x", "class", "_a"): r = build("other.fang", name); check(f"the name {name}", r.returncode == 2 and "cannot be the name" in r.stderr, r.stderr)
    write("name.fang", 'fn export(export: i64) -> i64 { return export }\nstruct S { export: i64 }\nfn main() {\n    print(export(2))\n    let export = S{export: 3}\n    print(export.export)\n}\n')
    r = run(fang, "run", "name.fang"); check("`export` as a name", r.stdout == "2\n3\n", r.stdout + r.stderr)
    r = run(fang, "run", "fast.fang"); check("a library as a program", r.stdout == "1.5\n", r.stdout + r.stderr); r = run(fang, "check", "fast.fang"); check("check", r.returncode == 0, r.stdout)
    r = run(fang, "check", "e4.fang") if os.path.exists(f"{tmp}/e4.fang") else None; check("check looks at what is exported", r is None or "cannot come from" in r.stdout + r.stderr, r and r.stdout)
    if not WIN:
        write("back.fang", BACK); write("back.c", BACK_C); r = build("back.fang", "back"); check("a library with C in it", r.returncode == 0, r.stderr)
        r = run(sys.executable, "-c", "import back; assert back.outer(0) == 11; assert back.outer(5) == 103; assert back.outer(0) == 11", env={**os.environ, "PYTHONPATH": tmp}); check("a call from within a call", r.returncode == 0, r.stderr)

JS = r'''
import * as fast from './fast.js'; import * as other from './other.js'; import assert from 'node:assert/strict';
const same = assert.deepStrictEqual, fails = (kind, has, f, ...a) => { let r; try { r = f(...a); } catch (e) { assert(e.name == kind && e.message.includes(has), `${f.name}: wanted ${kind} ${has}, got ${e.name} ${e.message}`); return e.message; } assert.fail(`${f.name} gave ${r}`); };
const E = 'FangError', big = n => BigInt64Array.from({ length: n }, (_, i) => BigInt(i));
same(fast.mean([1, 2, 3.5, 1.5]), 2); same(fast.mean([]), 0); same(fast.mean(new Float64Array([1, 2])), 1.5); same(fast.mean(new Float64Array([9, 1, 2]).subarray(1)), 1.5); same(fast.mean(new Uint8Array([1, 2])), 1.5);
same(fast.slug('Hello you, Wörld'), 'hello-you-w-rld'); same(fast.slug(''), ''); same(fast.add(2n ** 62n, 1), 2n ** 62n + 1n); same(fast.add(2 ** 53 - 1, -1), 2 ** 53 - 2); same(fast.add(-(2n ** 63n), 0), -(2n ** 63n));
const a = new Float32Array([1, 2, 3]); same(fast.scale(a, 2), undefined); same([...a], [2, 4, 6]); same(fast.evens(3), new BigInt64Array([0n, 2n, 4n])); same(fast.half(5), null); same(fast.half(6), 3);
same([null, true, false].map(x => fast.yes(x, true)), [null, true, false]); same([null, '', 'q\0r', undefined].map(x => fast.first(x, 'zö')), ['zö', null, 'q\0r', 'zö']);
same(fast.maybe(null, 1, 1), null); same(fast.maybe([1, 65535], 2.5, -1), new Uint16Array([1, 65535, 2, 65535])); same(fast.flip([0, 1]), new Uint8Array([255, 254])); same(fast.lambda(3, null), 3); same(fast.lambda(3, []), 0);
same(fast.u(2n ** 64n - 1n, 2 ** 32 - 1, 65535, -32768, -(2 ** 31)), 2 ** 32 + 65533 - 32768 - 2 ** 31); same(fast.u(2n ** 64n - 1n, 0, 0, 0, 0), 2n ** 64n - 1n); same(fast.nothing(), undefined);
same(fast.total(big(200000)), 19999900000); same(fast.deep(1000), 1000); same(fast.words('a b a'), 2); same(other.add(1, 2), 1002); same(other.total([1, 2n]), 6); same(fast.home(), null);
fails('TypeError', 'add: a: a whole number', fast.add, '1', 1); fails('TypeError', 'null', fast.add, null, 1); fails('RangeError', '1.5 is not a whole', fast.add, 1.5, 1); fails('RangeError', 'is not between', fast.add, 2n ** 63n, 1); fails('RangeError', 'BigInt', fast.add, 2 ** 53, 1);
fails('RangeError', '', fast.need, 256); fails('RangeError', '', fast.need, NaN); fails('TypeError', '', fast.slug, 5); fails('TypeError', 'half of a character', fast.slug, '\ud800'); fails('TypeError', '', fast.yes, true, 1); fails('TypeError', 'mean: xs', fast.mean, 'abc'); fails('TypeError', 'mean: xs[1]', fast.mean, [1, '2']);
fails('TypeError', 'writes into', fast.scale, [1], 2); fails('TypeError', '', fast.scale, new Float64Array(1), 2); fails('RangeError', 'at: xs[0]', fast.at, [2 ** 31], 0); fails('TypeError', '', fast.mean, {}); fails('TypeError', '', fast.mean, { length: 3 });
for (let i = 0; i < 300; i++) {
  same(fails(E, '', fast.add, 2n ** 62n, 2n ** 62n), 'fast.fang:14:49: integer overflow'); fails(E, 'index 7 out of bounds (len 3)', fast.at, [1, 2, 3], 7); fails(E, 'precondition', fast.need, 1); same(fails(E, '', fast.stop, 'no ö'), 'panic: no ö'); same(fails(E, '', fast.leave, 3), 'the library called exit(3)');
  fails(E, 'out of bounds', fast.all_in, big(500), 2); same(fast.add(1, 2), 3);
}
for (let i = 0; i < 30; i++) { fails(E, 'stack overflow', fast.deep, 1e9); same(fast.deep(1000), 1000); } fails(E, 'out of memory', fast.eat, 5000); same(fast.eat(1), 1 << 20);
const b = new BigInt64Array([1n]); fails(E, '', fast.spoil, b); same(b[0], 1n);                       // a copy, which does not come back after a mistake
const said = [], log = console.log; console.log = x => said.push(x); fast.say('a', false); fails(E, 'after that', fast.say, 'ö', true); console.log = log; same(said, ['say a', 'say ö']);
const sly = [1, 2]; Object.defineProperty(sly, 1, { get: () => fast.add(1, 1) }); fails(E, 'while it was still being given', fast.mean, sly); same(fast.mean([4]), 4);
const before = process.memoryUsage().rss; for (let i = 0; i < 1e6; i++) { fast.add(i, 1); if (i % 4 == 0) fast.slug('Some Words'); if (i % 50 == 0) try { fast.at([1], 5); } catch { } } const more = (process.memoryUsage().rss - before) / 1048576; assert(more < 80, `${more} MB more`);
log('fine');
'''
# calls from six threads with loops that share the work, and mistakes in them, watched by ThreadSanitizer
TS = r'''#include "fast.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
static int64_t xs[100000];
static void *go(void *p) { int64_t k = (int64_t)p, r, n; char *s;
  for (int i = 0; i < 40; i++) {
    assert(!fast_total(xs, 100000, &r) && r == 4999950000ll);
    assert(fast_all_in(xs, 100000, 2, &r) == FAST_FAILED && strstr(fast_error(), "out of bounds"));
    assert(!fast_heavy(200, -1, &r)); assert(!fast_slug("A b", 3, &s, &n) && n == 3); fast_free(s);
    assert(!fast_add(k, i, &r) && r == k + i); assert(fast_stop("x", 1) == FAST_FAILED && !strcmp(fast_error(), "panic: x"));
  } return 0; }
int main(void) { for (int i = 0; i < 100000; i++) xs[i] = i; pthread_t t[6]; for (int64_t i = 0; i < 6; i++) pthread_create(&t[i], 0, go, (void *)i); for (int i = 0; i < 6; i++) pthread_join(t[i], 0); puts("fine"); }
'''
# (without -mcpu=native: clang fails on the scalable vectors of some ARM processors when it looks for races)
def races():
    write("ok.c", "int main(void) { return 0; }"); write("cc-tsan", '#!/bin/bash\na=(); for x; do [ "$x" = -s ] || [ "$x" = -mcpu=native ] || a+=("$x"); done\nexec clang "${a[@]}" -fsanitize=thread -g -Wl,-z,undefs\n'); os.chmod(f"{tmp}/cc-tsan", 0o755); os.mkdir(f"{tmp}/ts"); write("ts/ts.c", TS)
    if run("clang", "-fsanitize=thread", "ok.c", "-o", "ok").returncode or run(f"{tmp}/ok").returncode: print("library_test: clang has no ThreadSanitizer here, so not looked for races"); return
    b = run(fang, "build", "--lib", "fast.fang", "-o", "ts/fast", env={**os.environ, "FANG_CC": f"{tmp}/cc-tsan"}); check("build for races", b.returncode == 0, b.stdout + b.stderr)
    if b.returncode: return
    b = run("clang", "-fsanitize=thread", "-g", "-UNDEBUG", "ts.c", "-o", "ts", "-L.", "-lfast", "-pthread", f"-Wl,-rpath,{tmp}/ts", cwd=f"{tmp}/ts"); check("host for races", b.returncode == 0, b.stdout + b.stderr)
    if b.returncode: return
    r = run(f"{tmp}/ts/ts"); check("races", r.returncode == 0 and "ThreadSanitizer" not in r.stderr, r.stderr[:2500])
def native():
    with cf.ThreadPoolExecutor(2) as ex: made = list(ex.map(lambda x: build(f"{x}.fang", x), ["fast", "other"]))
    for r in made: check("build", r.returncode == 0, r.stdout + r.stderr)
    if any(r.returncode for r in made): return
    jobs = [lambda a=a: one_py(a) for a in PY.items()] + [lambda a=a: one_c(a) for a in [("host.c", C, ["-std=gnu99"], False), ("host.cpp", CPP, [], True)]] + [permissions] + ([races] if sys.platform == "linux" and shutil.which("clang") else [])
    with cf.ThreadPoolExecutor(4) as ex: [f.result() for f in [ex.submit(j) for j in jobs]]
def wasm():
    if not shutil.which("node") or not shutil.which("zig"):
        print("library_test: without node and zig, so not tested for WebAssembly"); return
    os.mkdir(f"{tmp}/web"); write("web/package.json", '{"type": "module"}'); write("web/t.js", JS)
    for x in ("fast", "other"):
        r = build(f"{x}.fang", f"web/{x}", "--target", "wasm"); check("build for wasm", r.returncode == 0, r.stdout + r.stderr)
        if r.returncode: return
    r = run("node", "t.js", cwd=f"{tmp}/web"); check("JavaScript", r.returncode == 0 and "fine" in r.stdout, r.stdout[-500:] + r.stderr[-2500:])
write("fast.fang", FAST); write("other.fang", OTHER)
with cf.ThreadPoolExecutor(6) as ex:
    parts = ([ex.submit(native)] if only != "wasm" else []) + ([ex.submit(wasm)] if only != "native" else []) + ([ex.submit(lambda: list(map(one_error, enumerate(ERRORS))))] if only != "wasm" else [])
    for p in parts: p.result()
for b in bad: print(b)
print(f"library: {n[0] - len(bad)} passed, {len(bad)} failed")
if not bad: shutil.rmtree(tmp, ignore_errors=True)
sys.exit(bool(bad))
