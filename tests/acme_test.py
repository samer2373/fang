#!/usr/bin/env python3
"""std/acme against Pebble, the test server of Let's Encrypt. PEBBLE and CHALLTESTSRV name the two programs (github.com/letsencrypt/pebble).
usage: acme_test.py FANG --dev|--release"""
import atexit, json, os, re, shutil, socket, ssl, stat, subprocess, sys, tempfile, time, urllib.request
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__))
pebble, dns = (os.environ.get(k) or shutil.which(p) for k, p in (("PEBBLE", "pebble"), ("CHALLTESTSRV", "pebble-challtestsrv")))
if not pebble or not dns: print("skipped: Pebble is not installed"); sys.exit()
tmp = tempfile.mkdtemp(prefix="fang-acme-"); running = []; done = 0
atexit.register(lambda: ([p.kill() for p in running], shutil.rmtree(tmp, ignore_errors=True)))
def ok(what, cond, info=""):
    global done
    if not cond: print(open(f"{tmp}/pebble").read()[-2500:], open(f"{tmp}/said").read()[-1500:]); print("FAILED", what, info, flush=True); sys.exit(1)
    done += 1
def ports(n):       # all held at once, or the same one may come twice
    l = [socket.create_server(("127.0.0.1", 0)) for _ in range(n)]; r = [s.getsockname()[1] for s in l]; [s.close() for s in l]; return r
exe = f"{tmp}/server"; subprocess.run([fang, "build", mode, "--quiet", f"{here}/acme_server.fang", "-o", exe], check=True)
parts = dict(p.split("\n", 1) for p in open(f"{here}/certs.txt").read().split("### ")[1:])
for n in ("ok-server", "roots"): open(f"{tmp}/{n}", "w").write(parts[n])
acme, manage, names, control, web, off = ports(6)
json.dump({"pebble": {"listenAddress": f"127.0.0.1:{acme}", "managementListenAddress": f"127.0.0.1:{manage}", "certificate": f"{tmp}/ok-server", "privateKey": f"{tmp}/ok-server", "httpPort": off, "tlsPort": web, "externalAccountBindingRequired": False}}, open(f"{tmp}/config", "w"))
def bg(a, to, **more): p = subprocess.Popen(a, stdout=open(f"{tmp}/{to}", "a"), stderr=subprocess.STDOUT, env=os.environ | more); running.append(p); return p
bg([dns, "-defaultIPv4", "127.0.0.1", "-defaultIPv6", "", "-http01", "", "-https01", "", "-tlsalpn01", "", "-doh", "", "-dnsserver", f"127.0.0.1:{names}", "-management", f"127.0.0.1:{control}"], "dns")
def authority(**more):
    p = bg([pebble, "-config", f"{tmp}/config", "-strict", "-dnsserver", f"127.0.0.1:{names}"], "pebble", PEBBLE_VA_NOSLEEP="1", **more)
    for _ in range(600):
        try: socket.create_connection(("127.0.0.1", acme)).close(); return p
        except OSError: time.sleep(.05)
def serve(folder, *for_):
    p = bg([exe, str(web), ",".join(for_), f"{tmp}/{folder}"], "said", ACME_DIRECTORY=f"https://localhost:{acme}/dir", SSL_CERT_FILE=f"{tmp}/roots")
    for _ in range(600):
        try: socket.create_connection(("127.0.0.1", web)).close(); return p
        except OSError: time.sleep(.05)
def stop(p): p.terminate(); p.wait(); running.remove(p)
def shown(name):
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
    with c.wrap_socket(socket.create_connection(("127.0.0.1", web), timeout=5), server_hostname=name) as s:
        s.sendall(b"GET / HTTP/1.1\r\nHost: a\r\nConnection: close\r\n\r\n"); out = b""
        while b := s.recv(9999): out += b
        ok("it answers", out.endswith(b"hello"), out); return s.getpeercert(True)
def until(what, f, seconds=20):
    t = time.time()
    while time.time() - t < seconds:
        if x := f(): return x
        time.sleep(.1)
    ok(what, False, f"after {seconds}s")
def text(der): return subprocess.run(["openssl", "x509", "-inform", "DER", "-noout", "-issuer", "-ext", "subjectAltName"], input=der, capture_output=True).stdout.decode()
said = lambda: open(f"{tmp}/said").read()
os.mkdir(f"{tmp}/a"); open(f"{tmp}/a/cert.pem", "w").write("old"); os.chmod(f"{tmp}/a/cert.pem", 0o644)   # must not stay readable for all
ca = authority(PEBBLE_WFE_NONCEREJECT="25"); s = serve("a", "one.example", "two.example")
first = shown("one.example"); ok("its own certificate first", "not trusted yet" in text(first), text(first))
t = time.time(); until("a certificate", lambda: "Pebble" in text(shown("one.example"))); print(f"a certificate after {time.time() - t:.1f}s")
real = shown("two.example"); ok("for both names", "one.example" in text(real) and "two.example" in text(real), text(real))
root = urllib.request.urlopen(f"https://localhost:{manage}/roots/0", context=ssl._create_unverified_context()).read().decode(); c = ssl.create_default_context(cadata=root)
c.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
c.wrap_socket(socket.create_connection(("127.0.0.1", web)), server_hostname="two.example").close(); ok("OpenSSL trusts the whole chain", True)
files = sorted(os.listdir(f"{tmp}/a")); ok("files", files == ["account.pem", "cert.pem"], files); ok("private", all(stat.S_IMODE(os.stat(f"{tmp}/a/{f}").st_mode) == 0o600 for f in files))
# started again it keeps what it has, and asks nobody
stop(s); n = said().count("got a certificate"); s = serve("a", "one.example", "two.example"); time.sleep(2.5); ok("kept", shown("one.example") == real and said().count("got a certificate") == n)
# another name: a new certificate from the same account
stop(s); s = serve("a", "one.example", "three.example"); until("one for the new name", lambda: "three.example" in text(shown("one.example")) and "Pebble" in text(shown("one.example")))
stop(s)
# the authority is away, or says no: the server goes on, and starting it again and again does not ask again and again
stop(ca); s = serve("b", "one.example"); until("it says why", lambda: "no certificate for one.example" in said()); ok("goes on", "not trusted yet" in text(shown("one.example")))
stop(s); n = said().count("no certificate for"); s = serve("b", "one.example"); time.sleep(2.5); ok("waits", said().count("no certificate for") == n and re.search(r"the next is in \d+ seconds", said()), said()); stop(s)
ca = authority(PEBBLE_VA_ALWAYS_VALID="0"); urllib.request.urlopen(f"http://127.0.0.1:{control}/set-default-ipv4", json.dumps({"ip": "127.0.0.2"}).encode())
s = serve("c", "elsewhere.example"); until("not ours", lambda: "no certificate for elsewhere.example: elsewhere.example: " in said()); ok("goes on after a no", shown("x")); print(said().strip().split("\n")[-1]); stop(s)
print(f"{done} checks passed")
