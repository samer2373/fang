#!/usr/bin/env python3
"""Starts an empty PostgreSQL of its own and runs main.fang against it. usage: [PGBIN=folder] test.py FANG"""
import glob, os, shutil, socket, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); fang = os.path.abspath(sys.argv[1])
found = [os.environ.get("PGBIN", ""), *sorted(glob.glob("/usr/lib/postgresql/*/bin"), reverse=True), os.path.dirname(shutil.which("initdb") or "")]
pg = next((d for d in found if d and os.path.exists(f"{d}/initdb")), None)
if not pg: print("skipped: PostgreSQL is not installed"); sys.exit()
if os.name != "nt" and os.geteuid() == 0: print("skipped: PostgreSQL does not run as root"); sys.exit()
with socket.create_server(("127.0.0.1", 0)) as s: port = s.getsockname()[1]
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    open(f"{t}/pw", "w").write("gehe:m%1\n"); env = {**os.environ, "LC_ALL": "C.UTF-8"}
    def pgdo(*a): subprocess.run(a, check=True, stdout=subprocess.DEVNULL, env=env)
    pgdo(f"{pg}/initdb", "-D", f"{t}/db", "-U", "ann", f"--pwfile={t}/pw", "-A", "scram-sha-256", *(["-L", os.environ["PGSHARE"]] if "PGSHARE" in os.environ else []))
    certs = dict(p.split("\n", 1) for p in open(f"{here}/../../tests/certs.txt").read().split("### ")[1:])
    for name, text in (("cert", certs["ok-server"]), ("roots", certs["roots"])): open(f"{t}/{name}", "w").write(text); os.chmod(f"{t}/{name}", 0o600)
    pgdo(f"{pg}/pg_ctl", "-D", f"{t}/db", "-o", f"-c ssl=on -c ssl_cert_file={t}/cert -c ssl_key_file={t}/cert -p {port} -c unix_socket_directories='' -c listen_addresses=127.0.0.1", "-l", f"{t}/log", "-w", "start")
    try:
        def go(mode, user, base="postgres", **more):
            r = subprocess.run([fang, "run", mode, f"{here}/main.fang", f"postgres://{user}@localhost:{port}/{base}"], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, **more}); return r.stdout + r.stderr
        for mode, base, more in (("--dev", "postgres", {}), ("--release", "postgres", {}), ("--dev", "postgres?sslmode=require", {"SSL_CERT_FILE": f"{t}/roots"}), ("--release", "postgres?sslmode=require", {"SSL_CERT_FILE": f"{t}/roots"})):
            o = go(mode, "ann:gehe%3Am%251", base, **more)
            for want in ("""User{id: 2, name: Bob "x" ✓, age: 110, score: 0.5, tags: [a, b c]}\nUser{id: 3, name: '; drop table users; --, age: 230,""", "User{id: 4, name: Eve, age: none, score: 10000000000.0, tags: []}\n[name, age, count] [[Eve, none, 4], ",
                         '\n4\nsyntax error at or near "selec" (42601)\nduplicate key value', "(23505)\ndivision by zero (22012)\nErr(changed my mind) Err(one of the commands failed, so none of them counts) 1 [[3]]\n"):
                if want not in o: sys.exit(f"FAILED {mode}: wanted {want}\n{o}")
        for user, base, want in (("ann:wrong", "postgres", "password authentication failed"), ("ann:gehe%3Am%251", "nix", 'database "nix" does not exist'), ("nobody:x", "postgres", "password authentication failed"),
                                 ("ann:gehe%3Am%251", "postgres?sslmode=require", "not issued by an authority this computer trusts")):
            o = go("--dev", user, base)
            if want not in o: sys.exit(f"FAILED: wanted {want}\n{o}")
    finally: pgdo(f"{pg}/pg_ctl", "-D", f"{t}/db", "-m", "immediate", "stop")
print("all fine")
