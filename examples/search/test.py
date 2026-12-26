"""Independent oracles for both the matcher and command. No pip dependencies."""
import json
import os
from pathlib import Path
import pty
import random
import socket
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
os.environ.update(FANG_THREADS="4", LC_ALL="C")


def run(cmd, data=b"", status=0, cwd=None):
    result = subprocess.run(cmd, input=data, capture_output=True, cwd=cwd, timeout=20)
    assert result.returncode == status, (cmd, result.returncode, result.stderr[:500])
    return result


def differential(probe):
    rng = random.Random(82013)
    pick = rng.choice
    atoms = ["a", "B", "0", "é", "🐈", ".", "[^Bé]", "[a-d0-3]", "[α-ω]",
             r"\w", r"\s", r"\d", r"[\w-]", r"\.", r"\+", "[aZ]", " "]
    quant = ["", "", "", "?", "*", "+", "+?", "??", "*?", "{0,2}",
             "{1,3}?", "{2}", "{2,}", "{0}"]

    def branch(depth):
        def term():
            if depth and rng.random() < .22:
                return "(" + expr(depth - 1) + ")" + pick(quant)
            if rng.random() < .13:
                return pick(["^", "$", r"\b"])
            return pick(atoms) + pick(quant)
        return "".join(term() for _ in range(rng.randint(1, 3)))

    def expr(depth):
        return branch(depth) + ("|" + branch(depth) if rng.random() < .25 else "")

    rows, expected = [], []
    for _ in range(6000):
        pat = expr(1)
        flag = pick(["i", "-"])
        rx = re.compile(pat, re.ASCII | (re.I if flag == "i" else 0))
        for _ in range(8):
            s = "".join(pick("aaaAbBcéβ🐈. 00_+-") for _ in range(rng.randrange(13)))
            rows.append(f"{flag}\t{pat}\t{s}\n")
            m = rx.search(s)
            expected.append(",".join(str(len(s[:k].encode())) for k in m.span()) if m else "-")
    # Exercise loop exits much more often than the broad alphabet does.
    nested_rng = random.Random(41)

    def nested(depth):
        if not depth or nested_rng.random() < .45:
            return nested_rng.choice(["a", "b", ".", "a?", "b?", "a*", "^", "$"])
        body = nested(depth - 1) + nested_rng.choice(["", "|"]) + nested(depth - 1)
        return "(" + body + ")" + nested_rng.choice(["?", "*", "+", "{1,2}", "*?", "+?", ""])

    for _ in range(5000):
        pat = nested(3)
        for s in ["", "a", "b", "aa", "ab", "ba", "bb", "aba", "aaa", "baa", "aab"]:
            m = re.search(pat, s)
            rows.append(f"-\t{pat}\t{s}\n")
            expected.append("%d,%d" % m.span() if m else "-")
    actual = run([probe], "".join(rows).encode()).stdout.decode().splitlines()
    assert len(actual) == len(rows)
    failures = [(r, a, b) for r, a, b in zip(rows, expected, actual) if a != b]
    assert not failures, (len(failures), failures[:10])
    print(len(rows), "Python re first spans")


def ignore(exe, tmp):
    tree = tmp / "fixture"
    tree.mkdir()
    run(["git", "init", "-q"], cwd=tree)
    (tree / ".gitignore").write_text(
        "# comment\n*.tmp\n!keep.tmp\n/build/\nout/\na/**/cache\n"
        "x/*/gen?.[ch]\n**/logs/*.log\nfoo/**\n!foo/save\n"
        "\\!bang\n\\#hash\ntrail   \n[ab]file\n")
    (tree / "a").mkdir()
    (tree / "a/.gitignore").write_text("!local.tmp\n/private\n!keep.log\n")
    paths = [p + name for p in ("", "a/", "a/b/", "x/y/", "foo/", "a/logs/",
                                 "out/", "build/", "a/build/", "a/b/c/", "logs/")
             for name in ("test.tmp", "keep.tmp", "local.tmp", "keep.log", "a.log",
                          "save", "cache", "private", "gen1.h", "gena.c", "gen12.h",
                          "afile", "zfile", "!bang", "#hash", "trail", "main.py")]
    for name in paths:
        path = tree / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text("needle\n")
    ignored = run(["git", "-c", "core.excludesFile=/dev/null", "check-ignore",
                   "--no-index", "--stdin"], "\n".join(paths).encode(), cwd=tree)
    want = set(paths) - set(ignored.stdout.decode().splitlines())
    got = run([exe, "-l", "needle"], cwd=tree).stdout.decode().splitlines()
    assert set(got) == want, set(got) ^ want
    assert got == sorted(got, key=lambda s: s.split("/"))
    print(len(paths), "git check-ignore paths")
    (tree / ".secret").write_text("needle\n")
    (tree / "binary").write_bytes(b"needle\x00\n")
    for opts, name in [(["--hidden", "-g", ".secret"], ".secret"),
                       (["-a", "-g", "binary"], "binary"),
                       (["--no-ignore", "-g", "/build/main.py"], "build/main.py")]:
        assert run([exe, "-l", *opts, "needle"], cwd=tree).stdout == (name + "\n").encode()
    assert len(run([exe, "-ltpy", "needle"], cwd=tree).stdout.splitlines()) == sum(
        p.endswith(".py") for p in want)


def trees(exe):
    count = lines = 0
    for root in ("src", "std", "examples"):
        for opts, pattern in [("-nF", "fn "), ("-in", "return"), ("-wn", "let"),
                              ("-n", r"fn [a-z_]+"), ("-l", "struct"), ("-c", "var"),
                              ("-nv", "a"), ("-n", "^$"), ("-n", "zzNOT" + "FOUND932")]:
            code = int(pattern == "zzNOT" + "FOUND932")
            cmd = [opts, pattern, root]
            got = run([exe, *cmd], status=code, cwd=ROOT).stdout.splitlines()
            if shutil.which("rg"):
                ref = ["rg", "--no-config", "--no-unicode", "--color=never", *cmd]
            else:
                ref = ["grep", "-rIH", *([] if "F" in opts else ["-E"]), *cmd]
            want = run(ref, status=code, cwd=ROOT).stdout.splitlines()
            if ref[0] == "grep" and opts == "-c":
                want = [s for s in want if not s.endswith(b":0")]
            assert sorted(got) == sorted(want), (cmd, len(got), len(want),
                                                  list(set(got) ^ set(want))[:2])
            count += 1
            lines += len(got)
    print(count, ref[0], "comparisons,", lines, "output records")


def cli(exe):
    def stdin(*args, data=b"a\nb\nc\nd\ne\nb\nf\n", status=0):
        return run([exe, *args, "-"], data, status).stdout
    assert stdin("-nC1", "b") == b"1-a\n2:b\n3-c\n--\n5-e\n6:b\n7-f\n"
    assert stdin("-B1", "-A2", "b") == b"a\nb\nc\nd\ne\nb\nf\n"
    assert stdin("-r", "X", "a+?", data=b"aaa\r\n") == b"XXX\n"
    assert stdin("-r", "X", "a+", data=b"aaa\n") == b"X\n"
    assert stdin("--color", "x", data=b"x") == b"\033[1;31mx\033[0m\n"
    assert stdin("-w", "a|ab", data=b"ab\nxa") == b"ab\n"
    assert stdin("z", status=1) == b""
    assert json.loads(stdin("--json", "--replace", "X", "β.", data="aβ🐈".encode())) == {
        "path": "-", "line": 1, "text": "aX", "context": False}
    for bad in ["(", "[", "[z-a]", "*", "a{2,1}", "\\", "(?=a)", "a**", "a{1001}"]:
        assert b"^" in run([exe, bad, "-"], status=2).stderr
    for n in [250000, 500000, 1000000]:
        start = time.perf_counter()
        assert stdin("(a*)*b", data=b"a" * n, status=1) == b""
        elapsed = time.perf_counter() - start
        print(f"(a*)*b {n}: {elapsed*1000:.1f} ms")
        start = time.perf_counter()
        assert stdin("(a*)*[b]", data=b"a" * n, status=1) == b""
        print(f"unfiltered {n}: {(time.perf_counter() - start)*1000:.1f} ms")
    assert stdin("-c", "(a*)*b", data=b"a" * 1000000 + b"b") == b"1\n"


def walk_and_terminal(exe, tmp):
    tree = tmp / "wide"
    tree.mkdir()
    paths = []
    for i in range(150):
        d = tree / f"d{i:03}"
        d.mkdir()
        for j in range(3):
            path = d / f"f{j}"
            path.write_bytes((b"a" * (70000 if i % 10 == j else 10)) + b"hit")
            paths.append(path.relative_to(tree).as_posix())
    (tree / "link").symlink_to(tree / paths[0])
    (tree / "cycle").symlink_to(tree)
    (tree / "broken").symlink_to(tree / "missing")
    os.mkfifo(tree / "fifo")
    os.mkfifo(tree / ".gitignore")
    with socket.socket(socket.AF_UNIX) as sock:
        sock.bind(str(tree / "socket"))
        for opts in (["-l"], ["-c"], ["-n"]):
            out = run([exe, *opts, "hit"], cwd=tree).stdout.decode().splitlines()
            assert [row.split(":")[0] for row in out] == paths
        for entry in ["link", "fifo", "socket", "broken", "cycle"]:
            run([exe, "hit", entry], status=1, cwd=tree)
    master, slave = pty.openpty()
    try:
        for flags in ([], ["--color=never"]):
            subprocess.run([exe, *flags, "x", "-"], input=b"x", stdout=slave,
                           check=True, timeout=5)
            assert (b"\x1b[" in os.read(master, 128)) == (not flags)
    finally:
        os.close(slave)
        os.close(master)
    print("450 sorted files, symlinks, FIFO, socket and terminal color passed")


def main(fang):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for name in ["probe", "main"]:
            run([fang, "build", "--release", HERE / (name + ".fang"), "-o", tmp / name])
        differential(tmp / "probe")
        cli(tmp / "main")
        ignore(tmp / "main", tmp)
        walk_and_terminal(tmp / "main", tmp)
        trees(tmp / "main")


if __name__ == "__main__":
    main(sys.argv[1])
