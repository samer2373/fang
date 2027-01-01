#!/usr/bin/env python3
"""Starts the chat with empty data and talks to it as pages would. usage: test.py FANG"""
import atexit, json, os, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{here}/../../tests")
from ws import WS
fang = os.path.abspath(sys.argv[1]); tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); exe = f"{tmp.name}/chat" + (".exe" if os.name == "nt" else "")
subprocess.run([fang, "test", f"{here}/main.fang"], check=True); subprocess.run([fang, "build", f"{here}/main.fang", "-o", exe], check=True)
def start():
    global app, port
    app = subprocess.Popen([exe], cwd=tmp.name, env={**os.environ, "PORT": "0"}, stdout=subprocess.PIPE, text=True, encoding="utf-8"); port = int(app.stdout.readline().rsplit(":", 1)[1])
atexit.register(lambda: (app.kill(), app.wait()))
def page(): return WS(port, "/live", host=f"127.0.0.1:{port}")
def tell(w, **k): w.send(json.dumps(k))
def hear(w): return {k: v for k, v in json.loads(w.frame()[1]).items() if v is not None}
def want(a, b):
    if a != b: sys.exit(f"FAILED: wanted {b}, got {a}")
start(); want(WS(port, "/live", host=f"page.example:{port}").head.split()[1], b"421"); ann = page(); bob = page()
tell(ann, name=" Ann "); want(hear(ann), {"lines": []}); want(hear(ann), {"here": ["Ann"]}); want(hear(bob), {"here": ["Ann"]})
tell(bob, name="Ann"); want(hear(bob), {"problem": "Somebody here is already called Ann."}); tell(bob, text="ghost"); bob.send("[")
want("problem" in hear(bob), True); tell(bob, name="Bob"); want(hear(bob), {"lines": []}); want(hear(ann), {"here": ["Ann", "Bob"]}); hear(bob)
for i in range(130):
    tell(ann, text=f"line {i} <b>"); a, b = hear(ann)["line"], hear(bob)["line"]; want((a["name"], a["text"], a), ("Ann", f"line {i} <b>", b))
ann.s.close(); want(hear(bob), {"here": ["Bob"]})
app.kill(); app.wait(); start(); eve = page(); tell(eve, name="Eve")
want([x["text"] for x in hear(eve)["lines"]], [f"line {i} <b>" for i in range(30, 130)])
print("all fine")
