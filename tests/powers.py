# Does `--allow` know every function of the library that gets out of the program? Follows the calls in std/ from each public function to
# the system calls that touch files, networks or other programs; whoever gets there without passing a name in POWERS (src/hunt.fang) is a gap.
import glob, os, re, sys
top = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
known = {x.split(":")[0] for x in re.search(r'const POWERS = "([^"]*)"', open(f"{top}/src/hunt.fang", encoding="utf-8").read())[1].split()}
OUT = {2: "open", 257: "open", 41: "socket", 42: "connect", 44: "send", 49: "bind", 50: "listen", 59: "start", 83: "make a folder", 84: "remove a folder", 82: "rename", 87: "remove", 88: "link", 86: "link", 89: "look at a link", 4: "look at a file", 6: "look at a file", 90: "change rights", 76: "cut", 217: "list"}
# these open only what belongs to the system or to the program itself
FINE = {"start": "a copy of the program itself", "at_once": "the same", "local_zone": "the clocks of this computer", "zone": "the same", "start_tls": "the certificates that the system trusts, for a connection that is there", "connect_tls": "the same"}
fn, short = {}, {}
for f in sorted(glob.glob(f"{top}/std/*.fang")):
    cur = None
    for l in open(f, encoding="utf-8"):
        m = re.match(r"fn ([A-Za-z_0-9]+(?:<[^>]*>)?(?:\.[A-Za-z_0-9]+)?)", l)
        if m: cur = re.sub("<[^>]*>", "", m[1]); fn[cur] = [os.path.basename(f), ""]
        if cur and not l.startswith(("struct", "const", "enum", "//")): fn[cur][1] += l.split(" // ")[0]
for n in fn: short.setdefault(n.split(".")[-1], []).append(n)
def calls(n):
    for m in re.finditer(r"(\.)?\b([A-Za-z_][A-Za-z_0-9]*)(?:<[^>()]*>)?\(", fn[n][1]):
        for t in short.get(m[2], []):
            if t != n and ("." in t) == bool(m[1]) and ("." not in t or fn[t][0] == fn[n][0]) and not t.startswith("Connection."): yield t      # who has a connection got it from one of those
bad, seen_any = 0, 0
for n in sorted(fn):
    if "." in n or n.startswith("__") or n in known or n in FINE or fn[n][0] == "hunt.fang": continue
    seen, todo = {n}, [(n, [n])]
    while todo:
        x, way = todo.pop(0)
        if x in FINE: continue
        if x in known: seen_any += 1; continue
        for s in re.findall(r"__syscall(?:_c)?\((\d+)", fn[x][1]):
            if int(s) in OUT: print(f"{fn[n][0]}: {n} can {OUT[int(s)]} unnoticed: {' > '.join(way)}"); bad += 1; todo = []; break
        else:
            for y in calls(x):
                if y not in seen: seen.add(y); todo.append((y, way + [y]))
print(f"powers: {len(fn)} functions, {seen_any} ways through what `--allow` knows, {bad} around it"); sys.exit(1 if bad or not seen_any else 0)
