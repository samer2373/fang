#!/usr/bin/env python3
"""The code in docs/LANGUAGE.md: every block has to be valid as far as it goes. Blocks are pieces, so names that they do not
declare are allowed; mistakes in the syntax, in the methods of known types and in the types of values are not.
usage: guide.py FANG [-v]"""
import json, os, re, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
text = open(f"{root}/docs/LANGUAGE.md").read(); tmp = tempfile.mkdtemp(prefix="fang-guide-"); bad = n = 0
OPEN = {"unknown-name", "unknown-function", "unknown-type", "cannot-infer", "lambda-type", "file", "unused-result", "unused-value", "missing-value", "try-return", "par-form"}       # what a piece may lack
for m in re.finditer(r"(?ms)^```\n(.*?)^```", text):
    code, line = m[1], text[:m.start()].count("\n") + 2
    if re.match(r"\s*(\$|fang |\./|<|curl |fang: )", code) or "\x00" in code: continue
    n += 1; tops, inner, cur = [], [], None
    for l in code.split("\n"):
        if re.match(r"(fn|struct|enum|const|test|use|extern|export|//)\b|//", l) and cur is None:
            tops.append(l)
            if l.split("//")[0].rstrip().endswith("{") or l.startswith(("fn ", "export fn ")) and "{" not in l and "extern" not in l and " = " not in l: cur = tops
        elif cur is not None:
            cur.append(l)
            if l.startswith("}") or l.startswith("{ ... }"): cur = None
        else: inner.append(l)
    tops = [l.replace("{ ... }", '{ panic("") }') for l in tops]
    src = "\n".join(tops) + "\nfn guide_piece() -> ?i64 {\n" + "\n".join(inner).replace("{ ... }", "{ }").replace("= ...", "= 0") + "\nreturn none\n}\n"
    if "fn main" not in src: src += "fn main() {}\n"
    p = f"{tmp}/g{line}.fang"; open(p, "w").write(src)
    q = subprocess.run([fang, "check", p, "--json"], capture_output=True, text=True)
    errs = [json.loads(x) for x in (q.stdout + q.stderr).split("\n") if x.startswith("{")]
    wrong = [e for e in errs if e["code"] not in OPEN]
    if wrong or q.returncode not in (0, 1):
        bad += 1; print(f"docs/LANGUAGE.md:{line}")
        for e in wrong[:6]:
            k = int(e["at"].rsplit(":", 2)[1]) if e["at"].count(":") >= 2 else 1
            print(f"    {e['code']}: {e['message']}\n        {src.split(chr(10))[k - 1].strip()[:150]}")
print(f"guide: {n} blocks, {bad} with mistakes"); sys.exit(bool(bad))
