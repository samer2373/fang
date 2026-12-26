#!/usr/bin/env python3
"""Connections to a server that behaves well and badly. usage: net_test.py FANG --dev|--release [ALLOW]"""
import os, socket, subprocess, sys, threading, time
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
rest = r.stdout[len(want):].splitlines()
if r.returncode or not r.stdout.startswith(want) or len(rest) != 2 or not all("Err(" in x for x in rest): print(f"FAILED {r}\n{r.stdout}{r.stderr}"); sys.exit(1)
print("all fine")
