#!/usr/bin/env python3
"""Names, IPv4 and IPv6 in a network of its own: run it as `unshare -rmn python3 tests/names_test.py FANG --dev|--release`."""
import os, socket, struct, subprocess, sys, tempfile, threading, time
fang = os.path.abspath(sys.argv[1]); mode = sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); t = tempfile.mkdtemp(prefix="fang-names-")
def sh(*a): subprocess.run(a, check=True)
sh("ip", "link", "set", "lo", "up")
for a in ("10.7.0.1/32", "10.7.0.2/32"): sh("ip", "addr", "add", a, "dev", "lo")
for a in ("fd07::1/128", "fd07::2/128"): sh("ip", "-6", "addr", "add", a, "dev", "lo", "nodad")
open(f"{t}/hosts", "w").write("127.0.0.1 localhost\n::1 localhost\nfd07::1 both.here\n10.7.0.1 both.here\n")
open(f"{t}/resolv", "w").write("nameserver fd07::1\n")
sh("mount", "--bind", f"{t}/hosts", "/etc/hosts"); sh("mount", "--bind", f"{t}/resolv", os.path.realpath("/etc/resolv.conf"))
exe = f"{t}/net6"; r = subprocess.run([fang, "build", mode, f"{here}/net6.fang", "-o", exe], capture_output=True, text=True)
if r.returncode: print(r.stdout + r.stderr); sys.exit(1)
four, six = (lambda a: socket.inet_aton(a)), (lambda a: socket.inet_pton(socket.AF_INET6, a))
# name -> what is said about A and AAAA: addresses, None for no answer at all, "no" for no such name
Z = {"both": ([four("10.7.0.1")], [six("fd07::1")]), "four": ([four("10.7.0.1")], []), "six": ([], [six("fd07::1")]),
     "mute6": ([four("10.7.0.1")], None), "mute4": (None, [six("fd07::1")]), "none": ("no", "no"), "empty": ([], []),
     "slow6": ([four("10.7.0.1")], [six("fd07::2")]), "away6": ([four("10.7.0.1")], [six("2001:db8::9")]), "shut": ([four("10.7.0.2")], [six("fd07::1")]),
     "many": ([four("10.7.0.2")] * 5 + [four("10.7.0.1")], [])}
def names():
    s = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM); s.bind(("fd07::1", 53))
    while True:
        q, who = s.recvfrom(4096); n = q[13:13 + q[12]].decode().lower(); kind = struct.unpack(">H", q[-4:-2])[0]
        said = Z.get(n, ("no", "no"))[0 if kind == 1 else 1]
        if said is None: continue
        code = 3 if said == "no" else 0; said = [] if said == "no" else said
        s.sendto(q[:2] + struct.pack(">BBHHHH", 0x81, 0x80 | code, 1, len(said), 0, 0) + q[12:] + b"".join(b"\xc0\x0c" + struct.pack(">HHIH", kind, 1, 9, len(a)) + a for a in said), who)
threading.Thread(target=names, daemon=True).start()
def serve(fam, addr, port):
    l = socket.create_server((addr, port), family=fam)
    def run():
        while True: c, _ = l.accept(); c.sendall(addr.encode() + b"\n"); c.close()
    threading.Thread(target=run, daemon=True).start()
serve(socket.AF_INET, "10.7.0.1", 700); serve(socket.AF_INET6, "fd07::1", 700); serve(socket.AF_INET, "10.7.0.1", 701)
# a place that says nothing at all: its queue is full
full = socket.socket(socket.AF_INET6); full.bind(("fd07::2", 700)); full.listen(0); hold = []
for _ in range(4): c = socket.socket(socket.AF_INET6); c.setblocking(False); c.connect_ex(("fd07::2", 700)); hold.append(c)
time.sleep(.2); done = 0
def reach(name, port, want, most, least=0):
    global done
    r = subprocess.run([exe, "reach", name, str(port)], capture_output=True, text=True, timeout=20); said, _, ms = r.stdout.strip().rpartition(" ")
    if want not in said or not least <= int(ms) <= most: print("FAILED", name, port, r); sys.exit(1)
    done += 1
def names_of(want, *a):
    global done
    r = subprocess.run([exe, "names", *a], capture_output=True, text=True, timeout=30)
    if r.stdout.split("\n")[:-1] != want: print("FAILED", a, r); sys.exit(1)
    done += 1
names_of(["Ok([fd07::1, 10.7.0.1])", "Ok([10.7.0.1])", "Ok([fd07::1])", "Err(there is no computer called `none`)", "Err(there is no computer called `empty`)", "Ok([127.0.0.1, ::1])", "Ok([fd07::1, 10.7.0.1])"],
         "both", "four", "six", "none", "empty", "localhost", "both.here")
names_of(["Ok([10.7.0.1])", "Ok([fd07::1])"], "mute6", "mute4")
reach("both", 700, "fd07::1", 200); reach("four", 700, "10.7.0.1", 200); reach("six", 700, "fd07::1", 200); reach("both.here", 700, "fd07::1", 200)
reach("mute6", 700, "10.7.0.1", 400); reach("mute4", 700, "fd07::1", 400)
reach("slow6", 700, "10.7.0.1", 700, 200)      # the first says nothing: the second is tried after a quarter of a second
reach("away6", 700, "10.7.0.1", 200)           # no way there
reach("both", 701, "10.7.0.1", 200)            # nobody listens at the first
reach("many", 700, "10.7.0.1", 200)
reach("shut", 702, "nobody listens there", 200); reach("fd07::2", 700, "[fd07::2]:700: no answer in time", 3500, 2900)
print(f"{done} checks passed")
