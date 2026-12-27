#!/usr/bin/env python3
"""Packages: get, pin, restore, dependencies, and names that several packages define.   usage: packages_test.py FANG"""
import os, subprocess, sys, tempfile, shutil
fang = os.path.abspath(sys.argv[1]); top = tempfile.mkdtemp(prefix="fang-pkg-"); ok = bad = 0
open(f"{top}/gitconfig", "w").write("[core]\n\tautocrlf = true\n")
env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com", GIT_CONFIG_GLOBAL=f"{top}/gitconfig")   # line ends changed on the way out, as git does on Windows
def run(cwd, *a):
    r = subprocess.run(a, cwd=f"{top}/{cwd}", env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)   # zig builds its C library before the first use of a mode
    return r.returncode, r.stdout + r.stderr
def check(name, got, rc, *want):
    global ok, bad
    if got[0] == rc and all(w in got[1] for w in want): ok += 1
    else: bad += 1; print(f"packages {name}: exit {got[0]}, wanted {rc} and {want}\n{got[1]}")
def put(path, text):
    os.makedirs(os.path.dirname(f"{top}/{path}"), exist_ok=True); open(f"{top}/{path}", "w", encoding="utf-8", newline="\n").write(text)
def commit(d, tag=None):
    if not os.path.exists(f"{top}/{d}/.git"): run(d, "git", "init", "-q", "-b", "main")
    run(d, "git", "add", "-A"); run(d, "git", "commit", "-qm", "x")
    if tag: run(d, "git", "tag", tag)
url = lambda n: f"{top}/{n}".replace("\\", "/")
# two packages that both have `parse`, `Item`, `LIMIT` and a private `helper`, and one that uses another
put("colour/lib.fang", '''const LIMIT = 3
struct Item { red: i64 }
enum Kind { Warm, Cold }
fn helper() -> str { return "colour" }
fn parse(s: str) -> Item { return Item{red: s.len + LIMIT} }
fn Item.name(self) -> str { return "{helper()} {self.red}" }
fn kind(i: Item) -> Kind { return if i.red > 4 { .Warm } else { Kind.Cold } }
test "of the package" { assert false }
'''); commit("colour")
put("my-shape/lib.fang", '''use "pkg/colour"
use "area"
const LIMIT = 100
struct Item { w: i64, c: Item__colour }
fn helper() -> str { return "shape" }
fn parse(w: i64) -> Item { return Item{w: min(w, LIMIT), c: parse__colour("abc")} }
fn Item.name(self) -> str { return "{helper()} {area(self.w)} with {self.c.name()}" }
fn twice(f: fn(i64) -> i64, x: i64) -> i64 { 
    let helper = f(x)
    return f(helper)
}
''')
put("my-shape/area.fang", "fn area(w: i64) -> i64 { return w * w + LIMIT - 100 }\n"); put("my-shape/.gitignore", "vendor\n")
os.makedirs(f"{top}/app/src")
check("dependency", run("my-shape", fang, "add", url("colour")), 0, "colour"); commit("my-shape", "v1")
put("app/src/main.fang", 'use "pkg/my-shape"\nfn helper() -> str { return "app" }\nfn main() { print("{helper()}: {parse__my_shape(5).name()}, {twice(|x| x + 1, 1)}") }\ntest "own" { assert true }\n')
check("missing", run("app", fang, "run", "src/main.fang"), 1, "fang add")
check("add", run("app", fang, "add", url("my-shape") + "@v1"), 0, "my-shape", "colour")
want = "app: shape 25 with colour 6, 3"
for m in ("--dev", "--release", "-g"):
    check(f"names {m}", run("app", fang, *(("build", "-g", "src/main.fang", "-o", "x.exe") if m == "-g" else ("run", m, "src/main.fang"))), 0, *([] if m == "-g" else [want]))
check("only own tests", run("app", fang, "test", "src/main.fang"), 0, "own")
put("app/src/two.fang", 'use "pkg/my-shape"\nuse "pkg/colour"\nfn main() { print(parse("x").name()) }\n')
check("which one", run("app", fang, "check", "src/two.fang"), 1, "parse__colour", "parse__my_shape")
put("app/src/three.fang", 'use "pkg/colour"\nfn main() { print("{parse("xy").name()} {kind(parse("")) == .Cold}") }\n')
check("plain names", run("app", fang, "run", "src/three.fang"), 0, "colour 5 true")
put("app/src/four.fang", 'use "pkg/colour"\nfn a() {}\nfn a() {}\nfn main() {}\n')
check("own duplicate", run("app", fang, "check", "src/four.fang"), 1, "already defined")
put("other/lib.fang", "fn kind(x: i64) -> i64 { return x }\nfn parse() {}\nfn sum(s: str) -> str { return \"{s}{twice_(s)} {[1, 2].sum()}\" }\nfn twice_(s: str) -> str { return if s.len > 1 { \"\" } else { sum(\"{s}{s}\") } }\nstruct Map { n: i64 }\nfn map_() -> Map { return Map{n: 1} }\n"); commit("other")
check("other", run("app", fang, "add", url("other")), 0, "other")
put("app/src/five.fang", 'use "pkg/other"\nfn min(a: str) -> str { return "own {a}" }\nfn main() {\n    var m = Map<str, i64>{}\n    m.set("a", 2)\n    print("{sum([1, 2])} {sum__other("a")} {min("x")} {m.get("a")!} {map_()} {Map__other{n: 3}.n}")\n}\n')
check("names of the library", run("app", fang, "run", "src/five.fang"), 0, "3 aaa 3 3 own x 2 Map", "{n: 1} 3")
put("between/lib.fang", 'use "pkg/other"\nfn between() -> i64 { return kind(7) }\n'); commit("between")
check("between", run("app", fang, "add", url("between")), 0, "between")
put("app/src/five.fang", 'use "pkg/colour"\nuse "pkg/between"\nfn main() { print("{parse("x").name()} {between()}") }\n')
check("nearest", run("app", fang, "run", "src/five.fang"), 0, "colour 4 7")
# a newer version is taken only when asked for
put("my-shape/lib.fang", open(f"{top}/my-shape/lib.fang").read() + "fn newer() -> i64 { return 1 }\n"); commit("my-shape")
def rm(p):
    def force(f, q, e): os.chmod(q, 0o700); f(q)
    shutil.rmtree(p, onerror=force)
rm(f"{top}/app/vendor")
check("restore", run("app", fang, "add"), 0, "my-shape")
check("same version", run("app", fang, "run", "src/main.fang"), 0, want)
assert "newer" not in open(f"{top}/app/vendor/my-shape/lib.fang").read()
check("update", run("app", fang, "add", url("my-shape")), 0, "my-shape")
assert "newer" in open(f"{top}/app/vendor/my-shape/lib.fang").read()
check("locked", run("app", fang, "run", "--locked", "src/main.fang"), 0)
main = open(f"{top}/app/vendor/my-shape/lib.fang").read(); put("app/vendor/my-shape/lib.fang", main + "// \n")
run("app/vendor/my-shape", "git", "update-index", "--assume-unchanged", "lib.fang")
check("locked, changed", run("app", fang, "check", "--locked", "src/main.fang"), 1, "is not what the package's version")
put("app/vendor/my-shape/lib.fang", main); run("app/vendor/my-shape", "git", "update-index", "--no-assume-unchanged", "lib.fang")
put("app/vendor/by-hand/lib.fang", "fn hand() -> i64 { return 1 }\n"); put("app/src/hand.fang", 'use "pkg/by-hand"\nfn main() { print(hand()) }\n')
check("by hand", run("app", fang, "run", "src/hand.fang"), 0, "1")
check("locked, by hand", run("app", fang, "run", "--locked", "src/hand.fang"), 1, "is not listed")
put("app/vendor/my-shape/mine.fang", "fn x() {}\n")
check("locked, more files", run("app", fang, "check", "--locked", "src/main.fang"), 1, "does not belong")
check("own changes", run("app", fang, "add", url("my-shape") + "@v1"), 1, "changes of your own")
check("no such place", run("app", fang, "add", url("nothing")), 1, "cannot get")
check("no such version", run("app", fang, "add", url("colour") + "@v9"), 1, "no version `v9`")
check("bad name", run("app", fang, "add", url("colour"), "../x"), 1, "cannot be a package name")
check("option as address", run("app", fang, "add", "--upload-pack=x", "x"), 1, "cannot start with")
rm(top); print(f"packages: {ok} passed, {bad} failed"); sys.exit(1 if bad else 0)
