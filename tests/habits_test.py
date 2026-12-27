#!/usr/bin/env python3
"""What people and models write out of habit from other languages: every error has to say what it is in Fang.
Usage: habits_test.py FANG [--show]. That the advice itself works is what habits.fang tests."""
import subprocess, json, sys, os, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
fang = os.path.abspath(sys.argv[1]); t = tempfile.mkdtemp(prefix="fang-habits-")
pre='struct P { x: i64, name: str }\nenum E { A, B(i64) }\nfn main() {\n    var xs: List<i64> = [1, 2, 3]\n    var m = Map<str, i64>{}\n    let s = "a b"\n    let o: ?i64 = 4\n    let p = P{x: 1, name: "n"}\n    let e: E = .B(2)\n    '
H='''xs.contains(1)
xs.size()
xs.length
xs.push_back(4)
xs.add(4)
xs.append(4)
xs.extend([1])
xs.is_empty()
xs.sort()
xs.sorted()
xs.reverse()
xs.map(|x| x + 1)
xs.filter(|x| x > 1)
xs.reduce(0, |a, b| a + b)
xs.fold(0, |a, b| a + b)
xs.sum()
xs.max()
xs.iter()
xs.clone()
xs.copy()
xs.slice(0, 2)
xs.get(0)
xs.remove_at(0)
xs.pop_back()
xs.any(|x| x > 1)
xs.all(|x| x > 1)
xs.find(1)
xs.index(1)
xs.count()
m.contains("a")
m.contains_key("a")
m.insert("a", 1)
m.put("a", 1)
m.keys()
m.values()
m.items()
m.size()
m.delete("a")
m.get_or("a", 0)
s.length()
s.size()
s.substring(0, 1)
s.substr(0, 1)
s.to_upper()
s.to_uppercase()
s.to_lower()
s.strip()
s.trim_start()
s.to_int()
s.parse()
s.parse::<i64>()
s.format()
s.char_at(0)
s.bytes()
s.is_empty()
s.startswith("a")
s.concat("b")
s.index_of("a")
s.indexOf("a")
s.last_index_of("a")
s.pad_left(3)
o.unwrap()
o.unwrap_or(1)
o.is_some()
o.is_none()
o.map(|x| x + 1)
o.or(1)
o.value
xs[0].to_string()
xs[0].str()
str(xs[0])
String(xs[0])
int("4")
i64("4")
i64(3.5)
len(xs)
xs.len()
println("a")
printf("%d", 1)
print("a", "b")
print(f"{s}")
let q = [i * 2 for i in 0..3]
let q: Vec<i64> = []
let q = new List<i64>()
let q = List<i64>()
let q = List<i64>.new()
let q = {"a": 1}
let q = Map<str, i64>()
let q = s == null
let q = nil
let q = NULL
let mut q = 1
const q = 1
int q = 1
q := 1
xs[0]++
xs[0] = xs[0] ? 1 : 2
let q = xs[0] > 1 ? 1 : 2
if (xs[0] > 1) { }
if xs[0] > 1 && xs[1] > 2 { }
if !(xs[0] > 1) { }
for i = 0; i < 3; i++ { }
for (i in 0..3) { }
for i in range(3) { }
for i in 0..=3 { }
for i in xs.len() { }
for i in 0..xs.len by 2 { }
for (i, x) in xs { }
for i, x in xs.enumerate() { }
while (true) { break }
loop { break }
do { } while true
switch xs[0] { }
match xs[0] { 1 => {} _ => {} }
match e { E.A => {} E.B(n) => {} }
match e { E::A => {} E::B(n) => {} }
let q = E.B(1)
let q = E::B(1)
let q = P(1, "a")
let q = P{1, "a"}
let q = P{x = 1, name = "a"}
let q = P{x: 1, name: "a", ..p}
let q = &p
let q = *p
let q = p->x
let q = xs as List<f64>
let q = 3 as float
let q: int = 3
let q: string = "a"
let q: float = 1.0
let q: usize = 3
let q: List<int> = []
let q: Option<i64> = none
let q: i64? = none
let q = Some(3)
let q = None
let q = o!!
let q = o ?: 1
let q = o || 1
let q = 7 // 2
let q = 2 ** 3
let q = pow(2, 3)
let q = 'abc'
let q = """abc"""
let q = "a" + 1
let q = "a" * 3
let q = s[0] == "a"
let q = s.chars[0]
let q = xs[-1]
let q = xs[1:2]
let q = xs[..-1]
let q = 1 if xs.len > 0 else 2
let q = lambda x: x
let q = (x) => x + 1
let q = fn(x: i64) -> i64 { return x }
let q = (1, 2)
let (a, b) = f()
var a, b = 1, 2
try { } catch { }
throw "x"
raise "x"
return Err("x")
defer f()
import std
s += "x"
xs += [1]
assert(xs.len == 3, "msg")
assert xs.len == 3, "msg"
sleep(10)
let q = random()
let q = time()
let q = now()
let q = input()
let q = open("f")
let q = read_file("f").split('x')
let q = xs.len == 3 and not s.empty()
let q = floor(2.5)
let q = round(2.5) as i64
let q = math.sqrt(2.0)
let q = Math.max(1, 2)
let q = typeof(xs)
let q = ArgumentParser()
let q = strptime("1.2.2026", "%d")
let q = strftime("%Y", 0)
let q = read_args(1, "")
let q = xs is List
pass
unsafe { }'''.split("\n")
def one(a):
    i, h = a; f = f"{t}/h{i}.fang"; open(f, "w", encoding="utf-8").write(pre + h + "\n}\n")
    r = subprocess.run([fang, "check", "--json", f], capture_output=True, text=True, encoding="utf-8", timeout=60)
    ds = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{") and '"warning"' not in l]
    return h, ds, r.returncode
bad = []
with ThreadPoolExecutor(os.cpu_count() or 4) as p:
    for h, ds, rc in p.map(one, enumerate(H)):
        if "--show" in sys.argv: print(f"{h:45} {ds[0]['message'] + '  =>  ' + ds[0]['fix'] if ds else 'fine'}")
        if rc not in (0, 1) or any(not d["fix"] for d in ds[:1]): bad.append(f"no advice for `{h}`: {rc} {ds[:1]}")
shutil.rmtree(t, ignore_errors=True)
for b in bad: print(b)
print(f"habits: {len(H) - len(bad)} passed, {len(bad)} failed"); sys.exit(bool(bad))
