"""Warm-cache, interleaved wall times. Run from the repository root."""
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
CASES = [
    ("literal", "-F", "namespace"),
    ("folded", "-Fi", "NameSpace"),
    ("regex", "-E", "struct [A-Za-z_][A-Za-z_0-9]*"),
    ("many", "-F", " "),
    ("absent", "-F", "NO_SUCH_SYMBOL_472901"),
]


def main(fang, root="/usr/include", rounds="5"):
    env = dict(os.environ, LC_ALL="C", FANG_THREADS="4")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "search"
        subprocess.run([fang, "build", "--release", HERE / "main.fang", "-o", exe], check=True)
        tools = {"search": [exe, "--hidden", "--no-ignore", "-a"],
                 "grep": ["grep", "-RHa"]}
        if shutil.which("rg"):
            tools["rg"] = ["rg", "--no-config", "-j4", "-La", "--hidden",
                           "--no-ignore", "--no-unicode", "--color=never"]
        print(root, "lines, milliseconds", *tools, flush=True)
        for label, flag, pattern in CASES:
            totals = set()
            times = {name: [] for name in tools}
            for run in range(int(rounds) + 1):
                order = list(tools)
                k = run % len(order)
                for name in order[k:] + order[:k]:
                    flags = [flag] if flag != "-E" or name == "grep" else []
                    cmd = [*tools[name], "-c", *flags, pattern, root]
                    start = time.perf_counter()
                    result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE)
                    elapsed = time.perf_counter() - start
                    if result.returncode != int(label == "absent"):
                        raise RuntimeError((cmd, result.returncode))
                    totals.add(sum(int(row.rsplit(b":", 1)[1])
                                   for row in result.stdout.splitlines()))
                    if run:
                        times[name].append(1000 * elapsed)
            assert len(totals) == 1, (label, totals)
            print(label, totals.pop(), *(round(statistics.median(v), 1) for v in times.values()), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
