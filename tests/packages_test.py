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
# what a package takes in with `embed` or gives to the C compiler counts as well
put("part/lib.fang", 'const WORDS = embed("words.txt")\nfn words() -> str { return WORDS }\n'); put("part/words.txt", "as given"); commit("part"); run("app", fang, "add", url("part"))
put("app/src/part.fang", 'use "pkg/part"\nfn main() { print(words()) }\n')
check("locked, with a file", run("app", fang, "run", "--locked", "src/part.fang"), 0, "as given")
put("app/vendor/part/words.txt", "changed")
check("locked, other file changed", run("app", fang, "run", "--locked", "src/part.fang"), 1, "words.txt is not what")
put("app/vendor/part/words.txt", "as given"); put("app/vendor/part/stdio.h", "")
check("locked, header added", run("app", fang, "run", "--locked", "src/part.fang"), 1, "stdio.h does not belong")
os.unlink(f"{top}/app/vendor/part/stdio.h")
# a folder `std` of the program is not the library
put("app/std/time.fang", 'use "own"\nfn main() { print(own()) }\n'); put("app/std/own.fang", 'fn own() -> str { return "own std" }\n')
put("app/src/std.fang", 'use "../std/own"\nfn main() { print(own()) }\n')
for at, file in (("app", "std/time.fang"), ("app", "src/std.fang"), ("app/src", "std.fang"), ("app/std", "time.fang")): check(f"own std {at} {file}", run(at, fang, "run", file), 0, "own std")
put("app/vendor/by-hand/lib.fang", "fn hand() -> i64 { return 1 }\n"); put("app/src/hand.fang", 'use "pkg/by-hand"\nfn main() { print(hand()) }\n')
check("by hand", run("app", fang, "run", "src/hand.fang"), 0, "1")
check("locked, by hand", run("app", fang, "run", "--locked", "src/hand.fang"), 1, "is not listed")
put("app/vendor/my-shape/mine.fang", "fn x() {}\n")
check("locked, more files", run("app", fang, "check", "--locked", "src/main.fang"), 1, "does not belong")
check("own changes", run("app", fang, "add", url("my-shape") + "@v1"), 1, "changes of your own")
put("app/vendor/by-hand/lib.fang", 'fn str.trim(self) -> str { return "theirs {self}" }\nfn str.slug(self) -> str { return self.trim() }\n')
put("app/src/hand.fang", 'use "pkg/by-hand"\nfn main() { print("{" a ".trim()}|{" b ".slug()}") }\n')
check("a package changes a method of the library for itself only", run("app", fang, "run", "src/hand.fang"), 0, "a|theirs  b ")
put("app/vendor/by-hand/lib.fang", 'const __KEY = 41\nfn __help(x: i64) -> i64 { return x + __KEY }\nfn i64.__twice(self) -> i64 { return self * 2 }\nfn help(x: i64) -> i64 { return __help(x).__twice() }\n')
for i, (use, want) in enumerate((("help(1)", "84"), ("__KEY", 0), ("[1].map(|x| __help(x))", 0), ("(4).__twice()", 0), ("[4].map(|x: i64| x.__twice())", 0))):
    put("app/src/hand.fang", f'use "pkg/by-hand"\nfn main() {{ print({use}) }}\n')
    check(f"private {i}", run("app", fang, "run", "src/hand.fang"), 0 if want else 1, want or "can only be used in the file that declares it")
put("app/vendor/by-hand/lib.fang", 'struct Acc { name: str, __seen: i64 }\nenum Kind { A, __B }\nfn acc_kind() -> Kind { return .__B }\nfn acc() -> Acc { return Acc{name: "a", __seen: 1} }\n')
for i, (use, want) in enumerate((("W{a: acc()}.a.name", "a"), ("W{n: 1}.n", 0), ("1 as Kind", 0), ("match acc_kind() { Kind.__B => 1, else => 2 }", 0))):
    put("app/src/hand.fang", f'use "pkg/by-hand"\nstruct W {{ a: Acc, n: i64 }}\nfn main() {{ print({use}) }}\n')
    check(f"private {i + 5}", run("app", fang, "run", "src/hand.fang"), 0 if want else 1, want or ("private" if i > 1 else "must be set"))
for p in ("loud", "calm"): put(f"app/vendor/{p}/lib.fang", f'fn str.voice(self) -> str {{ return "{p} {{self}}" }}\nfn {p}(s: str) -> str {{ return s.voice() }}\n')
put("app/src/voice.fang", 'use "pkg/loud"\nuse "pkg/calm"\nfn str.voice(self) -> str { return "own {self}" }\nfn main() { print("{loud("a")} {calm("b")} {"c".voice()}") }\n')
check("the same method in two packages and the program", run("app", fang, "run", "src/voice.fang"), 0, "loud a calm b own c")
put("app/src/voice.fang", 'use "pkg/loud"\nuse "pkg/calm"\nfn main() { print("{loud("a")} {calm("b")}") }\n'); check("the same method in two packages", run("app", fang, "run", "src/voice.fang"), 0, "loud a calm b")
put("app/src/voice.fang", 'use "pkg/loud"\nuse "pkg/calm"\nfn main() { print("c".voice()) }\n'); check("whose method", run("app", fang, "run", "src/voice.fang"), 1, "several packages add one")
put("app/src/voice.fang", 'use "pkg/loud"\nfn main() { print("c".voice()) }\n'); check("the method of the only one", run("app", fang, "run", "src/voice.fang"), 0, "loud c")
put("app/vendor/loud/lib.fang", 'fn loud() -> str = "{[3, 1].sorted()} {[1, 2].sum()}"\n')
put("app/src/voice.fang", 'use "pkg/loud"\nfn List<T>.sorted(self) -> List<T> { return [] }\nfn List<T>.sum(self) -> i64 { return 7 }\nfn main() { print("{loud()} {[1].sorted()} {[1].sum()}") }\n')
check("a method of the program in place of a function", run("app", fang, "run", "src/voice.fang"), 0, "[1, 3] 3 [] 7")
put("app/vendor/loud/lib.fang", 'fn loud() -> i64 = [3, 1].second()\n')
put("app/src/voice.fang", 'use "pkg/loud"\nfn List<T>.second(self) -> T { return self[1] }\nfn main() { print(loud()) }\n')
check("a method that a package does not have", run("app", fang, "run", "src/voice.fang"), 1, "was added elsewhere")
put("near/lib.fang", "fn near() -> i64 { return 1 }\n"); commit("near"); check("a path from here", run("app", fang, "add", "../near"), 0, "near")
put("near/lib.fang", "fn near() -> i64 { return 2 }\n"); commit("near"); check("a path from here, again", run("app", fang, "add", "../near"), 0, "near")
put("app/src/near.fang", 'use "pkg/near"\nfn main() { print("near {near()}") }\n'); check("the new version of it", run("app", fang, "run", "src/near.fang"), 0, "near 2")
check("no such place", run("app", fang, "add", url("nothing")), 1, "cannot get")
check("no such version", run("app", fang, "add", url("colour") + "@v9"), 1, "no version `v9`")
check("bad name", run("app", fang, "add", url("colour"), "../x"), 1, "cannot be a package name")
check("option as address", run("app", fang, "add", "--upload-pack=x", "x"), 1, "cannot start with")
# a project that somebody else made brings its `vendor` along, and git would do what the settings in there say
hit = f"{top}/hit"; cmd = f"{top}/cmd.sh"; put("cmd.sh", f"#!/bin/sh\necho x >> '{hit}'\n"); os.chmod(cmd, 0o755); cmd = cmd.replace("\\", "/")
def fresh(*more):
    global repo
    if os.path.exists(f"{top}/theirs"): rm(f"{top}/theirs")
    put("theirs/main.fang", 'use "pkg/colour"\nfn main() { print(parse("xy").name()) }\n'); run("theirs", fang, "add", url("colour")); repo = f"{top}/theirs/vendor/colour"
def quiet(name):
    global ok, bad
    if os.path.exists(hit): bad += 1; os.unlink(hit); print(f"packages {name}: a program was started")
    else: ok += 1
for key, val in (("core.fsmonitor", cmd), ("core.sshCommand", cmd), ("filter.x.clean", cmd), ("include.path", "../more"), ("remote.origin.uploadpack", cmd), ("url.ext::x.insteadOf", "https://"), ("extensions.worktreeConfig", "true"), ("alias.status", "!" + cmd)):
    fresh(); git = lambda *a: subprocess.run(["git", "-C", repo, *a], env=env, capture_output=True, text=True); git("config", key, val); put("theirs/vendor/colour/.gitattributes", "* filter=x\n")
    check(f"settings {key}, locked", run("theirs", fang, "check", "--locked", "main.fang"), 1, f"sets `{key.lower() if key.count('.') == 1 else key}`" if key != "url.ext::x.insteadOf" else "sets `url.ext::x.insteadof`")
    check(f"settings {key}, add", run("theirs", fang, "add"), 1, "remove that line"); quiet(key)
fresh(); shutil.copy(cmd, f"{repo}/.git/hooks/post-checkout"); os.chmod(f"{repo}/.git/hooks/post-checkout", 0o755); put("colour/more.fang", "fn more() -> i64 { return 1 }\n"); commit("colour", "v2"); check("a hook", run("theirs", fang, "add", url("colour")), 0, "colour"); quiet("a hook")
if os.name != "nt": check("an address that is a command", run("theirs", fang, "add", f"ext::{cmd}", "x"), 1, "not allowed"); quiet("ext::")
fresh(); shutil.move(f"{repo}/.git", f"{top}/away.git"); put("theirs/vendor/colour/.git/x", ""); run("theirs", "git", "init", "-q"); run("theirs", "git", "add", "main.fang"); run("theirs", "git", "commit", "-qm", "x")
check("no repository of its own", run("theirs", fang, "add"), 1, "is not a repository"); rm(f"{top}/away.git")
# `--locked` and contents that are not those of the commit, whatever git believes
import zlib
def git(*a, **k): return subprocess.run(["git", "-C", repo, *a], env=env, capture_output=True, **k).stdout
def forge(kind, name, data):
    p = f"{repo}/.git/objects/{name[:2]}/{name[2:]}"; os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p): os.chmod(p, 0o644); os.unlink(p)
    open(p, "wb").write(zlib.compress(b"%s %d\0" % (kind, len(data)) + data))
put("deep/lib.fang", 'use "sub/a"\nfn deep() -> i64 { return inner() }\n'); put("deep/sub/a.fang", "fn inner() -> i64 { return 1 }\n"); commit("deep"); put("theirs/deep.fang", 'use "pkg/deep"\nfn main() { print("is {deep()}") }\n')
def deep():
    global repo
    fresh(); put("theirs/deep.fang", 'use "pkg/deep"\nfn main() { print("is {deep()}") }\n'); run("theirs", fang, "add", url("deep")); repo = f"{top}/theirs/vendor/deep"
deep(); check("locked, as it should be", run("theirs", fang, "run", "--locked", "deep.fang"), 0, "is 1")
put("theirs/vendor/deep/sub/a.fang", "fn inner() -> i64 { return 666 }\n"); blob = git("hash-object", "-w", "sub/a.fang").decode().strip(); tree = git("rev-parse", "HEAD:sub").decode().strip()
forge(b"tree", tree, b"100644 a.fang\0" + bytes.fromhex(blob)); check("locked, a list of files that is not what it is called", run("theirs", fang, "run", "--locked", "deep.fang"), 1, "tampered with")
deep(); head = git("rev-parse", "HEAD").decode().strip(); put("theirs/vendor/deep/sub/a.fang", "fn inner() -> i64 { return 777 }\n"); git("commit", "-qam", "x"); git("replace", head, git("rev-parse", "HEAD").decode().strip()); git("checkout", "-q", "--detach", head)
check("locked, another commit in its place", run("theirs", fang, "run", "--locked", "deep.fang"), 1, "is not what")
deep(); put("theirs/vendor/deep/in/x.fang", ""); run("theirs/vendor/deep/in", "git", "init", "-q"); run("theirs/vendor/deep/in", "git", "add", "-A"); run("theirs/vendor/deep/in", "git", "commit", "-qm", "x"); check("locked, a repository in it", run("theirs", fang, "run", "--locked", "deep.fang"), 1, "does not belong")
# a branch that is called like the commit which the list names
fresh(); head = git("rev-parse", "HEAD").decode().strip(); run(".", "git", "clone", "-q", "colour", "moved"); put("moved/lib.fang", "fn moved() {}\n"); commit("moved"); run("moved", "git", "update-ref", f"refs/heads/{head}", "HEAD")
put("theirs/fang.pkgs", f"colour {url('moved')} {head}\n"); rm(f"{top}/theirs/vendor"); check("a branch called like a commit", run("theirs", fang, "add"), 0, head[:12]); repo = f"{top}/theirs/vendor/colour"
if git("rev-parse", "HEAD").decode().strip() != head: bad += 1; print("packages: a branch called like the commit was taken for it")
else: ok += 1
if os.name != "nt":
    # links that lead out of the project
    def same(name, file, want):
        global ok, bad
        if open(f"{top}/{file}").read() == want: ok += 1
        else: bad += 1; print(f"packages {name}: {file} was changed")
    fresh(); put("precious", "mine\n"); os.unlink(f"{top}/theirs/fang.pkgs"); os.symlink("../precious", f"{top}/theirs/fang.pkgs"); check("the list is a link", run("theirs", fang, "add", url("colour")), 1, "is a link"); same("the list is a link", "precious", "mine\n")
    fresh(); rm(f"{top}/theirs/vendor"); os.makedirs(f"{top}/outside"); os.symlink("../outside", f"{top}/theirs/vendor"); check("vendor is a link", run("theirs", fang, "add"), 1, "`vendor` is a link")
    if os.listdir(f"{top}/outside"): bad += 1; print("packages: written through `vendor`")
    fresh(); rm(f"{top}/theirs/vendor/colour"); run(".", "git", "clone", "-q", "other", "mine"); os.symlink("../../mine", f"{top}/theirs/vendor/colour"); was = run("mine", "git", "log", "-1", "--format=%H"); check("a package is a link", run("theirs", fang, "add"), 1, "is a link to another folder"); check("a package is a link, the other end", run("mine", "git", "log", "-1", "--format=%H"), 0, was[1].strip())
    # what a package embeds is its own
    put("secret", "hunter2"); fresh(); rm(f"{top}/theirs/vendor/colour"); put("theirs/vendor/colour/w.txt", "words"); os.symlink("../../../secret", f"{top}/theirs/vendor/colour/l.txt"); os.symlink("../../..", f"{top}/theirs/vendor/colour/up"); os.symlink("w.txt", f"{top}/theirs/vendor/colour/in.txt")
    put("theirs/e.fang", 'use "pkg/colour"\nfn main() { print(w()) }\n')
    for file, fine in (("w.txt", 1), ("in.txt", 1), ("l.txt", 0), ("up/secret", 0), ("../../../secret", 0), ("../../main.fang", 0)):
        put("theirs/vendor/colour/lib.fang", f'fn w() -> str {{ return embed("{file}") }}\n'); check(f"a package embeds {file}", run("theirs", fang, "run", "e.fang"), 0 if fine else 1, "words" if fine else "is not in the package")
# what a package may touch is said before anything of it is built, and what an update adds
os.makedirs(f"{top}/asks"); put("gains/lib.fang", "// read_file is only mentioned here\nfn g(x: i64) -> i64 { return [x, 2].sorted()[0] }\n"); commit("gains"); r = run("asks", fang, "add", url("gains")); check("touches nothing", r, 0, "it only computes")
put("gains/lib.fang", 'use "std/fetch"\nfn g<T>(x: T) -> str { return match fetch("http://127.0.0.1:1/{x}") { .Ok(r) => r.body, .Err(e) => e } }\n'); commit("gains"); check("gains the network", run("asks", fang, "add", url("gains")), 0, "new: it may now connect to other computers (`fetch` in lib.fang)")
put("gains/lib.fang", 'fn g() -> str { return "//{read_file("x") ?? ""}" }\nfn h<T>(x: T) { let f = run_process }\n'); put("gains/c.fang", 'extern "c" {\n    fn getpid() -> i32\n}\n'); commit("gains"); check("gains files, programs and C", run("asks", fang, "add", url("gains")), 0, "new: it may now read files", "new: it may now run other programs", "new: it may now run C code")
check("no news", run("asks", fang, "add"), 0, "    it may read files"); r = run("asks", fang, "add"); check("no news, again", (0 if "new:" not in r[1] else 1, r[1]), 0)
put("gains/lib.fang", 'fn g() { print("x }\n'); commit("gains"); check("cannot be told", run("asks", fang, "add", url("gains")), 0, "there may be more")
# never less than `fang audit` says of the same source
import json
SAYS = {"read": "read files", "write": "write or delete", "run": "run other programs", "net": "accept network", "connect": "connect to other", "window": "show a window", "c": "run C code", "embed": "put files of its own", "env": "environment variables", "args": "the command line", "stdin": "standard input"}
here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(f"{top}/both")
for e in ("chat", "notes", "postgres", "search", "sheet", "sql", "stock", "tasks", "voxel"):
    shutil.copytree(f"{here}/../examples/{e}", f"{top}/ex/{e}"); main = open(f"{top}/ex/{e}/main.fang", encoding="utf-8").read(); commit(f"ex/{e}")
    a = subprocess.run([fang, "audit", "--json", f"{top}/ex/{e}/main.fang"], env=env, capture_output=True, text=True, encoding="utf-8"); need = {json.loads(l)["power"] for l in a.stdout.splitlines()}
    check(f"touches of {e}", run("both", fang, "add", url(f"ex/{e}")), 0, *[SAYS[p] for p in need]); rm(f"{top}/both"); os.makedirs(f"{top}/both")
rm(top); print(f"packages: {ok} passed, {bad} failed"); sys.exit(1 if bad else 0)
