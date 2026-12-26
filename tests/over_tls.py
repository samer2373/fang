#!/usr/bin/env python3
"""Runs another test of the web server with every connection encrypted: over_tls.py FANG TEST.py --dev|--release [ALLOW]
The program under test listens with `listen_tls` instead of `listen`; Python's OpenSSL is on the other side."""
import os, re, runpy, socket, ssl, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); fang, test = os.path.abspath(sys.argv[1]), sys.argv[2]
tmp = tempfile.mkdtemp(prefix="fang-over-tls-").replace("\\", "/")
certs = dict(p.split("\n", 1) for p in open(f"{here}/certs.txt").read().split("### ")[1:])
open(f"{tmp}/cert.pem", "w").write(certs["ok-server"])
def changed(t): return t.replace('use "std/http"', 'use "std/https"').replace("listen(0)", f'listen_tls(0, "{tmp}/cert.pem", "{tmp}/cert.pem")')
for f in os.listdir(here):
    if f.startswith(("http", "ws", "power")) and f.endswith((".py", ".fang")): open(f"{tmp}/{f}", "w", encoding="utf-8", newline="").write(changed(open(f"{here}/{f}", encoding="utf-8").read()))
class Sealed(ssl.SSLSocket):
    # only says that nothing more comes, as an ordinary socket does; Python's own stops decrypting too
    def shutdown(self, how): socket.socket.shutdown(self, how)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.load_verify_locations(cadata="".join(re.findall("-----BEGIN CERT.*?END CERTIFICATE-----\n", certs["roots"], re.S))); ctx.sslsocket_class = Sealed
plain = socket.create_connection
def create_connection(*a, **k): return ctx.wrap_socket(plain(*a, **k), server_hostname="localhost")
socket.create_connection = create_connection
sys.path.insert(0, tmp); sys.argv = [test, fang, *sys.argv[3:]]
runpy.run_path(f"{tmp}/{test}", run_name="__main__")
