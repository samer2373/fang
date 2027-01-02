#!/usr/bin/env python3
"""Do the steps of the cryptography depend on a secret? The source looks as if they did not, but clang may make a jump of a mask, so this asks the
optimized program: clang reports every block that runs and every address that is read or written, and for different secrets all must be the same.
usage: steady_test.py FANG   (needs clang; for Linux on x64 and arm64)"""
import base64, os, random, re, shutil, subprocess, sys, tempfile, platform
fang = os.path.abspath(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); bad = []; n = 0
if sys.platform != "linux" or not shutil.which("clang") or not shutil.which("setarch"): print("not here: needs Linux and clang"); sys.exit(0)
SPY = '''
#define NC __attribute__((no_sanitize("coverage"), noinline, used))
static u64 hp, ha, np, na; static int on;
NC void __sanitizer_cov_trace_pc(void) { if (on == 1) { hp = (hp ^ (u64)__builtin_return_address(0)) * 1099511628211ull; np++; } }
#define AT(k) NC void __sanitizer_cov_load##k(void *a) { if (on == 1) { ha = (ha ^ (u64)a) * 1099511628211ull; na++; } } NC void __sanitizer_cov_store##k(void *a) { if (on == 1) { ha = (ha ^ (u64)a) * 1099511628211ull + 1; na++; } }
AT(1) AT(2) AT(4) AT(8) AT(16)
NC static void hx(u64 v) { char c[17]; for (int i = 0; i < 16; i++) c[i] = "0123456789abcdef"[v >> (60 - 4 * i) & 15]; c[16] = ' '; rt_syscall(1, 2, (i64)c, 17, 0, 0, 0); }
NC static void mark(void) { if (++on == 2) { hx(np); hx(hp); hx(na); hx(ha); } }
'''
with tempfile.TemporaryDirectory() as d:
    c = subprocess.run([fang, "emit-c", f"{here}/steady.fang"], capture_output=True, text=True, env={**os.environ, "FANG_INSIDE": "1"}).stdout
    table = re.search(r"\((l\d+)\)\.f1==0ll\)\?0ll:1234567891011ll", c)[1]; c = c.replace("1234567891011ll", f"(i64)({table}.f0.p)")
    me = re.search(r"static i64 (F\d+)\(void\)\{[ {]*return rt_syscall\(39ll", c); c = c.replace(me[0], me[0].replace("return", "mark(); return")); at = re.search(rf"\n[^\n]*\b{me[1]}\(void\)", c).start(); open(f"{d}/p.c", "w").write(c[:at] + SPY + c[at:])
    # Keys of RSA with numbers of every kind, also such that begin with zeros. In the file all are written equally long, so that they lie at the same places.
    def der(kind, b): return bytes([kind]) + (bytes([len(b)]) if len(b) < 128 else b"\x82" + len(b).to_bytes(2, "big")) + b
    def rsa(p, q, *rest):
        n = [p * q, 65537, 1 << 2047, p, q, *rest]; b = base64.encodebytes(der(0x30, der(2, b"\0") + b"".join(der(2, x.to_bytes(257 if i in (0, 2) else 3 if i == 1 else 129, "big")) for i, x in enumerate(n)))).decode()
        return f"-----BEGIN RSA PRIVATE KEY-----\n{b}-----END RSA PRIVATE KEY-----\n".encode()
    top = 1 << 1023; g = random.Random(4); odd = lambda: g.getrandbits(1024) | 3 << 1022 | 1
    keys = [rsa(odd(), odd(), *(g.getrandbits(k) for _ in range(3))) for k in (1020, 1020, 1015, 1008, 900, 8)] + [rsa(top | 2 * top - 1, 3 * top // 2 + 1, 1, top - 1, top // 2), rsa(3 * top // 2 + 1, 2 * top - 1, top - 1, 1, 1)]
    r = random.Random(3); secrets = [b"\x7f" + b"\xff" * 95, b"\1" + bytes(95), bytes(range(1, 97)), b"\x80" * 8 + bytes(80) + b"abcdefgh", r.randbytes(96), r.randbytes(96)]
    for cpu in (["-march=native", "-march=x86-64-v2"] if platform.machine() == "x86_64" else ["-mcpu=native"]):
        # (the same switches as src/main.fang)
        subprocess.run(["clang", "-x", "c", "-O3", "-std=gnu11", "-w", "-fwrapv", "-fno-math-errno", "-fno-trapping-math", "-fno-stack-protector", "-fno-strict-float-cast-overflow", "-fno-strict-aliasing", "-fomit-frame-pointer", "-fno-finite-loops", "-ffp-contract=off", "-mllvm", "-inlinehint-threshold=400", cpu, "-fsanitize-coverage=trace-pc,trace-loads,trace-stores", "-c", f"{d}/p.c", "-o", f"{d}/p.o"], check=True)
        subprocess.run(["clang", "-nostdlib", "-static", f"{d}/p.o", "-o", f"{d}/p"], check=True)
        for op in ("same", "x25519", "p256", "p384", "table", "inverse", "aes", "aes open", "chacha", "chacha open", "hmac", "pbkdf2", "sha384", "rsa"):
            seen = []
            for s in ([bytes(96) + k for k in keys] if op == "rsa" else secrets):
                q = subprocess.run(["setarch", "-R", f"{d}/p", op], input=s, capture_output=True); w = q.stderr.decode().split()
                if q.returncode or len(w) != 4 or int(w[0], 16) < 1: bad.append(f"{op}: {q}"); break
                seen.append(w)
            n += 1
            if len({tuple(w[:2]) for w in seen}) > 1: bad.append(f"{op} {cpu}: which way it goes depends on the secret {seen}")
            elif len({tuple(w[2:]) for w in seen}) > 1: bad.append(f"{op} {cpu}: where it reads or writes depends on the secret {seen}")
if bad: print("\n".join(bad)); sys.exit(1)
print(f"{n} checks passed: the same steps for every secret")
