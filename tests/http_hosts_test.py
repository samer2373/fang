#!/usr/bin/env python3
"""`only_hosts`: who asks a local server under a name that is not its own gets nothing, whatever the name looks like; without it
everything is as it was in 1.0. usage: http_hosts_test.py FANG --dev|--release"""
import os, socket, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); done = 0
tmp = tempfile.TemporaryDirectory(prefix="fang-hosts-"); exe = f"{tmp.name}/hosts.exe"
r = subprocess.run([fang, "build", mode, f"{here}/http_hosts.fang", "-o", exe], capture_output=True, text=True)
if r.returncode: print(r.stdout + r.stderr); sys.exit(1)
def ok(what, cond, info=""):
    global done
    if not cond: print("FAILED", what, info); srv.kill(); sys.exit(1)
    done += 1
def start(*names):
    global srv, port
    srv = subprocess.Popen([exe, *names], stdout=subprocess.PIPE, text=True); port = int(srv.stdout.readline().split()[1])
def ask(host, path="/", extra="", version="1.1", body=b""):
    """The number of the answer, and whether the connection goes on as a WebSocket."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall((f"GET {path} HTTP/{version}\r\n" + (f"Host: {host}\r\n" if host is not None else "") + f"{extra}\r\n").encode() + body); out = b""
        while b"\r\n\r\n" not in out and (b := s.recv(65536)): out += b
        return int(out.split()[1]) if out else 0
WS = "Connection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + "A" * 22 + "==\r\n"
HERE = ["localhost", "LocalHost", "localhost.", "app.localhost", "127.0.0.1", "127.1.2.3", "[::1]", "[::ffff:127.0.0.1]", "[0:0:0:0:0:0:0:1]"]
AWAY = ["evil.example", "localhost.evil.example", "evil-localhost", "127.0.0.1.evil.example", "127.evil.example", "0.0.0.0", "10.0.0.1", "1127.0.0.1", "[::]", "[::2]", "[fe80::1]", "[::ffff:10.0.0.1]", "", "[", "[]", ":", "evil.example:80:localhost", "evil.example localhost", "shop.example.org.evil.example", "xshop.example.org", "example.org", "org", "[::1].evil.example", "[127.0.0.1]evil.example", "localhost:x@evil.example", "[::1]:x"]
try:
    start()
    for h in HERE + [a for a in AWAY]: ok("as in 1.0", ask(h) == 200, h)
    ok("a WebSocket as in 1.0", ask("a.example", "/live", WS + "Origin: http://a.example\r\n") == 101); srv.kill(); srv.wait()
    start("")
    for h in HERE:
        for p in ("", f":{port}", ":1"): ok("this computer", ask(h + p) == 200, h + p)
    for h in AWAY + ["shop.example.org"]:
        for p in ("", f":{port}"): ok("another name", ask(h + p) == 421, h + p)
    ok("no name, as old programs ask", ask(None, version="1.0") == 200); ok("old, with a name", ask("evil.example", version="1.0") == 421)
    for t in ("http://evil.example/", "http://localhost/", "evil.example:80"): ok("an address where the path belongs", ask("localhost", t) == 421, t)
    ok("what comes behind it is not read", ask("evil.example", extra="Content-Length: 40\r\n", body=b"GET /again HTTP/1.1\r\nHost: localhost\r\n\r\n") == 421)
    # the page and the name it came by agree, so the look at `Origin` alone lets it in
    for path in ("/live", "/any"): ok("a WebSocket for another name", ask(f"evil.example:{port}", path, WS + f"Origin: http://evil.example:{port}\r\n") == 421, path)
    ok("a WebSocket of our own", ask(f"localhost:{port}", "/live", WS + f"Origin: http://localhost:{port}\r\n") == 101)
    ok("a WebSocket of another site", ask(f"localhost:{port}", "/live", WS + "Origin: http://evil.example\r\n") == 403); srv.kill(); srv.wait()
    start("Shop.Example.org", "https://two.example:8443/x", "")
    for h in HERE + ["shop.example.org", "SHOP.example.org.", "two.example"]: ok("a name that was given", ask(h) == 200 and ask(h + ":8443") == 200, h)
    for h in AWAY: ok("another name", ask(h) == 421, h)
    ok("names anew", ask("two.example", "/again") == 200 and ask("second.example") == 200 and ask("two.example") == 421)
finally: srv.kill(); srv.wait(); srv.stdout.close(); tmp.cleanup()
print(f"{done} checks passed")
