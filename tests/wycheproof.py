#!/usr/bin/env python3
"""The cryptography against Project Wycheproof, thousands of cases made to find mistakes of others. The files are not part of Fang: take
those named below from https://github.com/C2SP/wycheproof (testvectors_v1) into one folder. usage: wycheproof.py FANG FOLDER [--dev|--release]"""
import collections, json, os, subprocess, sys, tempfile
fang, folder = os.path.abspath(sys.argv[1]), sys.argv[2]; mode = sys.argv[3] if len(sys.argv) > 3 else "--release"; here = os.path.dirname(os.path.abspath(__file__)); ask = []; seen = collections.Counter(); skipped = collections.Counter()
def add(name, t, line, want, strict=True): ask.append((name, t, " ".join(line), want, strict)); seen[name] += 1
for f in sorted(os.listdir(folder)):
    if not f.endswith(".json"): continue
    name = f[:-5]; kind = name.split("_")[0]
    for g in json.load(open(f"{folder}/{f}"))["testGroups"]:
        for t in g["tests"]:
            good = t["result"] == "valid"; bad = t["result"] == "invalid"
            if name == "x25519_test": add(name, t, ["x25519", t["private"], t["public"]], "none" if not int(t["shared"], 16) else t["shared"])
            elif kind == "ecdh":
                n = 64 if "256r1" in name else 96; k = t["private"][-n:].rjust(n, "0")
                add(name, t, ["p256" if n == 64 else "p384", k, t["public"]], t["shared"] if good else "none", bad or good and len(t["public"]) == 2 * n + 2)
            elif kind == "hmac": w = t["tag"]; add(name, t, ["hmac", t["key"], t["msg"]], ("", w, good))
            elif kind == "pbkdf2":
                if t["dkLen"] > 32 or t["iterationCount"] > 100000: skipped[name] += 1
                else: add(name, t, ["pbkdf2", t["password"], t["salt"], "%08x" % t["iterationCount"]], ("", t["dk"], good))
            elif kind in ("chacha20", "xchacha20", "aes"):
                if kind == "aes" and g["keySize"] != 128 or g["ivSize"] != (192 if kind == "xchacha20" else 96): skipped[name] += 1; continue
                how = {"chacha20": "chacha", "xchacha20": "xchacha", "aes": "aes"}[kind]; add(name, t, [how, t["key"], t["iv"], t["aad"], t["ct"] + t["tag"]], t["msg"] if good else "none")
                if good and how != "xchacha": add(name, t, [how + "+", t["key"], t["iv"], t["aad"], t["msg"]], t["ct"] + t["tag"])
            elif kind in ("ecdsa", "rsa"):
                if g["sha"] not in ("SHA-256", "SHA-384", "SHA-512"): skipped[name] += 1; continue
                bits = int(g["sha"][4:]); key = g["publicKeyDer"] if "publicKeyDer" in g else g["publicKeyAsn"]
                if kind == "ecdsa": a, b = {256: "0403", 384: "0503", 512: "0603"}[bits], "%04x" % bits
                else: a, b = ("08" if "pss" in name else "0") + {256: "04" if "pss" in name else "401", 384: "05" if "pss" in name else "501", 512: "06" if "pss" in name else "601"}[bits], "0000"
                if "pss" in name and (g["sLen"] * 8 != bits or g["mgfSha"] != g["sha"] or g.get("publicKeyDer", key) != key): skipped[name] += 1; continue
                add(name, t, ["sign", a, b, key, t["msg"], t["sig"]], "01" if good else "none", good or bad)
            else: skipped[name] += 1
with tempfile.TemporaryDirectory() as d:
    subprocess.run([fang, "build", mode, "--quiet", f"{here}/wycheproof.fang", "-o", f"{d}/p"], check=True, env={**os.environ, "FANG_INSIDE": "1"})
    r = subprocess.run([f"{d}/p"], input="\n".join(a[2] for a in ask) + "\n", capture_output=True, text=True); got = r.stdout.split("\n")[:-1]
wrong = 0; lax = collections.Counter()
if r.returncode or len(got) != len(ask): print("FAILED after", len(got), "of", len(ask), ask[min(len(got), len(ask) - 1)][:3], r.stderr[-500:]); sys.exit(1)
for (name, t, line, want, strict), o in zip(ask, got):
    if isinstance(want, tuple): fine = (o[:len(want[1])] == want[1]) == want[2]
    else: fine = o == want
    if not fine and not strict: lax[name, "yes" if o != "none" else "no", t["result"], *t["flags"]] += 1
    elif not fine: wrong += 1; print("WRONG", name, t["tcId"], t["result"], t["flags"], t["comment"], "got", o[:80])
for k, v in lax.items(): print("either would do:", v, *k)
print(f"{len(ask) - wrong} of {len(ask)} right, {sum(seen.values())} cases in {len(seen)} files;", "not for us:", dict(skipped)); sys.exit(wrong > 0)
