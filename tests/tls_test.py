#!/usr/bin/env python3
"""Encrypted connections to Python's OpenSSL, also with somebody in between who changes them. usage: tls_test.py FANG --dev|--release [ALLOW]"""
import concurrent.futures as cf, os, random, socket, ssl, subprocess, sys, tempfile, threading
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-tls-")
exe = f"{tmp}/client" + (".exe" if os.name == "nt" else ""); env = {**os.environ, "SSL_CERT_FILE": f"{tmp}/roots"}; done = 0
subprocess.run([fang, "build", mode, "--quiet", *(["--allow", sys.argv[3]] if len(sys.argv) > 3 else []), f"{here}/tls_client.fang", "-o", exe], check=True)
parts = dict(p.split("\n", 1) for p in open(f"{here}/certs.txt").read().split("### ")[1:])
for k, v in parts.items(): open(f"{tmp}/{k}", "w").write(v)
body = random.Random(3).randbytes(100000); want = f"HTTP/1.1 200 OK {len(body)} {sum(body)}"
def server(name):
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(f"{tmp}/{name}"); s = socket.create_server(("127.0.0.1", 0))
    if name.startswith("old"): c.maximum_version = ssl.TLSVersion.TLSv1_2
    def one(k):
        try:
            k.settimeout(10)
            if k.recv(9, socket.MSG_PEEK) == b"encrypt, ": k.recv(16); k.sendall(b"yes\n")
            t = c.wrap_socket(k, server_side=True); t.recv(9999); t.sendall(b"HTTP/1.1 200 OK\r\n"); t.sendall(body); t.unwrap(); t.close()
        except OSError: k.close()
    def go():
        while True: threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()
    threading.Thread(target=go, daemon=True).start(); return s.getsockname()[1]
def client(port, *how):
    r = subprocess.run([exe, str(port), *how], capture_output=True, text=True, env=env, timeout=60)
    if r.returncode or r.stderr: print("FAILED", r); os._exit(1)
    return r.stdout.strip()
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info, flush=True); os._exit(1)
    done += 1
for old, new in (("old", "ok-p256-p384-inter"), ("old-rsa", "ok-rsa4-rsa3")): parts[old] = parts[new]; open(f"{tmp}/{old}", "w").write(parts[new])
ports = {k: server(k) for k in parts if k[:3] in ("ok-", "bad", "old")}; ex = cf.ThreadPoolExecutor(6)
for name, out in zip(ports, ex.map(client, ports.values())):
    ok(name, out == want if name.startswith("o") else out.startswith("ERR localhost: the certificate"), out)
ok("after a beginning in the open", client(ports["ok-server"], "start") == want)
# somebody in between
rnd = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 11)
def between(real):
    how = rnd.choice(("flip", "cut", "drop", "insert")); at = rnd.randrange(3000 if rnd.random() < .5 else 100000); bit = 1 << rnd.randrange(8); some = rnd.randbytes(rnd.randint(1, 40))
    f = socket.create_server(("127.0.0.1", 0))
    def pipe(a, b, change):
        n = 0; a.settimeout(1)
        try:
            while d := a.recv(65536):
                i = at - n; n += len(d)
                if change and 0 <= i < len(d):
                    if how == "cut": b.sendall(d[:i]); break
                    d = d[:i] + (bytes([d[i] ^ bit]) + d[i + 1:] if how == "flip" else d[i + len(some):] if how == "drop" else some + d[i:])
                b.sendall(d)
        except OSError: pass
        for x in (a, b):
            try: x.shutdown(2)
            except OSError: pass
    def go():
        k = f.accept()[0]; r = socket.create_connection(("127.0.0.1", real)); threading.Thread(target=pipe, args=(k, r, False), daemon=True).start(); pipe(r, k, True)
    threading.Thread(target=go, daemon=True).start(); return f"{how} at {at}", client(f.getsockname()[1])
for plan, out in ex.map(between, [ports["ok-rsa-p256-inter"], ports["old"]] * (60 if os.name != "nt" else 10)): ok("changed on the way", out.startswith("ERR ") or not out.endswith(tuple("0123456789")), (plan, out))
print(f"{done} checks passed", flush=True); os._exit(0)
