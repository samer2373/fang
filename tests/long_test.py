#!/usr/bin/env python3
"""Programs that run for long: does the memory stay the same, are the answers still right?
A web server under constant load from eight clients, some of them rude, and a program that allocates all the time.
usage: long_test.py FANG [MINUTES] (2 without a number; 1.0 was run for hours). Linux."""
import http.client, json, os, random, shutil, socket, subprocess, sys, tempfile, threading, time
fang = os.path.abspath(sys.argv[1]); minutes = float(sys.argv[2]) if len(sys.argv) > 2 else 2
here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(prefix="fang-long-"); bad = []
for p in ("server", "alloc"): subprocess.run([fang, "build", "--release", f"{here}/long/{p}.fang", "-o", f"{tmp}/{p}"], check=True, capture_output=True)
with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
server = subprocess.Popen([f"{tmp}/server", str(port), f"{tmp}/db"], stdout=subprocess.PIPE, stderr=open(f"{tmp}/said", "w"), text=True)
assert server.stdout.readline() == "ready\n"
alloc = subprocess.Popen([f"{tmp}/alloc", str(int(minutes * 60))], stdout=open(f"{tmp}/rounds", "w"), stderr=subprocess.STDOUT)
end = time.time() + minutes * 60; asked = [0] * 8
def family(pid):                                                    # the server runs beside the one that starts it again
    try: return [pid] + [q for c in open(f"/proc/{pid}/task/{pid}/children").read().split() for q in family(int(c))]
    except OSError: return []
def memory(pid):
    n = 0
    for q in family(pid):
        try: n = max(n, next(int(l.split()[1]) for l in open(f"/proc/{q}/status") if l.startswith("VmRSS")) // 1024)
        except (OSError, StopIteration): pass
    return n
def files(pid):
    n = 0
    for q in family(pid):
        try: n = max(n, len(os.listdir(f"/proc/{q}/fd")))
        except OSError: pass
    return n
def client(k):
    r = random.Random(k); c = None
    while time.time() < end and len(bad) < 5:
        try:
            if c is None: c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            i = r.randrange(k, 2000, 8); z = r.random()          # the notes of this client alone
            if z < .002:                                            # hangs up in the middle, or talks nonsense
                with socket.create_connection(("127.0.0.1", port)) as s: s.sendall(r.choice([b"GET / HT", b"\x16\x03\x01\0\xa5", b"POST /note HTTP/1.1\r\nContent-Length: 99\r\n\r\n{"]))
                continue
            if z < .4:
                n = {"id": i, "title": f"note-{i} <{r.randrange(10**9)}>", "tags": ["a", "ü"] * r.randrange(9), "at": r.choice([None, i])}
                c.request("POST", "/note", json.dumps(n)); a = c.getresponse(); b = a.read()
                assert a.status == 200 and json.loads(b) == n, (a.status, b, n)
                c.request("GET", f"/note?id={i}"); a = c.getresponse(); b = a.read(); assert json.loads(b) == n, (b, n)
            elif z < .403: c.request("GET", "/trap?id=7"); a = c.getresponse(); a.read(); assert a.status == 500, a.status; c = None
            elif z < .42: c.request("GET", "/work"); a = c.getresponse(); b = a.read(); assert a.status == 200 and b.endswith(b" true"), b
            else:
                p = r.choice(["/list", "/find", "/zip", "/nowhere"]); c.request("GET", f"{p}?id={i}"); a = c.getresponse(); b = a.read()
                assert a.status == (404 if p == "/nowhere" else 200), a.status
                if p == "/zip": assert int(b) == len(f"line {i}\n") * 200, b
            asked[k] += 1
        except (ConnectionError, http.client.HTTPException, socket.timeout) as e:
            c = None
            if server.poll() is not None: bad.append(f"the server ended: {e}")
            lost.append(repr(e))
        except AssertionError as e: bad.append(f"wrong answer: {e}"); c = None
lost = []; ts = [threading.Thread(target=client, args=(k,)) for k in range(8)]; [t.start() for t in ts]; seen = []
while time.time() < end and any(t.is_alive() for t in ts):
    time.sleep(min(minutes * 60 / 24, 60)); seen.append((memory(server.pid), files(server.pid), memory(alloc.pid)))
    if server.poll() is not None or alloc.poll() not in (None, 0): break
[t.join() for t in ts]; code = alloc.wait(60); server.terminate(); server.wait()
rounds = open(f"{tmp}/rounds").read().strip().split("\n")
if code or not rounds[-1].startswith("done"): bad.append(f"alloc: {code} {rounds[-1]}")
third = max(1, len(seen) // 3)
for i, what in enumerate(("memory of the server", "open files of the server", "memory of the other program")):
    early, late = max(x[i] for x in seen[third:2 * third] or seen), max(x[i] for x in seen[2 * third:-1] or seen)
    if late > early * 1.15 + 8: bad.append(f"{what} grows: {early}, then {late}")
print("MB, files, MB:", *seen[:: max(1, len(seen) // 12)]); print(*bad, sep="\n")
print(f"long: {minutes:g} minutes, {sum(asked)} rounds of requests, {len(lost)} connections lost, {rounds[-1]}, {len(bad)} wrong")
shutil.rmtree(tmp, ignore_errors=True); sys.exit(bool(bad))
