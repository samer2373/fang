#!/usr/bin/env python3
"""Tests of `fang lsp`: speaks to it as an editor does. Usage: python3 tests/lsp_test.py [./fang]"""
import json, os, time, pathlib, subprocess, sys, tempfile, threading, queue, urllib.parse
me = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./fang")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
good = bad = 0
def ok(name, cond, extra=""):
    global good, bad
    if cond: good += 1
    else:
        bad += 1
        print("FAIL", name, str(extra)[:600])
class Ed:
    def __init__(s, cwd, env):
        s.p = subprocess.Popen([me, "lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=cwd, env=env)
        s.q = queue.Queue(); s.n = 0; s.marks = {}
        threading.Thread(target=s.read, daemon=True).start()
    def read(s):
        while True:
            n = None
            while True:
                l = s.p.stdout.readline()
                if not l: s.q.put(None); return
                if l == b"\r\n": break
                if l.lower().startswith(b"content-length:"): n = int(l[15:])
            s.q.put(json.loads(s.p.stdout.read(n)))
    def raw(s, m):
        b = json.dumps(m, ensure_ascii=False).encode()
        s.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(b) + b); s.p.stdin.flush()
    def tell(s, method, **p): s.raw({"jsonrpc": "2.0", "method": method, "params": p})
    def ask(s, method, whole=False, **p):
        s.n += 1
        s.raw({"jsonrpc": "2.0", "id": s.n, "method": method, "params": p})
        while True:
            m = s.q.get(timeout=30)
            if m is None: raise Exception("server ended")
            if m.get("method") == "textDocument/publishDiagnostics": s.marks[m["params"]["uri"]] = m["params"]["diagnostics"]
            elif m.get("id") == s.n: return m if whole else m.get("result")
    def until(s, u, cond):
        """Errors come when the server has nothing else to do."""
        end = time.time() + 20
        while not (u in s.marks and cond(s.marks[u])) and time.time() < end:
            try: m = s.q.get(timeout=1)
            except queue.Empty: continue
            if m is None: return None
            if m.get("method") == "textDocument/publishDiagnostics": s.marks[m["params"]["uri"]] = m["params"]["diagnostics"]
        return u in s.marks and cond(s.marks[u])
def put(p, text): open(p, "w", encoding="utf-8", newline="").write(text)
def uri(p): return pathlib.Path(p).as_uri()
def pos(text, mark, off=0, nth=0):
    i = -1
    for _ in range(nth + 1): i = text.index(mark, i + 1)
    i += off
    l = text.count("\n", 0, i)
    return {"line": l, "character": len(text[text.rfind("\n", 0, i) + 1:i].encode("utf-16-le")) // 2}
MAIN = '''use "shape"
use "std/json"

// How often to try.
const TRIES = 3

enum Mood { Happy, Sad }

fn double(n: i64, times: i64) -> i64 { return n * 2 * times }

fn main() {
    let size = "😀 x"; let sq = square(2.0)
    print("{sq.area()}")
    let d = double(4, 1) + double(5, TRIES)
    let m = Mood.Happy
    match m {
        Happy => print("{d} {size}")
        Sad => print("no")
    }
    print(to_json(sq))
}
'''.replace("; ", "\n    ")
SHAPE = '''// A flat thing with sides.
struct Shape { w: f64, h: f64 }
// How much room it takes.
fn Shape.area(self) -> f64 { return self.w * self.h }
fn square(a: f64) -> Shape { return Shape{w: a, h: a} }
'''
with tempfile.TemporaryDirectory() as d:
    d = os.path.realpath(d)
    d = os.path.join(d, "my app"); os.mkdir(d)
    a, b = os.path.join(d, "main.fang"), os.path.join(d, "shape.fang")
    put(a, MAIN); put(b, SHAPE)
    env = dict(os.environ, XDG_CACHE_HOME=os.path.join(d, "cache"), LOCALAPPDATA=os.path.join(d, "cache"))
    os.mkdir(os.path.join(d, "cache"))
    e = Ed(d, env)
    A, B = {"uri": uri(a)}, {"uri": uri(b)}
    r = e.ask("initialize", capabilities={}, processId=None, rootUri=uri(d))
    ok("initialize", r["capabilities"]["hoverProvider"] and r["serverInfo"]["name"] == "fang", r)
    e.tell("initialized")
    text = MAIN; ver = 1
    e.tell("textDocument/didOpen", textDocument=dict(A, languageId="fang", version=1, text=text))
    def edit(new):
        """The whole text at once."""
        global text, ver
        text = new; ver += 1
        e.tell("textDocument/didChange", textDocument=dict(A, version=ver), contentChanges=[{"text": new}])
    def at(method, mark, off=0, nth=0, **kw): return e.ask("textDocument/" + method, textDocument=A, position=pos(text, mark, off, nth), **kw)
    # hover
    h = at("hover", "double(4", 2)
    ok("hover function", h and "fn double(n: i64, times: i64) -> i64" in h["contents"]["value"], h)
    ok("no errors", e.until(A["uri"], lambda m: m == []), e.marks)
    h = at("hover", "area()", 1)
    ok("hover method", h and "Shape.area(self) -> f64" in h["contents"]["value"] and "How much room" in h["contents"]["value"], h)
    h = at("hover", "TRIES)", 1)
    ok("hover constant", h and "TRIES = 3" in h["contents"]["value"] and "How often" in h["contents"]["value"], h)
    h = at("hover", "size}", 1)
    ok("hover local", h and "size: str" in h["contents"]["value"], h)
    h = at("hover", "to_json", 1)
    ok("hover library", h and "fn to_json" in h["contents"]["value"], h)
    ok("hover nothing", at("hover", "\n\n", 0) is None)
    # definition
    r = at("definition", "square(2", 1)
    ok("definition elsewhere", r and r["uri"] == B["uri"] and r["range"] == {"start": pos(SHAPE, "square"), "end": pos(SHAPE, "square", 6)}, r)
    r = at("definition", "sq.area", 1)
    ok("definition local", r and r["uri"] == A["uri"] and r["range"]["start"] == pos(text, "sq = "), r)
    r = at("definition", "to_json", 1)
    f = urllib.parse.unquote(urllib.parse.urlparse(r["uri"]).path) if r else ""
    if os.name == "nt": f = f.lstrip("/")
    ok("definition in the library", r and f.endswith("json.fang") and "fn to_json" in open(f, encoding="utf8").read().split("\n")[r["range"]["start"]["line"]], r)
    r = at("definition", "print(\"no", 1)
    ok("definition in the core", r is None or r["uri"].endswith("core.fang"), r)
    r = at("definition", "Sad =>", 1)
    ok("definition of a variant", r and r["range"]["start"] == pos(text, "Sad }"), r)
    # references and renaming
    r = at("references", "double(n", 1, context={"includeDeclaration": True})
    ok("references", r and [x["range"]["start"] for x in r] and sorted(x["range"]["start"]["line"] for x in r) == [pos(text, "double(n")["line"]] + [pos(text, "double(4")["line"]] * 2, r)
    r = at("rename", "square(2", 1, newName="quad")
    ok("rename", r and set(r["changes"]) == {A["uri"], B["uri"]} and all(len(v) == 1 and v[0]["newText"] == "quad" for v in r["changes"].values()), r)
    r = at("rename", "Happy", 1, newName="Glad")
    ok("rename a variant", r and len(r["changes"][A["uri"]]) == 3, r)
    r = at("rename", "to_json", 1, newName="x", whole=True)
    ok("rename library", "error" in r, r)
    r = at("rename", "double(4", 1, newName="1x", whole=True)
    ok("rename to nonsense", "error" in r, r)
    # outline, formatting
    r = e.ask("textDocument/documentSymbol", textDocument=A)
    ok("outline", r and {x["name"] for x in r} == {"TRIES", "Mood", "double", "main"}, r)
    r = e.ask("textDocument/formatting", textDocument=A, options={})
    ok("formatted already", r == [], r)
    edit(MAIN.replace("    let d", " let d"))
    r = e.ask("textDocument/formatting", textDocument=A, options={})
    ok("formatting", r and r[0]["newText"] == MAIN, r)
    edit(MAIN)
    r = at("rename", "Mood {", 1, newName="Temper")
    ok("rename an enum", r and len(r["changes"][A["uri"]]) == 2, r)
    # small changes, counted in UTF-16
    edit(MAIN)
    p = pos(MAIN, " x\"")
    e.tell("textDocument/didChange", textDocument=dict(A, version=90), contentChanges=[{"range": {"start": p, "end": dict(p, character=p["character"] + 2)}, "text": "\" + 1 + \"y"}])
    e.until(A["uri"], len); m = e.marks[A["uri"]]
    ok("error after a small change", m and m[0]["severity"] == 1 and m[0]["range"]["start"]["line"] == p["line"], m)
    # errors come and go, also for other files
    edit(MAIN.replace("double(4, 1)", "doubel(4, 1)"))
    e.until(A["uri"], lambda m: "doubel" in str(m)); m = e.marks[A["uri"]]
    ok("error", len(m) >= 1 and "doubel" in m[0]["message"] and m[0]["range"]["start"] == pos(text, "doubel"), m)
    edit(MAIN)
    ok("errors go", e.until(A["uri"], lambda m: m == []), e.marks)
    e.tell("textDocument/didOpen", textDocument=dict(B, languageId="fang", version=1, text=SHAPE.replace("self.w *", "self.q *")))
    e.tell("textDocument/didSave", textDocument=A)
    ok("error in the other file, unsaved", e.until(B["uri"], len), e.marks)
    e.tell("textDocument/didChange", textDocument=dict(B, version=2), contentChanges=[{"text": SHAPE}])
    e.tell("textDocument/didSave", textDocument=A)
    ok("and gone", e.until(B["uri"], lambda m: m == []) and e.until(A["uri"], lambda m: m == []), e.marks)
    # a file that is only right as a part of a program
    os.mkdir(os.path.join(d, "parts")); c = os.path.join(d, "parts", "half.fang"); C = {"uri": uri(c)}
    HALF = "fn half(s: Shape) -> f64 { return s.area() / 2.0 }\n"
    put(c, HALF)
    whole = os.path.join(d, "whole.fang"); put(whole, 'use "shape"\nuse "parts/half"\n\nfn main() { print(half(square(1.0))) }\n')
    os.mkdir(os.path.join(d, "tests")); t2 = os.path.join(d, "tests", "t.fang"); put(t2, 'use "../shape"\nuse "../parts/half"\n\ntest "half" { assert half(square(2.0)) == 2.0 }\n')
    put(os.path.join(d, "fang.pkgs"), "")
    e.tell("textDocument/didOpen", textDocument=dict(C, languageId="fang", version=1, text=HALF))
    ok("a part of a program", e.until(uri(whole), lambda m: m == []) and not e.marks.get(C["uri"]), e.marks)
    r = e.ask("textDocument/rename", textDocument=C, position=pos(HALF, "half"), newName="hälfte".replace("ä", "ae"))
    ok("rename in all programs", r and set(r["changes"]) == {C["uri"], uri(whole), uri(t2)}, r)
    r = e.ask("textDocument/references", textDocument=C, position=pos(HALF, "area"), context={"includeDeclaration": True})
    ok("references of something declared elsewhere", r and {x["uri"] for x in r} == {C["uri"], A["uri"], B["uri"]}, r)
    e.tell("textDocument/didClose", textDocument=C)
    # completion, in text that is not a program yet
    def names(insert, off=None):
        edit(MAIN.replace("    print(to_json(sq))\n", "    " + insert + "\n"))
        i = text.index("    " + insert) + 4 + (len(insert) if off is None else off)
        l = text.count("\n", 0, i)
        r = e.ask("textDocument/completion", textDocument=A, position={"line": l, "character": i - text.rfind("\n", 0, i) - 1})
        return {x["label"]: x for x in r or []}
    n = names("sq.")
    ok("completion after a dot", {"w", "h", "area"} <= set(n) and "double" not in n and n["w"]["detail"] == "f64", list(n)[:40])
    n = names("print(\"{sq.ar}\")", 13)
    ok("completion in a string", "area" in n, list(n)[:40])
    n = names("let k = Mood.")
    ok("completion of variants", set(n) == {"Happy", "Sad"}, list(n)[:40])
    n = names("let s = \"a b\".")
    ok("completion of str", {"split", "trim", "len"} <= set(n) and "area" not in n, list(n)[:80])
    n = names("let l = [1, 2].")
    ok("completion of a list", {"len", "map", "push"} & set(n), list(n)[:80])
    n = names("dou")
    ok("completion of names", {"double", "sq", "TRIES", "Mood", "square", "print", "while", "to_json"} <= set(n) and not any(k.startswith("__") for k in n), [k for k in ["double", "sq", "TRIES", "Mood", "square", "print", "while", "to_json"] if k not in n])
    n = names("if sq.w > 1.0 { d")
    ok("completion with open brackets", {"double", "sq"} <= set(n), list(n)[:20])
    edit("use \"std/\n" + MAIN)
    r = e.ask("textDocument/completion", textDocument=A, position={"line": 0, "character": 9})
    ok("completion of modules", {"std/http", "std/json"} <= {x["label"] for x in r}, r)
    # arguments
    def args(insert):
        edit(MAIN.replace("    print(to_json(sq))\n", "    " + insert + "\n"))
        i = text.index("    " + insert) + 4 + len(insert)
        return e.ask("textDocument/signatureHelp", textDocument=A, position=pos(text, insert, len(insert)))
    r = args("double(1, ")
    ok("arguments", r and r["activeParameter"] == 1 and [p["label"] for p in r["signatures"][0]["parameters"]] == ["n: i64", "times: i64"], r)
    r = args("double(square(1.0).w as i64, ")
    ok("arguments, nested", r and r["activeParameter"] == 1, r)
    ok("no arguments", args("sq.w ") is None)
    # half a program at every place: no answer may bring the server down
    for i in range(0, len(MAIN), max(1, len(MAIN) // 60)):
        edit(MAIN[:i])
        l = MAIN.count("\n", 0, i)
        where = {"line": l, "character": len(MAIN[MAIN.rfind("\n", 0, i) + 1:i].encode("utf-16-le")) // 2}
        for method in ("completion", "hover", "signatureHelp"): e.ask("textDocument/" + method, textDocument=A, position=where)
    ok("half programs", e.p.poll() is None)
    # a new name must leave every name with its meaning
    def renames(name, src, new, want):
        p = os.path.join(d, "ren", name.replace(" ", "_") + ".fang"); os.makedirs(os.path.dirname(p), exist_ok=True); i = src.index("@@"); s = src.replace("@@", ""); put(p, s); D = {"uri": uri(p)}
        e.tell("textDocument/didOpen", textDocument={**D, "languageId": "fang", "version": 1, "text": s})
        r = e.ask("textDocument/rename", whole=True, textDocument=D, position=pos(src.replace("@@", "\1"), "\1"), newName=new); e.tell("textDocument/didClose", textDocument=D); got = r.get("result")
        if want is None: ok("rename refused: " + name, "error" in r, r); return
        lines = s.split("\n")
        for x in sorted(got["changes"][D["uri"]], key=lambda x: (x["range"]["start"]["line"], x["range"]["start"]["character"]), reverse=True) if got else []:
            l = lines[x["range"]["start"]["line"]]; lines[x["range"]["start"]["line"]] = l[:x["range"]["start"]["character"]] + x["newText"] + l[x["range"]["end"]["character"]:]
        ok("rename: " + name, "\n".join(lines) == want, r)
    for name, src, new in (("a local in reach", "fn main() {\n    let @@a = 1\n    let b = 2\n    print(a + b)\n}\n", "b"), ("a constant", "const LIM = 5\nfn main() {\n    let @@a = 1\n    print(a + LIM)\n}\n", "LIM"),
                           ("captured", "fn main() {\n    let k = 10\n    print([1, 2].map(|@@x| x * k))\n}\n", "k"), ("keyword", "fn main() {\n    let @@a = 1\n    print(a)\n}\n", "if"), ("a function", "fn @@f() -> i64 { return 1 }\nfn g() -> i64 { return 2 }\nfn main() { print(f() + g()) }\n", "g"),
                           ("a field", "struct P { @@x: i64, y: i64 }\nfn main() { print(P{x: 1}.x) }\n", "y"), ("a type in small letters", "struct @@P { x: i64 }\nfn main() { print(P{x: 1}.x) }\n", "pt"), ("main", "fn @@main() { print(1) }\n", "start"),
                           ("errors elsewhere", "fn main() {\n    let @@a = 1\n    print(zzz)\n    print(a)\n}\n", "b"), ("nobody calls it", "fn @@f(x: i64) -> i64 { return x }\nfn gen<T>(x: T) -> i64 { return f(4) }\nfn main() { print(f(2)) }\n", "g"),
                           ("one of two", "struct P { @@x: i64 }\nstruct Q { x: i64 }\nfn g<T>(a: T) -> i64 { return a.x }\nfn main() { print(g(P{x: 1}) + g(Q{x: 2})) }\n", "z")): renames(name, src, new, None)
    renames("a C function", 'extern "c" {\n    fn @@labs(x: i64) -> i64   // C has it\n}\nfn main() { print(labs(-3)) }\n', "size", 'extern "c" {\n    fn size(x: i64) -> i64 = "labs"   // C has it\n}\nfn main() { print(size(-3)) }\n')
    renames("json", 'use "std/json"\nstruct @@P { x: i64 }\nfn main() { print(to_json(P{x: 1})) }\n', "Q", 'use "std/json"\nstruct Q { x: i64 }\nfn main() { print(to_json(Q{x: 1})) }\n')
    # many programs, in deep folders and ones with dots, with an indented `use`
    put(os.path.join(d, "ren", "lib.fang"), "fn helper(x: i64) -> i64 { return x + 1 }\n"); put(os.path.join(d, "ren", "fang.pkgs"), ""); L = {"uri": uri(os.path.join(d, "ren", "lib.fang"))}
    for i in range(20): put(os.path.join(d, "ren", f"p{i}.fang"), 'use "lib"\nfn main() { print(helper(1)) }\n')
    os.makedirs(os.path.join(d, "ren", "v1.0", "a", "b", "c", "d", "e")); put(os.path.join(d, "ren", "v1.0", "a", "b", "c", "d", "e", "m.fang"), '  use "../../../../../../lib"\nfn  main () { print(helper(1)) }\n')
    e.tell("textDocument/didOpen", textDocument={**L, "languageId": "fang", "version": 1, "text": "fn helper(x: i64) -> i64 { return x + 1 }\n"}); r = e.ask("textDocument/rename", textDocument=L, position={"line": 0, "character": 4}, newName="assist"); ok("rename in 21 programs", r and len(r["changes"]) == 22, r)
    N = {"uri": "untitled:Untitled-1"}; e.tell("textDocument/didOpen", textDocument={**N, "languageId": "fang", "version": 1, "text": "fn main() { print(nope) }\n"}); ok("a file without a name", e.until(N["uri"], len), e.marks)
    many = "".join(f"fn f{i}() {{}}\n" for i in range(20000)); M = {"uri": uri(os.path.join(d, "ren", "many.fang"))}; e.tell("textDocument/didOpen", textDocument={**M, "languageId": "fang", "version": 1, "text": many}); t = time.time(); r = e.ask("textDocument/documentSymbol", textDocument=M); ok("a long outline", len(r) == 20000 and time.time() - t < 8, time.time() - t); e.tell("textDocument/didClose", textDocument=M)
    e.p.stdin.write(b"\r\n\r\n"); ok("empty lines", e.ask("textDocument/hover", textDocument=A, position={"line": 0, "character": 0}) is None)
    # odd messages
    e.raw({"jsonrpc": "2.0", "id": 5555, "method": "workspace/whatever"})
    e.raw([1, 2]); e.raw({"id": "x"}); e.tell("$/cancelRequest", id=1)
    r = e.ask("textDocument/hover", textDocument={"uri": uri(os.path.join(d, "none.fang"))}, position={"line": 99, "character": 99})
    ok("a file that is not there", r is None, r)
    ok("unknown question", "error" in e.ask("workspace/unknown", whole=True))
    ok("shutdown", e.ask("shutdown") is None)
    e.tell("exit")
    ok("exit", e.p.wait(10) == 0)
    e = Ed(d, env)
    e.p.stdin.close()
    ok("the editor is gone", e.p.wait(10) == 0)
# a source that is a pipe or a device, and one that never comes to an end, do not stop the server
if os.name != "nt":
    with tempfile.TemporaryDirectory() as d:
        os.mkfifo(os.path.join(d, "pipe.fang")); os.symlink("/dev/zero", os.path.join(d, "zero.fang")); put(os.path.join(d, "fang.pkgs"), ""); text = 'use "pipe"\nfn main() { print(nope) }\n'; put(os.path.join(d, "a.fang"), text); u = uri(os.path.join(d, "a.fang"))
        e = Ed(d, dict(os.environ)); e.ask("initialize", processId=1, rootUri=uri(d), capabilities={}); e.tell("textDocument/didOpen", textDocument={"uri": u, "languageId": "fang", "version": 1, "text": text}); ok("a pipe in the project", e.until(u, len), e.marks); e.tell("exit"); e.p.wait(10)
# the extension on Windows: not the `fang.exe` that lies in the project
import shutil
if shutil.which("node"):
    code = """const M = require('module'), was = M._load; M._load = (r, ...a) => r === 'vscode' ? {} : was(r, ...a);
const { find } = require(process.argv[1]); const there = p => ['C:\\\\b\\\\fang.exe', 'rel\\\\fang.exe', '.\\\\fang.exe'].includes(p);
console.log([find('fang', 'win32', { Path: '.;;rel;C:\\\\a;C:\\\\b' }, there), find('fang', 'win32', { PATH: '.' }, there), find('D:\\\\x\\\\fang.exe', 'win32', {}, there), find('fang', 'linux', {}, there)].join('|'));"""
    r = subprocess.run(["node", "-e", code, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "editors", "vscode", "extension.js")], capture_output=True, text=True)
    ok("the extension finds fang", r.stdout.strip() == "C:\\b\\fang.exe|C:\\not in PATH\\fang|D:\\x\\fang.exe|fang", r)
print(f"{good} passed, {bad} failed")
sys.exit(bad > 0)
