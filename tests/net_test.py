#!/usr/bin/env python3
"""Connections to a server that behaves well and badly. usage: net_test.py FANG --dev|--release [ALLOW]"""
import os, socket, subprocess, sys, threading, time
os.environ["FANG_INSIDE"] = "1"        # tls.fang, net.fang and regex_probe.fang look inside the library
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; allow = ["--allow", sys.argv[3]] if len(sys.argv) > 3 else []
here = os.path.dirname(os.path.abspath(__file__)); l = socket.create_server(("127.0.0.1", 0)); hold = []
def serve():
    s, _ = l.accept()
    for part in (b"first li", b"ne\r\nup to he", b"re:", b":12", b"345"): s.sendall(part); time.sleep(.05)
    got = b""
    while len(got) < 3000000: got += s.recv(1 << 16)
    s.sendall(got + b"last"); s.close()
    hold.append(l.accept()[0])                    # says nothing
    s, _ = l.accept(); s.sendall(b"y" * 5000); hold.append(s)
    s, _ = l.accept(); s.recv(10); s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\1\0\0\0\0\0\0\0" if os.name != "nt" else b"\1\0\0\0"); s.close()
threading.Thread(target=serve, daemon=True).start()
r = subprocess.run([fang, "run", mode, *allow, f"{here}/net.fang", str(l.getsockname()[1])], capture_output=True, text=True, encoding="utf-8", timeout=100)
want = """first line
up to here
12345
true
true
last []
none []
none [no answer in time] 1
none [what was waited for did not come]
[the other side broke the connection]
127.0.0.1:1: nobody listens there
127.0.0.1: Ok(127.0.0.1)
LOCALHOST: Ok(127.0.0.1)
a b: Err(`a b` is not the name of a computer)
: Err(`` is not the name of a computer)
x..y: Err(`x..y` is not the name of a computer)
http://x: Err(`http://x` is not the name of a computer)
"""
six = """::1: Ok(::1)
::: Ok(::)
2001:DB8:0:0:1:0:0:1: Ok(2001:db8::1:0:0:1)
1:2:3:4:5:6:7:8: Ok(1:2:3:4:5:6:7:8)
::ffff:1.2.3.4: Ok(::ffff:102:304)
1::8:0:0:0: Ok(1::8:0:0:0)
""".splitlines()
rest = r.stdout[len(want):].splitlines()
if r.returncode or not r.stdout.startswith(want) or len(rest) != 16 or rest[2:8] != six or not all("Err(" in x for x in rest[:2] + rest[8:]): print(f"FAILED {r}\n{r.stdout}{r.stderr}"); sys.exit(1)

# servers and calls by IPv6
try: socket.create_server(("::1", 0), family=socket.AF_INET6).close(); v6 = True
except OSError: v6 = False; print("no IPv6 here: not tested")
if v6 and not allow:
    import tempfile
    exe = f"{tempfile.mkdtemp(prefix='fang-net6-')}/net6{'.exe' if os.name == 'nt' else ''}"
    r = subprocess.run([fang, "build", mode, f"{here}/net6.fang", "-o", exe], capture_output=True, text=True, encoding="utf-8")
    if r.returncode: print(r.stdout + r.stderr); sys.exit(1)
    def start(a, *more):
        p = subprocess.Popen([exe, "serve", a, *more], stdout=subprocess.PIPE, text=True); return p, p.stdout.readline().strip()
    a, pa = start("::1"); b, pb = start("::")
    r = subprocess.run([exe, "get", *(f"http://{h}/" for h in (f"[::1]:{pa}", f"127.0.0.1:{pa}", f"[::1]:{pb}", f"127.0.0.1:{pb}", f"localhost:{pb}", "[::1", "[::1]x", "[1.2.3.4]:80", "[]"))], capture_output=True, text=True, timeout=60)
    want = f"host [::1]:{pa} from ::1\n127.0.0.1:{pa}: nobody listens there\nhost [::1]:{pb} from ::1\nhost 127.0.0.1:{pb} from 127.0.0.1\nhost localhost:{pb} from 127.0.0.1\n" + "".join(f"`{x}` is not a server\n" for x in ("[::1", "[::1]x", "[1.2.3.4]:80", "[]"))
    c = subprocess.run([exe, "serve", "::1", pa], capture_output=True, text=True, timeout=20)
    a.kill(); b.kill()
    if r.stdout != want or "already in use" not in c.stdout + c.stderr: print(f"FAILED ipv6 {r}\nwanted {want}\n{c}"); sys.exit(1)
# a network of its own with a name server of its own (Linux, where that is allowed)
inside = ["unshare", "-rmn", sys.executable, f"{here}/names_test.py", fang, mode]
if sys.platform == "linux" and v6 and not allow and subprocess.run(["unshare", "-rmn", "true"], capture_output=True).returncode == 0:
    r = subprocess.run(inside, capture_output=True, text=True, timeout=90)
    if r.returncode: print(f"FAILED names\n{r.stdout}{r.stderr}"); sys.exit(1)
print("all fine")
