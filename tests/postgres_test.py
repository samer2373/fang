#!/usr/bin/env python3
"""The PostgreSQL client of examples/postgres against servers that lie. usage: postgres_test.py FANG --dev|--release"""
import base64, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-pg-")
exe = f"{tmp}/client" + (".exe" if os.name == "nt" else ""); subprocess.run([fang, "build", mode, "--quiet", f"{here}/postgres_client.fang", "-o", exe], check=True)
def m(kind, body=b""): return kind + struct.pack(">I", len(body) + 4) + body
IN, READY, DONE = m(b"R", bytes(4)), m(b"Z", b"I"), m(b"C", b"SELECT 1\0")
COLUMN = m(b"T", b"\0\1id\0" + bytes(4) + bytes(2) + struct.pack(">IhIh", 20, 8, 0xFFFFFFFF, 0))
ROW = m(b"D", b"\0\1\0\0\0\x08" + b'{"id":7}')
def says(*parts, then=None):
    def go(k):
        k.recv(65536); k.sendall(IN + READY); k.recv(65536); k.sendall(b"".join(parts))
        while then: k.sendall(then); time.sleep(.3)
        k.recv(65536)
    return go
def flood(k):
    k.recv(65536); k.sendall(IN + READY); k.recv(65536)
    while True: k.sendall(m(b"N", bytes(1 << 22)))
def scram(proof, twice=False):
    def go(k):
        k.recv(65536); k.sendall(m(b"R", struct.pack(">I", 10) + b"SCRAM-SHA-256\0\0")); n = re.search(rb"r=(.*)$", k.recv(9999))[1]
        k.sendall(m(b"R", struct.pack(">I", 11) + b"r=" + n + b"X,s=" + base64.b64encode(b"salt1234") + b",i=4096")); k.recv(9999)
        if twice: k.sendall(m(b"R", struct.pack(">I", 11) + b"r=" + n + b"X,s=" + base64.b64encode(b"salt1234") + b",i=4096")); k.recv(9999); return
        k.sendall(proof); k.recv(9999); k.sendall(COLUMN + ROW + DONE + READY); k.recv(9999)
    return go
wrong = m(b"R", struct.pack(">I", 12) + b"v=" + base64.b64encode(bytes(32)))
cases = (("an honest one", says(COLUMN, ROW, DONE, READY), "[One{id: 7}]"), ("no columns", says(m(b"T", b"\0\0"), m(b"D", b"\0\0"), DONE, READY), "no answer"), ("more columns than it sends", says(m(b"T", b"\xff\xff"), DONE, READY), "makes no sense"),
         ("rows too short for their columns", says(m(b"D", b"\xff\xff") * 2000, DONE, READY), "makes no sense"), ("a value longer than its row", says(COLUMN, m(b"D", b"\0\1\x7f\xff\xff\xff"), DONE, READY), "no answer"), ("an empty error", says(m(b"E"), READY), "no answer"),
         ("a length of nothing", says(b"D\0\0\0\0"), "no answer"), ("a length without end", says(b"D\xff\xff\xff\xff"), "no answer"), ("notices for ever", says(then=m(b"N", b"\0")), "no answer in time"), ("large notices for ever", flood, "no answer in time"),
         ("a login asked for twice", scram(b"", True), "makes no sense"), ("bytes in front of the encryption", lambda k: (k.recv(99), k.sendall(b"S" + IN + READY + COLUMN + ROW + DONE + READY), k.recv(99)), "not open", "?sslmode=require"),
         ("no proof", scram(READY), "did not prove"), ("let in without proof", scram(IN + READY), "did not prove"), ("a wrong proof", scram(wrong + IN + READY), "not open"))
def one(case):
    what, f, want, *more = case; s = socket.create_server(("127.0.0.1", 0))
    def serve():
        try: f(s.accept()[0])
        except OSError: pass
    threading.Thread(target=serve, daemon=True).start(); t = time.time()
    r = subprocess.run([exe, f"postgres://u:p@127.0.0.1:{s.getsockname()[1]}/d" + "".join(more)], capture_output=True, text=True, timeout=60, env={**os.environ, "FANG_MEMORY": "100"})
    return what, r.returncode == 0 and not r.stderr and want in r.stdout and time.time() - t < 15, r, time.time() - t
def address(u): r = subprocess.run([exe, u], capture_output=True, text=True, timeout=60); return u, r.returncode == 0 and r.stdout.startswith("not open: "), r, 0
ex = ThreadPoolExecutor(6); n = 0
for what, good, r, t in [*ex.map(one, cases), *ex.map(address, ("postgres://", "postgres://u:p@/d", "postgres://u:p@h:x/d", "postgres://u:p?x@127.0.0.1:1/d", "postgres://u:p@127.0.0.1:1?sslmode=disable", "mysql://x", "postgres://%zz:%@127.0.0.1:1/"))]:
    if not good: print("FAILED", what, r, t); sys.exit(1)
    n += 1
shutil.rmtree(tmp, ignore_errors=True); print(f"{n} checks passed"); sys.stdout.flush(); os._exit(0)
