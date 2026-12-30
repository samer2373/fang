#!/usr/bin/env python3
"""`par for` in the browser: the same output with one thread and with many, and a trap in a thread ends the program.   usage: web_par_test.py FANG CHROME"""
import functools, http.server, os, re, shutil, subprocess, sys, tempfile, threading
fang, chrome = os.path.abspath(sys.argv[1]), sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-webpar-"); bad = done = 0
def ok(what, cond, info=""):
    global bad, done
    done += 1
    if not cond: bad += 1; print("FAILED", what, repr(info)[:900])
def serve(shares):
    class Page(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            if shares: self.send_header("Cross-Origin-Opener-Policy", "same-origin"); self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
            super().end_headers()
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Page, directory=tmp)); threading.Thread(target=s.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{s.server_port}/p.html"
def page(url, args=""):
    r = subprocess.run(["node", f"{here}/web_test.mjs", chrome, url], capture_output=True, text=True, timeout=160, env={**os.environ, "ARGS": args})
    return r.stdout or "the browser: " + r.stderr       # without a word from the page it was not the program that failed
for x in (["build", "--target", "web", f"{here}/web_par.fang", "-o", f"{tmp}/p.html"], ["build", "--release", f"{here}/web_par.fang", "-o", f"{tmp}/p"]):
    r = subprocess.run([fang, *x], capture_output=True, text=True); assert r.returncode == 0, r.stderr
want = subprocess.run([f"{tmp}/p"], capture_output=True, text=True, cwd=tmp).stdout
ok("the program itself", want.count("\n") == 6 and want.endswith("read 2112\nlarge 64000000\nclocks off 0\n"), want)
several = (os.cpu_count() or 1) > 1
for name, url, shares in (("shared", serve(True), True), ("not shared", serve(False), False), ("a file", f"{tmp}/p.html", False)):
    end = f"--- finished{r' with \d+ threads' if shares and several else ''}\n"
    got = page(url); ok(name, got.startswith(want) and re.fullmatch(end, got[len(want):]), got)
    got = page(url, "300"); ok(f"{name}, stopped", got.startswith(want + "fang: trap at ") and "division by zero" in got and "--- stopped with code 101" in got and "not reached" not in got, got)
# natively, what was printed before a thread failed is there as well
for i in range(5):
    r = subprocess.run([f"{tmp}/p", "300"], capture_output=True, text=True, cwd=tmp, env={**os.environ, "FANG_THREADS": "8"}); ok("printed before", r.returncode == 101 and r.stdout == want, r)
shutil.rmtree(tmp, ignore_errors=True); print(f"web threads: {done - bad} passed, {bad} failed"); sys.exit(bad > 0)
