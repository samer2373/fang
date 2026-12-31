#!/usr/bin/env python3
"""Peak memory and processor time (user and system) of eight ordinary programs in Fang and Rust. Best of ROUNDS interleaved runs;
the outputs are compared. Linux. usage: run.py [ROUNDS]"""
import json, os, random, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); fang = os.path.join(here, "..", "..", "fang")
names = "logs csv text index sortrec graph longlive lru".split(); langs = ["fang", "rust"]
rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 5
tmp = tempfile.TemporaryDirectory(prefix="fang-memory-"); d = tmp.name
random.seed(7); pick = random.random
W = ["".join(random.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(random.randint(3, 11))) for _ in range(40000)]
with open(d + "/log.txt", "w") as f:
    for i in range(400000):
        ip = f"10.{random.randint(0, 3)}.{random.randint(0, 255)}.{random.randint(0, 60)}"
        f.write(f"{ip} - - [31/Dec/2026:10:{i // 60 % 60:02}:{i % 60:02}] \"GET /{W[int(pick() ** 3 * 5000)]}/{random.randint(1, 40)} HTTP/1.1\" {random.choice([200, 200, 200, 304, 404, 500])} {random.randint(100, 90000)}\n")
with open(d + "/items.csv", "w") as f:
    f.write("id,name,city,price,qty\n")
    for i in range(200000):
        f.write(f"{i},{random.choice(W)} {random.choice(W)},{W[random.randint(0, 300)]},{random.randint(1, 99999) / 100},{random.randint(0, 500)}\n")
with open(d + "/words.txt", "w") as f:
    for i in range(100000): f.write(" ".join(W[int(pick() ** 2 * 40000)] for _ in range(12)) + "\n")
for x in names:
    subprocess.run([fang, "build", "--release", f"{here}/fang/{x}.fang", "-o", f"{d}/fang-{x}"], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["rustc", "--edition", "2024", "-C", "opt-level=3", "-C", "target-cpu=native", "-C", "lto=fat", "-C", "codegen-units=1", "-C", "panic=abort",
                    "-A", "warnings", f"{here}/rust/{x}.rs", "-o", f"{d}/rust-{x}"], check=True)
# a small process in between: the peak of a child begins with that of the process that started it
CHILD = "import resource, subprocess, sys, json\nr = subprocess.run(sys.argv[1], capture_output=True, text=True, check=True)\nu = resource.getrusage(resource.RUSAGE_CHILDREN)\nprint(json.dumps([r.stdout, u.ru_maxrss / 1024, u.ru_utime + u.ru_stime]))"
print(f"{'':9}{'fang MB':>9}{'rust MB':>9}{'fang s':>9}{'rust s':>9}")
res = {}
for x in names:
    best = {}; outs = set()
    for _ in range(rounds):
        for l in langs:
            r = json.loads(subprocess.run(["/usr/bin/python3", "-S", "-c", CHILD, f"{d}/{l}-{x}"], cwd=d, capture_output=True, text=True, check=True).stdout)
            outs.add(r[0]); best[l] = [min(a, b) for a, b in zip(best.get(l, r[1:]), r[1:])]
    res[x] = {l: {"mb": round(best[l][0], 1), "s": round(best[l][1], 3)} for l in langs}
    print(f"{x:9}" + "".join(f"{best[l][0]:9.1f}" for l in langs) + "".join(f"{best[l][1]:9.3f}" for l in langs) + ("" if len(outs) == 1 else "   outputs differ"), flush=True)
json.dump(res, open(f"{here}/results.json", "w"), indent=1)
