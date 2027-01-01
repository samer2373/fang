# The Fang language

Everything you need to write Fang, for people and for coding agents. Blocks show real syntax; `...` stands for what is up to you.

## Shape of a program

```
use "geometry"            // geometry.fang, next to this file; all its names become visible
use "std/json"            // a module that comes with Fang

const LIMIT = 100

struct Point { x: f64, y: f64 }

fn Point.length(self) -> f64 { return sqrt(self.x * self.x + self.y * self.y) }

fn main() {
    let p = Point{x: 3.0, y: 4.0}
    print("length {p.length():.2}")
}
```

One statement per line; several on one line need a `;` between them. A line that begins with `.name`, `+`, `/`, `%`, `==`, `!=`, `<=`, `>`, `>=`, `??`, `and` or `or`
goes on with the one before it; before `-`, `*`, `<` and `|` the sign stands at the end of the line. `and` and `or` stop as soon as the answer is known. `'a'` is a `u8`.
A constant is numbers, texts, lists, maps, structs and enums put together, without calls of functions (but `min max abs sqrt floor` and `embed`). Without a type, a number in it
takes the one that is wanted where it is used: `const HALF = 1 / 2` is 0.5 for an `f64` and 0 for an `i64`; `const HALF: f64 = 1 / 2` is always 0.5.
A table such as `const CRC: [256]u32 = [...]` lies in the program once; reading it, `CRC[i]` or `for x in CRC`, makes nothing.
Lengths, `parse_int` and range loops are `i64`. `//` comments. Type names start with a capital letter.
Words of the language, which cannot be names of variables: `fn struct enum const let var if else while for return break continue assert mut new as and or not true false none try
print write`. The words `in is match test use when par scratch prove requires ensures` can be both; which one is meant shows in where they stand (`if in == ""`, `job.when`).
Fields and methods may have any name (`log.write(x)`, `Rule{test: t}`), methods except `or`, fields except `let var if else while for return break continue assert mut as and or not true false none try`.

## Mistakes to avoid

| instead of | write |
|---|---|
| `"{"`, `"{{name}}"` for the character itself | `"\{"`, or the whole text between two `` ` ``, where nothing has a meaning: `` `{"a": 1}` `` |
| `to_json(x)`, `rng(1)`, `now()` alone | `use "std/json"`, `use "std/random"`, `use "std/time"` at the top of one of your files: what a heading below names has to be asked for, also if another module uses it already |
| `let new = ...`, `let none = ...` | another name, those are words of the language |
| `result!`, `result ?? x` | `must(result)`, `try result`, or `match`: `!` and `??` are for optionals |
| `a && b`, `a \|\| b`, `!a` | `a and b`, `a or b`, `not a` |
| `f(x)` for a `mut` parameter | `f(mut x)`, where `x` is a `var`. A function that changes only its own copy takes `x` without `mut` and begins with `var y = x` |
| `List<i64>{1, 2}` | `var xs = [1, 2]` |
| `sort(xs)` with `let xs` | `var xs = ...` and `sort(mut xs)` |
| `db.put(k, v)` alone on a line | `if not db.put(k, v) { ... }`, or `let _ = db.put(k, v)` |
| a slice of a list, used after `push` and `xs[i] = x` | take the slice again after them |
| `x = y` inside `par for` on an outer variable | a reduction such as `x += y` |
| `(x as i32) << 40` | `(x as i64) << 40`: a shift by less than 0, or by the type's size or more, is an error, and stops the program if the count is not known before; `x << (n & 63)` for the low bits only |
| a lambda that changes a variable around it | a loop, or return the new value |

## Types

| type | notes |
|---|---|
| `i8 i16 i32 i64`, `u8 u16 u32 u64`, `f32 f64`, `bool` | integer literals are `i64` unless the context says otherwise; `i64.max`, `u8.min`, `f64.max` are their limits |
| `str` | immutable bytes with a length; `s[i]` is a `u8`; `s[a..b]` is a view |
| `[]T`, `[mut]T` | view of elements, read-only or writable |
| `[N]T` | fixed array, a value (copied on assignment) |
| `?T` | a value or `none` |
| `&T`, `&mut T` | reference to a heap object made with `new`; never null |
| `List<T>`, `Map<K, V>`, `Result<T, E>` | standard library |
| `struct`, `enum` (with payloads), `(A, B)`, `fn(A) -> B` | |

A field may have a default, which is worked out anew for each value. Fields that are left out are `0`, `""`, `false`, `none`, or empty; an enum has no such
value, so it needs a default or must be given. Fields, methods and enum variants whose names begin with `__` can only be used in the file that declares the type (`print` shows them, for whoever looks for a mistake):

```
struct Account { name: str, level: Level = .User, limit: i64 = 10, __seen: i64 }
let a = Account{name: "eve"}      // level .User, limit 10
```

Small integers widen automatically when nothing can be lost. Everything else needs `as`: between integers
it wraps, from a float it cuts off the fraction, and gives the nearest value the type can hold when it is too large (not-a-number gives 0). `-x as T` is `(-x) as T`. `==` works on
everything except functions and references: optionals (`m.get("a") == 1`), lists, maps, structs and enums are
compared by content (not-a-number is not equal to itself, as everywhere, so a struct or list that holds one is not either, and as a key of a map it is never found again). Anything that can be compared can be a map key; the order of a map is the order of insertion, while `hash(x)` differs from one run to the next. A type can be given explicitly:
`from_json<Point>(text)`.

**Everything is a value.** After `var b = a`, changing `b` never changes `a`. That includes lists and maps, inside
structs too. The compiler shares memory where nobody can notice and copies where somebody could. Only slices
(`[]T`, `[mut]T`) and references (`&T`) look at someone else's memory. A slice taken from a list shows
what is written into the list, until the list grows: whether it still does then would depend on how much room the list had. So reading a slice whose list may have grown
and was written to after that is an error (`stale-view`), and so is writing through one whose list may have grown: take the slice again, or `copy(xs[a..b])` before.
Within one call, `show(xs[0..3], grow(mut xs))`, the compiler does not always report it, but it has one meaning: the list always moves when it grows, so `show` sees what was written until then, and nothing after it. (So the list is copied
every time it grows there; in a loop that adds many elements, give `grow` a line of its own.)
`[1, 2]` is a list, a value like any other; it becomes a slice only where a type asks for one (`let xs: []i64 = [1, 2]`). A `for x in list` goes over the list as it was when the loop began, whatever the
loop does to it; a loop that changes its list and goes on therefore begins with a copy.

Nothing is copied when a variable hands its list over for good: where it is not mentioned again, or gets a new value next, as in
`rows.push(row)` followed by `row = []`, in `let old = self.items` followed by `self.items = []`, in a swap with `let t = a`, or in taking
something out of a `List` or a field, changing it and putting it back at once: `var u = users[i]`, `u.posts.push(p)`, `users[i] = u`, and the same with what `match` or `if let` took out. Two elements
of a list change places without a copy with `rows.swap(i, j)`. So `row = []` is
better than `row.clear()` after a push.

Copies cost time and memory. In a loop, `page = add_row(page, x)` with `var out = page` inside `add_row` copies the whole
page every round; the compiler warns (`copies`). Let the function change it instead: `fn add_row(mut page: List<u8>, x: Row)`,
called as `add_row(mut page, x)`. `vm.show(x, mut vm.out)` copies nothing if `show` does not look at `out` in the `vm` it gets, else
only that field, and says so. `fang copies FILE` lists every place where a list, a map or something that holds one is copied, those in loops first. `s += x`,
`s = s + x` and `s = "{s}..."` in a loop are quick, too: a text that keeps growing gets room for that. (For up to four texts at a time; more of them belong in a `List<u8>` each, with `.add(...)`.)

If a program is slow, do not guess: `fang profile FILE [args]` runs it optimized and then says which lines and which functions took the time,
with what they called in the library (Linux; Ctrl+C ends a server and shows what it did). Only work counts, not waiting. `fang profile --memory FILE` says who made
the memory grow instead.

Operands and arguments are evaluated from left to right: in `save(job, job.finish())`, `save` gets `job` as it was before (`fang check` warns). An assignment evaluates the value first, then the place.

## Variables and control flow

```
let a = 1                         // cannot be reassigned
var b: i32 = 2
b += 1

if a > 0 and not done { ... } else { ... }
let sign = if a < 0 { -1 } else { 1 }
let price = if member {           // the last expression in a block is its value
    let off = total / 10
    total - off
} else if total > 0 { total } else { return }        // or the block leaves
while cond { ... }                // break, continue
for i in 0..n { ... }          // 0 to n - 1; `0..=n` to n
for x in xs { ... }
for i, x in xs { ... }
for k, v in m { ... }             // a map; `for k in m` for the keys only
for x in own { ... }              // a type of your own with `fn Own.items(self) -> List<T>` (or a slice): loops over that

enum Shape { Circle(f64), Rect(f64, f64), Empty }        // may hold itself through a List, Map or &

match shape {                     // must cover every case
    .Circle(r) => area = PI * r * r,
    .Rect(w, h) => { area = w * h }
    else => area = 0.0,
}
```

Ranges of small types can go to the very end: `for b in 0 as u8..=255 as u8`. `..=i64.max` stops with an integer overflow, for there is no number after it.

`match` works on enums, integers, strings, optionals and tuples, and can be used as an expression; its blocks have values, too. One arm may have several patterns, `.Circle(r), .Ball(r) => r`: each
gives the same names, of the same types. For a single case there is a shorter way, in the four
forms `if let .Circle(r) = shape { ... } else { ... }`, the same as a value, `while let .Data(d) = next() { ... }` and `let .Ok(x) = f() else { return }`. Integers and strings may also be the names of constants that begin with a capital letter.

Patterns go inside patterns; the first arm that fits is taken, so the arm for the rest comes last:

```
match load(id) {
    .Ok(0) => "nothing",
    .Ok(n) => "{n}",
    .Err(.Missing) => "no such thing",
    .Err(.Broken(line)), .Err(.Cut(line)) => "line {line}",
    .Err(e) => "{e}"                              // every other one
}
if let .Err(.Broken(line)) = load(id) { ... }
```

Several values are matched at once as a tuple, and a pattern may look into all parts of it. What is left out is an error here, too, and so is an arm that never has a turn:

```
match (n % 3, n % 5) {
    (0, 0) => "FizzBuzz",
    (0, _) => "Fizz",
    (_, 0) => "Buzz",
    _ => "{n}",
}
match (door, event) { (.Open, .Push) => .Closed, (.Closed, .Pull) => .Open, (same, _) => same }
match (first.get(name), last.get(name)) {      // where one arm says `none`, a name in another one is the value that is there
    (none, none) => "never was",
    (x, none), (none, x) => "only one: {x}",
    (x, y) => "{x} -> {y}",
}
match e { .Add(.Num(a), .Num(b)) => .Num(a + b), .Mul(.Num(0), _), .Mul(_, .Num(0)) => .Num(0), else => e }
```

What may be missing is matched like the value that is there, with an arm for `none`, or one for the rest:

```
match parser.next() { .Num(n) => n, .Word(w) => w.len, none => 0, _ => -1 }
match s.parse_int() { none => "no number", 0 => "zero", n => "{n}" }
```

`true` and `false` are patterns as well. A name in small letters takes any value: `other => f(other)` as the last arm; it has to be a new name, not that of a variable there. A name with a capital letter is a constant, also further inside: `.Num(LIMIT) => ...`, `(LIMIT, n) => ...`.
An enum of the library that may get more variants, like `Event`, needs an `else`.

## Functions

```
fn double(x: i64) -> i64 = x * 2
fn half(x: i64) -> i64 { x / 2 }  // the last expression is returned; `return` leaves earlier
fn bump(mut n: i64) { n += 1 }    // `mut` parameters change the caller's variable
bump(mut hits)                    // and are marked at the call
fn largest<T>(xs: []T) -> T { ... }
sort_by(mut xs, |a, b| a.score > b.score)
fn Point.move(mut self, dx: i64) { self.x += dx }        // a method
fn Stack<T>.push(mut self, x: T) { self.items.push(x) }  // of a generic struct
```

`x.f(y)` calls a method, or any function `f(x, y)` if there is no such method. `fn str.shout(self) -> str` adds a method to a type of the library; one that the
library has too, like `fn str.trim`, is yours in your files and changes nothing elsewhere. Two packages may add the same one, too. For several results there are tuples:

```
fn ends(xs: []i64) -> (i64, i64) { return (xs[0], xs[xs.len - 1]) }
let (first, last) = ends(xs)          // also `if let (a, b) = maybe()`, `for (k, n) in pairs`, `.Ok((a, b)) => ...`, `|(a, b)| a + b`
let t = ends(xs)                      // t.0 and t.1
(a, b) = (b, a)                       // all the values first, then the names
```

A tuple has two to four parts, is a value like a `struct`, is compared with `<` from its first part on, and is `[1,2]` in JSON. What is used in more than one place, or has parts of one
type that are easily mixed up, is better a `struct`: its parts have names.

A lambda may use the variables around it. It takes a copy when it is made, so later changes on either side do not show on the other,
and it cannot change them. It is an expression or a block with a value; `return` leaves the lambda:

```
let limit = 10
let near = xs.filter(|x| x < limit)               // passed on directly, its types are known
let far = |x: i64| {                              // on its own it names them
    if x < 0 { return true }
    return x > limit
}
let same: fn(i64) -> bool = |x| x == limit        // or the variable does
struct Button { label: str, click: fn(i64) -> i64 }     // functions can be fields, elements and results
```

A function value cannot be stored in something that outlives the `scratch` block it was made in.
Arguments and the fields of a literal run left to right, as written. In `xs[f()]` the index runs first, then `xs` is read.

`for x in e` also goes over a value of a struct of yours that has a method `next` which gives an optional: until that is `none`. (If it has `items()`, that is used.)

```
struct Countdown { n: i64 }
fn Countdown.next(mut self) -> ?i64 {
    if self.n == 0 { return none }
    self.n -= 1
    return self.n + 1
}
for n in Countdown{n: 3} { print(n) }   // 3 2 1; works on a copy, a variable stays as it is
```

## Lists, maps and input

```
var xs: List<i64> = []            // same as List<i64>{}
xs.push(4)
xs[0] += 1
for line in read_stdin().lines() {
    let parts = line.split(' ')   // List<str>; two spaces in a row give an empty part, an empty text gives no parts
    let n = parts[0].parse_int() ?? 0
}
var seen: Map<str, i64> = {}      // same as Map<str, i64>{}
let price = {"nut": 3, "bolt": 5} // a map with entries
seen[word, 0] += 1                // starting from 0 if `word` is new
seen["a"] = 1
let a = seen["a"]                 // stops the program if there is no "a"
let c = seen["a"] ?? 0            // `seen.get("a")` is an optional
var top = seen.pairs()            // a list of (key, value)
top.sort_by_key(|p| -p.1)
seen.remove("a")                  // gives the old value or none; the last entry takes its place
for k, n in seen { print("{k} {n}") }
let codes = map_of(["one", "two"], [1, 2])      // from a list of keys and one of values; a key can be anything but a slice
var tags = set_of(["a", "b"])     // Set<str>: each value once; an empty one is Set<str>{}
if tags.add("c") { ... }          // was it new?
for t in tags { print(t) }
var groups = Map<str, List<Row>>{}
groups[row.kind, []].push(row)    // into the list where it lies, or into a new one
groups["a"][0].n = 5              // changes the row in the map
var b: List<u8> = []              // builds text
b.push('x')
b.add("yz")
print(b.str())
let zeros = [0; n]                // a list with n times 0; `var grid = [[0; w]; h]` has rows of its own
var order = [3, 1, 2]
sort(mut order)                   // in place; sort_by(mut order, |a, b| a > b) for another order; equal ones stay in their order
```

Strings compare with `==` and `<` (byte order). A list passed to a function can be changed only through a
`mut` parameter, and the call says so: `add_row(mut page, x)`, `sort(mut order)`. A parameter `[mut]T` lets the function write elements but not make the list longer.
A function that changes a list cannot get a slice of the same list beside it: `f(mut xs, xs[1..])` is an error, also if the slice comes in a struct or from a function; `f(mut xs, xs[1..].to_list())` is not.

## Optional values and errors

```
let n = text.parse_int() else { return }     // unwrap or leave
form.age = text.parse_int() else { return }  // the same into something that is there already
if let n = text.parse_int() { ... }
while let x = list.pop() { ... }             // until there is none
let s = if let n = text.parse_int() { "{n + 1}" } else { "-" }
let n = text.parse_int() ?? 0
let n = text.parse_int()!                    // trap if none
let n = try text.parse_int()                 // return none (or Err) from this function
```

A function that can fail with a reason returns a `Result`: `fn half(n: i64) -> Result<i64, str>` with `return .Ok(n / 2)` and
`return .Err("odd")`. The caller writes `must(half(4))`, `try half(4)`,
`let .Ok(x) = half(4) else { return }`, `if let .Err(why) = half(3) { ... }` or a `match`. The error may be of any type; `try` passes it on as it is, and
`try half(4).or_fail(|e| Fault{line: 3, text: e})` as another. An optional becomes a result with `ok_or`: `let a = try m.get(name).ok_or(.Unknown(name))`.

What went wrong cannot be overlooked: a call whose `Result` nobody looks at is an error, and so are `write_file(...)`, `db.put(...)` and the others that say
with `true` or `false` whether it worked. If it really does not matter, say so: `let _ = write_file(path, text)`.

## References

Most programs need none: values may hold each other through `List` and `Map`. A reference is for something that several places share and change, or for a tree
or graph whose parts are passed around a lot:

```
enum Expr { Num(i64), Add(&Expr, &Expr) }
fn eval(e: Expr) -> i64 { match e { .Num(n) => n, .Add(a, b) => eval(a) + eval(b) } }     // a `&Expr` goes where an `Expr` is read
let one: &Expr = new Expr.Num(1)          // `new` gives a `&mut T`; with `&T` it can only be read, also by all rounds of a `par for`
print(eval(new Expr.Add(one, one)))
```

`x.name`, methods and `match` work through a reference as they do on the value. Passing a `&T` as a `T` copies nothing; keeping it as one (`let v: Expr = one`
that is changed later, a field, a list) copies what lies there. `==` does not compare references: `same(a, b)` says whether two lead to the
same object, so objects need no numbers of their own for that.

## Memory

There is no garbage collector that starts by itself in the middle of the work, no `free` and no lifetimes. Lists, strings and `new` take memory from a
per-thread arena, which costs an add and a compare.

Loops give memory back by themselves, at the start of a round and nowhere else. When the rounds have made more than 1 MB, what is still needed is moved
together, and the rest is free again; that takes as long as there is much to move, some milliseconds for 10 MB. Objects made with `new` are moved like everything else, and
all references to them follow. Memory is kept until something further out gives it back: where a loop changes variables that hold slices, functions or a handle with text
in it, where a slice of texts or lists still looks into something the loop changes, where more than half is still needed or it lies in very many small lists, and in programs that call C.
A function that calls itself gives back what it made at its end, if it returns a number, a `bool`, nothing or the like. What it put into lists, maps and texts of its caller (up to three `mut` parameters) is kept: then it does the same as a loop, after every MB.
Any other such function gives nothing back on the way, unless a loop does: one that returns texts or lists, or has slices, references or `&mut` among what it may change. An object from before the loop counts as needed as long as the loop runs, with all it
leads to: whoever takes the first one out of a chain of objects should also set its `next = none` (or use a `Deque`).

A `scratch` block gives everything allocated inside it back at the end, at once and always:

```
for file in files {
    scratch {
        let words = read_file(file)!.split(' ')
        total += words.len
    }
}
```

The compiler rejects programs in which memory from a `scratch` block could still be reached afterwards
(`scratch-escape`). Copy plain values out instead. Lists and maps from outside can be read inside, and a function may get
them as `mut` there if all it writes into them is numbers and the like: `users[i].touch()`. `return`,
`break` and `continue` may leave the block; `try` may not. A server's loop
should have one: it keeps each request's memory small and does not depend on the rules above.

With a lot of data: a list that grows moves to a place twice as large, and what it leaves is given back later, by a loop or a `scratch`; `[x; n]` has its full size at once.
Do not collect a large output in one text, `write` it in parts:

```
var i = 0
while i < rows.len {
    scratch { for r in rows[i..min(i + 1000, rows.len)] { write(csv_row(r)) } }
    i += 1000
}
```

`fang run`, `fang test` and the like stop a program that wants more than half of the computer's memory (on Linux). Nothing limits one made with
`fang build`: `FANG_MEMORY=500` stops it with a message when a thread needs more than
500 MB for its arena; what a store keeps is not counted. On a server, also use the limit of systemd (`MemoryMax=`).
State that must outlive a request belongs in a store (`memory_store()` if it need not be saved), which can be changed inside `scratch`.

## Parallel loops

```
par for i in 0..n { out[i] = f(xs[i]) }
par for i in 0..n { total += xs[i] }                    // reductions: + * min max & | ^
par for y, row in rows(image, width) { row[x] = ... }   // whole rows
par for y in 0..grid.len { grid[y][0] = f(y) }          // what lies in its own element, however deep
par for i in 0..n { scratch { let t = big(i); total += t.len } }
```

An iteration may write only to its own element, its own row, or a reduction variable. Anything else is a
compile error (`data-race`). If two slices might overlap, that is checked once when the loop starts.
Results are bit-identical for any number of threads, including floating-point sums. A total is added up in at most 256 parts, each from zero, and then put together:
a whole number stops the program if one of these parts leaves its type, in both builds alike. `print` is not
allowed inside; reading files is. `FANG_THREADS=n` limits the threads. `FANG_HUGE=0` stops a release build from asking Linux for huge
pages, which are faster to use; it asks only for as many as lie ready.

## Checks, contracts and proofs

Out-of-range indices, slices, division by zero, unwrapping `none`, invalid enum casts, failed asserts and integers that leave
their type (`+ - *`, `-x`, and dividing the smallest number by -1) stop the program with a message and exit code 101, in release builds too. In a small loop, a release build may look
back for overflow at the end of the loop instead of at each step, and then names the first `+ - *` of the loop that went wrong. A program whose output cannot be written ends with exit code 1.
`+% -% *%` wrap around, for hashes and the like.

Floating-point numbers follow the usual rules (IEEE 754), and every step is rounded by itself, so `--dev` and `--release` give the same digits. `--fast-fp` lets a release build put
`a*b+c` into one step and add up in another order: some programs get faster by a tenth to a quarter, and the last digits may differ. Use it for pictures, not for money.

It also says how the program got there (on Linux, Windows and macOS; a program for macOS only if it was built on a Mac):

```
fang: trap at shop.fang:2:55: index 2 out of bounds (len 2)
    called from shop.fang:5 in total
    called from shop.fang:12 in main
```

In a `--release` build this costs no time, but makes the program about a tenth larger; `FANG_TRACE=0 fang build --release ...` leaves it
out, and then only the place is named.

Recursion that never ends stops with `fang: stack overflow`, also with exit code 101 (a release build may turn a simple one into a loop, which then runs on). `panic(text)` and `must(result)` stop the
program the same way.

```
fn search(xs: []i64, want: i64) -> i64
    requires xs.len > 0
    ensures result >= -1 and result < xs.len
{ ... }                                    // without a result, `ensures` can speak of `mut` parameters

assert x > 0       // proven at compile time if possible, else checked
assert n < room, "{n} of {room} places"   // with a text for whoever sees it fail; the text is only built then
prove i < xs.len   // compile error unless proven
```

The compiler tries to prove every bounds check and contract, and removes the ones it proves.
`fang prove FILE` lists what is left. It understands comparisons, `+` and `-` with constants, loop
bounds, midpoints, `%`, `/`, scaled indices like `i * 8 + k`, and finds simple loop invariants by itself.

A contract only looks: one that prints, writes a file or changes its arguments, or what they refer to, is an error. So is a call that can never fulfil `requires`,
as `search([], 3)`. Contracts are checked in release builds too, wherever they are not proven, so an expensive one (`is_sorted(xs)` before a
binary search) costs its time at every call; put it into `ensures` of the function that sorts, or into a test.

### Hunting: let the compiler look for bugs

`fang hunt FILE` calls every function that has a contract with thousands of generated inputs that satisfy
its `requires`, and reports any trap, broken `ensures` or endless loop with the smallest input that causes
it, written as a `test` you can paste into the file. Any function may be used in a contract, so write the
specification as code. A generic function is tried with `i64` for its types:

```
fn my_sort(xs: [mut]i64) -> i64
    ensures is_sorted(xs)
{ ... }
```

`fang hunt FILE --grade` then plants small bugs in your code (`<` to `<=`, `1` to `2`, ...) and lists those
your contracts did not notice. If a wrong program satisfies the contract, the contract is too weak.
`requires` is part of the promise to callers: `a + b` overflows for huge inputs, so either limit them there
or avoid the overflow. `--only NAME`, `--runs N` and `--json` are available.

## Permissions

`fang audit FILE` lists what a program can touch (files, network, other programs, arguments, environment) with
the call chain that proves it. `fang run --allow none FILE` refuses to compile a program that could do more, and
also locks the process in the kernel. `--allow read,write,run,net,connect,window,c` (`net`: be a server, `connect`: call others, `c`: call C libraries) loosens it. Works with `build` too. The check
is about what the code could do: a program that uses `Store` needs `write` even if it only calls `memory_store()`.

`read=DIR`, `write=DIR` and `connect=HOST:PORT` allow less: `--allow read=docs,read=/etc/hosts,write=out,connect=api.example.com:443,connect=*.example.org`. Folders and files are kept by the Linux kernel
(5.13 and later; elsewhere this is an error), whatever way leads there, `..` and links included; a relative path counts from where the program is started, and has to be there. That a file exists and how big it is stays visible.
A file that the program takes in with `embed` has to be in one of the `read` folders as well, and not behind a link there. If `--allow` is given twice, the last one counts.
Computers are compared by name when the program connects or looks up an address, on every system; Linux keeps the ports as well. Not together with `run`, `window` or `c`, and not for `fang test`, where
`--allow` is checked while compiling only.

`fang run -` takes the program from standard input. So an agent can try out what it has just written, held to ten seconds, 200 MB and one folder:
`timeout 10 env FANG_MEMORY=200 fang run --allow read=data --env none - < script.fang`. `check`, `audit` and `build -o FILE` take `-`, too.

Passwords are often in environment variables. `--env none` refuses a program that looks at them, `--env HOME,LANG` lets it see these two: the others are wiped from its memory before `main` starts,
also where C code, started programs or `/proc/self/environ` would look. It works with `run` and `build`, with and without `--allow`; without it `--allow` warns.
They are still in the memory of the program that started this one: with `--allow` Linux (5.13 and later, with Landlock) keeps a program that may read files from looking there, without it nothing does.
On Windows, programs that are started still see `PATH`, `TEMP` and what the system itself needs. What is given on the command line or as
standard input is always visible to the program.

## Text

`"{expr}"` interpolates; `{x:8}` puts it right in 8 characters, `{x:<8}` left, `{n:02}` fills with zeros, `{x:<{w}}` as wide as the number `w` says, `{x:.3}` prints 3 decimals, `{n:x}` and `{n:02X}` hexadecimal, `{n:b}` binary, `{c:c}` the character with this number (a `u8` is a byte of a text and is written as it is), `{n:,}` `{x:,.2}` `{n:12,}` 1,234,567. In a text `\n \t \r \0 \e \\ \" \{`, a byte `\xFF` and
a character `\u{20AC}`; text between two \` may go over several lines and is taken as it is, without `{}` and `\`. `a + b` joins two texts, `s += x` puts one at the end, also in a long loop. Write `\{` for a brace; where no value can begin, as in `"{"` and `"{}"`, a plain one
will do. Text between two `` ` `` stands as it is, with every `\` and `{` in it, over any number
of lines (a line break right at its start does not count): good for JSON, HTML and SQL. Any value can be printed. Define `fn T.show(self) -> str` to say how a type of your own prints. Floats print the shortest
text that reads back exactly.

## Standard library

Always there:

- `table(rows)` puts rows of text (`List<List<str>>`) into straight columns, numbers to the right.
- `print write eprint panic exit args flush clock_ns` (`print` ends the line, `write` does not; `args()[0]` is the program itself); `must(result)` unwraps or stops with the error, whatever its type. `"{e}"` of an enum is the name of its variant.
- `read_file(path) -> ?str`, `write_file(path, text) -> bool`, `append_file`, `remove_file`, `read_stdin() -> str` (all that is left), `read_line() -> ?str`. What was printed is
  shown before a program waits for input. Large files: `open_lines` of std/fs and `csv_reader` of std/csv.
- `env(name) -> ?str`; `set_env(name, value)` for this program and those it starts from then on.
- characters: `is_digit(s[i]) is_alpha is_alnum is_space is_upper is_lower`, for ASCII
- `is_terminal()`: does `print` go to a terminal?
- `run_process(argv) -> i64` (exit code); `run_capture(argv, input) -> Output` with `code`, `out` and `err`. No shell is involved.
  But on Windows `.bat` and `.cmd` files are read by one: an argument with `"`, `%` or a line break in it cannot be passed to them safely, and the program is not started (-1).
- `min max abs clamp(x, lo, hi) sqrt floor ceil round sin cos tan atan atan2 exp ln log2 log10 pow popcount clz ctz PI TAU E`
- `sort sort_by reverse swap copy sum map filter hash`; `xs[a..b].fill(x)` and `xs[a..b].copy_from(ys)`, of the same length, also inside one list; `filter_map(|x| ...) partition(|x| ...) sorted() sort_by_key(|x| ...) zip(ys)`; `any(|x| ...) all(|x| ...) count(|x| ...) find(|x| ...) fold(start, |total, x| ...) largest() smallest()`: the last two and `find` give an optional.
  A chain like `xs.filter(..).map(..).sum()` runs as one loop, without lists in between, if nobody can notice: where more than one step prints or the like, each step is finished before the next one begins

**List** `push pop last first get(i) insert(at, x) remove(at) index_of has join(sep) append(slice) truncate clear view view_mut len`.
`pop last first get index_of` give an optional. `has index_of join`, and `str` for bytes, also work on slices, and `xs[a..b].to_list()` makes a list of its own of a slice. A `List<u8>` builds text: `add(str) add_char(code) str()`.
**Set** `add remove has clear len items union(s) common(s) without(s) within(s)`; `add` says whether it was new, `remove` whether it was there.
**Map** `set get has remove bump clear len pairs`, and `keys` / `vals`, which can be read but not changed directly. `m[k]` is the value itself, to read or to change,
and must be there; `m[k] = v` puts it there. `m[k, start]`, only at the beginning of a statement, puts `start` there first if `k` is new. Do not take a list out with
`get`, push and `set` it again: that copies the whole list each time.
**str** `len split(u8) split(str) lines trim trim_start trim_end find(str) find_from(str, at) rfind index(u8) index_from(u8, at) contains starts_with ends_with after(prefix) replace
repeat upper lower chars parse_int parse_float`. `len` and indexing count bytes; `chars()` gives Unicode code points. What may not be there is an optional:
`find find_from rfind index index_from after parse_int parse_float` (`line.after("- ") ?? line`). `lines()` and `read_line()` drop the end of a line, `\r\n` too.

### std/json

```
struct Item { id: i64, name: str, tags: List<str>, note: ?str }
let text = to_json(item)                      // any struct, list, map, optional or enum, without private fields
match read_json<Item>(text) { .Ok(x) => use_it(x), .Err(e) => print(e) }   // e: line, column, what, and in which field
let maybe = from_json<Item>(text)             // ?Item, without the reason
let any = from_json<Json>(text)!              // when the shape is not known: Null Bool(b) Int(i) Num(f) Str(s) Arr(list) Obj(map)
let n = any.get("items")!.at(0)!.as_int() ?? 0      // also as_str as_num as_bool len
```

These need `use "std/json"`. A missing optional field is `none`, a missing field with a default in its `struct` has the default, any other missing field is an error; unknown fields are ignored. `pretty_json(text)`.
What JSON does not have becomes something else: a float that is `nan` or infinite is written as `null`, bytes that are not UTF-8 as the character U+FFFD. More than 200 levels are not read.
`Store.save` gives `false` for all three instead of saving what does not come back.

### std/mcp

Tools for AI agents (Model Context Protocol, over standard input and output). `fang new --mcp DIR` starts one. A tool is a function that takes a struct; the agent sees the types, defaults and comments of its fields:

```
use "std/mcp"
struct Add {
    a: i64             // the first number
    b: i64 = 1         // what to add to it
}
fn add(x: Add) -> Result<str, str> { return .Ok("{x.a + x.b}") }
fn main() { serve_tools("numbers", "1.0", [tool("add", "Adds two numbers.", add).read_only()]) }
```

- `.Ok(text)` is the answer, `.Err(why)` an error that the agent can react to; so are arguments that do not fit. `tool(name, about, |a: Add| ...)` takes lambdas that hold something, too.
- `.read_only()`, `.harmless()` (only adds), `.repeatable()`, `.closed()` (this computer only) are hints for whoever approves the use of a tool. Nobody checks them: `fang audit` is what can be relied on.
- What tools `print` goes to standard error. Programs that a tool starts with `run_process` would write into the protocol: use `run_capture`.
- A tool that traps gives an error, and the server starts again from the beginning. Under `--allow` and on Windows it ends after that answer, and the client starts it again.
- `answer_tools(tools, message) -> ?str` answers one message without a process, for tests. `json_schema(x)` is the JSON Schema of what `read_json` takes for the type of an optional `x`.
- It speaks the protocol of 2026-07-28 and the older ones since 2024-11-05. Tools with text answers only: no resources, prompts, pictures or HTTP. This module is young and may change with the protocol.

### std/regex

```
let mail = must(regex("(\\w+)@(\\w+[.]com)"))         // Err says what is wrong with the expression and where
if mail.has(text) { ... }
if let m = mail.find(text) { print("{m.text} {m.group(1)!} {m.from}..{m.to}") }     // a group that took no part is none
for m in mail.find_all(text) { ... }
mail.replace(text, "$2: $1")                          // $0 all of it, ${name} for (?<name>...), $$ a dollar
mail.replace_with(text, |m| m.text.upper())
must(regex("\\s*,\\s*")).split("a , b,c")
```

Searching takes time in proportion to the text, whatever the expression, also with `find_all`, `replace` and `split`, so expressions and texts of strangers are safe there. Only a loop
of your own around `find_from` is many searches: with an expression like `a(.*z)?` each may go to the end of the text, so take `find_all`. The price: no
backreferences and no lookaround. In a string of Fang a `\` is written `\\` and a `{` is written `\{`: `"\\d\{4}"`. Known are `. [a-z] [^a-z] \d \w \s \D \W \S \b \B ^ $ | ( ) (?: ) (?<name> )`,
`* + ? {2} {2,} {2,5}` (with `?` behind them: as little as possible) and the letters `(?i)`, `(?s)`, `(?m)` at the beginning or as `(?i: )`.
Characters are those of UTF-8; `\w \d \s \b` and `(?i)` know the letters and digits of ASCII only. `$` is the very end of the text, also if a line break stands before it.
`regex_escape(text)` makes text stand for itself.

### std/zip

```
let small = gzip(text)                                // also zlib(text) and, without anything around it, deflate(text)
match gunzip(small, 50_000_000) { .Ok(t) => use_it(t), .Err(e) => print(e) }      // unzlib, inflate: never more than so many bytes
let ok = write_file("a.zip", must(zip([ZipFile{name: "notes/a.txt", data: "hello", modified: now()}])))
for f in must(unzip(read_file("a.zip")!, 100_000_000)) { print("{f.name} {f.data.len}") }
let sum = crc32(text, 0)                              // the second argument: the sum of what came before; adler32(text, 1)
```

The limits are there because a small file can unpack to an enormous one. `unzip` refuses archives with names that lead out of their folder (`../x`, `/x`; on Windows also `a:b`, `nul`, `x.`),
encrypted ones and a wrong checksum. `fetch` unpacks gzip by itself.

### std/http

```
use "std/http"
fn main() {
    let srv = must(listen(8080))              // 127.0.0.1 only; listen_on("0.0.0.0", 8080) for everyone, "::" with IPv6
    srv.only_hosts([])                        // and only if it is asked for as localhost or 127.0.0.1, see below
    while true {
        scratch { handle(srv.next()) }        // each request's memory is given back
    }
}
fn handle(req: Request) {                     // req.method path query headers body
    match req.path {
        "/" => { req.html("<h1>Hello {escape_html(req.query.get("name") ?? "you")}</h1>") }
        // req.address() is who asks: "203.0.113.7"; behind a proxy it is the proxy
        else => { req.error(404, "not found") }
    }
}
```

Answers: `req.reply(status, type, body)`, `html text json(value) error(status, message) redirect(to)`,
`serve_file(req, dir, path)`; before them `set_header(name, value)`, `set_cookie(name, value, seconds)`. Reading:
`cookie(name)`, `form()`, `headers.get("lower-case-name")`. `srv.wait(ms)` gives `none` when nothing came, `srv.limit_body(bytes)`
changes the largest body (10 MB). All requests that are still on their way in may take 256 MB together, or four of the largest bodies; what is too much then gets a 503.
`srv.limit_unread(bytes)` changes how much of the answers may wait in memory for clients that do not read them (a quarter of the computer's memory; say less in a small container). `srv.compress()` packs texts of 1 KB to 1 MB for browsers (leave it off where an answer holds a secret next to text that others choose). Text: `escape url_encode url_decode parse_query content_type`.
For https without a proxy in front, see `std/https`.

A server that listens on 127.0.0.1 should say `srv.only_hosts([])`. Any page in the browser of this computer can let its own name lead to 127.0.0.1 and then read all answers of the
server ("DNS rebinding"). With it only requests for `localhost`, `*.localhost`, `127.x.x.x` and `[::1]` are answered, others get a 421: also those for the address that this computer has in its network, unless you name it. Behind a proxy that hands the name of the site on, give that name: `srv.only_hosts(["shop.example.org"])`.
The server does not do this by itself, because programs that are asked under other names, from a hosts file for instance, would stop working.

Handlers run one after another, so they can change `db` and variables without locks. Anything slow (passwords, `fetch`, `run_capture`,
long computations) belongs in `work`, which runs beside the server while others are served:

```
let hash = req.work(|| hash_password(form.password)) else { return }       // the first time: `none`, return without answering
let ok = db.save("user:{form.name}", User{name: form.name, password: hash})   // the request comes again with the result
```

The handler runs from the top again for each `work` that finished, so what comes before it is checked again; `req.again()` tells the
second time, for what must happen only once. Several calls in a row are fine, but make the same ones in the same order each time.
The lambda runs in a copy of the program: it sees everything and gives back only its result, any value with a JSON form. It cannot answer the
request or change a store. `srv.limit_work(jobs, seconds)`: how many at a time (64, more wait) and how long each (60 s, then the client gets 504).
Variables made inside the `scratch` of the loop are gone after the request. What the server has to remember, such as jobs or who is there,
belongs in a store: `open_store(file)`, or `memory_store()` if a restart may forget it.

On Windows such a copy can compute and use files, but neither the network nor other programs: at the first try it gives up, and `f` runs again
in the server while the others wait.

Live pages: `req.accept()` turns the request of `new WebSocket("/chat")` into a lasting connection. What the page sends then comes from
`next` like any request, with the same path, query, headers and cookies, and needs no answer:

```
match "{req.method} {req.path}" {
    "GET /chat" => { req.accept() }                              // ?Socket: none if refused (another site, no WebSocket)
    "MESSAGE /chat" => { srv.broadcast("/chat", req.body) }      // to everyone at this path; "BYTES" if it was binary
    "CLOSE /chat" => { db.remove("name:{req.socket().id}") }     // told once, whatever ended it
    else => { req.error(404, "not found") }
}
```

A `Socket` has `id`, `send(text)`, `send_bytes(data)` (false if it is gone) and `close()`; `req.socket()` is the one a message came from,
`srv.socket(id)` one by its number, `srv.sockets(path)` all. Keep what you know about each in a `memory_store()` under its id. `work` works
for messages too. Sending never waits: a page more than 16 MB behind is dropped. `accept_any` also lets pages of other sites in.
`examples/chat` is a complete one.

A trap in `work` gives that request 500 (a WebSocket is closed) and nothing else happens. A trap in a handler itself also gives 500, and then the program
starts again from `main` in the same process, with the port open all the time: variables and `memory_store` begin empty, a store on
disk is as it was, other open connections are cut. On Windows the program starts again as a second process,
which the first one waits for. With `--allow` it ends instead: let systemd or similar
restart it.

### std/https

```
use "std/https"
let srv = must(listen_tls_on("0.0.0.0", 443, "fullchain.pem", "privkey.pem"))     // the rest is as with std/http
```

The files are what certbot, acme.sh or `openssl` write; a renewed certificate is used within a minute, without a restart. The key may be
P-256 (by far the fastest), P-384, or RSA from 2048 bits. TLS 1.3 only, which every browser has had since 2018. WebSockets work too
(`wss://`), and cookies are marked `Secure`. Whoever comes with plain http is told to use https. `listen_tls(port, ...)` is for this
computer only.

### std/acme

```
use "std/acme"
let srv = must(listen_auto("0.0.0.0", 443, ["example.org", "www.example.org"], "data/certs"))
```

Gets the certificate by itself from [Let's Encrypt](https://letsencrypt.org) and renews it in the last third of its life, without certbot or a
restart. The names must lead to this computer, and port 443 must be open to the world (port 80 is not needed; a proxy that ends TLS in
front of it does not work with this). The folder keeps the keys: only this user can read them. In the first seconds, until the certificate is
there, browsers warn. If it does not work, the reason is printed and it is tried again later, less and less often. By using it you accept the
authority's terms. For trying things out set `ACME_DIRECTORY=https://acme-staging-v02.api.letsencrypt.org/directory`. Linux and macOS;
no names with `*`.

### std/store

```
let db = must(open_store("data/app.db"))      // one file; memory_store() for tests
if not db.save("user:{id}", user) { ... }     // any value that has a JSON form
let u = db.load<User>("user:{id}") else { return }    // none if it is not there; a value of another shape stops the program
for k in db.keys("user:") { ... }             // sorted; takes only as long as there are such keys
let k = db.first("job:")                      // the first of them, or `none`; also last(prefix), count(prefix)
let page = db.keys_from("user:", from, 20)    // up to 20 of them, beginning with `from` or the next after it
let id = db.next_id("user")                   // 1, 2, 3, ...; never again the same, also after a restart
db.remove("user:7")
```

`put` and `get` store plain text. Everything lives in memory and every change is appended to the file with a
checksum. If the program is killed, nothing written is lost. `db.sync()` also protects against a power cut, and takes
as long as the disk needs. One program at a time can open a file. A last write that a crash left unfinished is cut off when the store is
opened next, and its bytes are kept in `app.db.lost`; damage anywhere else is an `Err` and changes nothing.
`put`, `save` and `remove` give false when the change could not be saved: check it where it matters. `save` also does so for a `str` that is not UTF-8,
which JSON cannot hold: keep bytes with `put`, or as `base64(bytes)`. `db.keys("")` also lists the
counters of `next_id`.

The keys are in the order of their bytes, so a number in one wants leading zeros: `job:{id:08}`. Then a store is also a queue, `first` and
`remove` take a millionth of a second each, however long it is.

Changes that belong together go into a batch. All of them are saved or none, also when the program is killed in between:

```
var b = db.batch()
b.save("order:{id}", order)                   // also put(key, text) and remove(key)
b.save("product:{p.id}", p)
b.remove("cart:{who}")
if not b.commit() { ... }                     // false: nothing was changed
```

The store shows the changes only after `commit`; a batch that is never committed is forgotten.

On a full disk `put`, `save` and batches that add something give false, while `remove`, batches that only remove and `next_id` go on
working: the store sets some room aside for them (64 KB and the size of the largest value). The room of removed and replaced values
is used again. That needs a file system like ext4, xfs or tmpfs; on others, a full disk also stops removing. A file on a full disk
can look much larger than what it takes (`du` shows the real size); it is rewritten once there is room.

### std/fetch

```
var h = Map<str, str>{}
h.set("Authorization", "Bearer {env("API_KEY")!}")
match fetch(Call{url: "https://api.example.com/v1/items", headers: h, body: to_json(item)}) {
    .Ok(a) => { if a.status == 200 { print(a.body) } }
    .Err(why) => print(why)
}
```

Calls other servers over http or https; nothing needs to be installed. `method` and `seconds` (30) are optional. The answer has `status`,
`kind`, `headers` (names in lower case), `location` of a redirect (not followed) and `body`. A proxy named in `https_proxy` or `http_proxy`
is used. `seconds` is the limit for the whole call, however slowly the other side sends. An answer of more than 256 MB is an error; `stream`
has no such limit.

Answers that come bit by bit, as language models and other live services send them:

```
let s = must(stream(Call{url: url, headers: h, body: question}))      // returns as soon as the headers are there
while let e = s.event() { write(e.data) }                             // server-sent events: kind, data, id
if s.failed() != "" { ... }
s.close()
```

`s.line()` gives line after line instead, `s.read()` whatever has arrived. `seconds` is then the limit for each wait.

### std/live

```
let ws = must(join("wss://example.org/chat"))        // join_with(Call{...}) to send headers
ws.send("hello")
while let m = ws.read() { print(m) }                 // none: it is over; ws.failed() says why
ws.close()
```

The client end of a WebSocket. `wait(ms)` gives up after a while (`is_open()` tells if there may be more), `send_bytes` and `was_bytes()` are for
data that is not text. Signs of life are asked for and given while you wait. Messages up to 16 MB.

### std/collections

```
use "std/collections"
var q = Deque<Job>{}                     // push pop push_front pop_front first last get(i) set(i, x) len() items() clear
var h = heap<Job>(|a, b| a.cost < b.cost)   // push, pop (the first one in this order), first len() items() clear
var m = Sorted<str, i64>{}               // a map in the order of its keys, which must be numbers or texts
m.set("fig", 2)                          // get has remove len() clear, as in a Map
for e in m { print("{e.key} {e.val}") }  // in order; first() last() at_least(k) at_most(k) give such an entry or none
for e in m.range("a", "g") { ... }       // "a" <= key < "g"
```

`Deque` and `heap` are quick at their ends, `Sorted` finds, adds and removes in a few steps however large it is. All three are values, as
lists are: an assignment gives an independent one, `==` compares what is in them, and they can be printed and given to `to_json`.

### std/args

```
struct Options {
    limit: i64          // how many lines to show
    dry_run: bool       // only say what would happen
    since: ?str         // leave out what is older
    tag: List<str>      // may be given more than once
    rest: List<str>     // files to read
}
let o = read_args(Options{limit: 20}, "Shows what happened.")
```

reads `prog --limit 5 --dry-run --tag=a --tag b file.txt`. What `read_args` is given holds where nothing else is said; `--help` shows it with the
comments, and a mistake ends the program with a message and code 2. Fields are numbers, `str`, `bool` (`--no-dry-run` switches it off), enums without
values, and `?T` and `List<T>` of these. A name of one letter gets one dash: `-n 5`. `rest` takes the words that are no option, and all after `--`; without
such a field they are a mistake. `parse_args(start, words)` gives a `Result` instead and never ends the program.

For a program with commands, such as `queue serve --port 80` and `queue add ...`:

```
match read_command([["serve", "Runs the server."], ["add", "Adds a job."]], "A queue of jobs.") {
    "serve" => { serve(read_args(Serve{port: 8080}, "Runs the server.")) }      // reads what stands behind the command
    else => { add(read_args(Add{}, "Adds a job.")) }
}
```

The Tab key: `queue --completions bash` (or `zsh`, `fish`) prints what the shell needs, for example `eval "$(queue --completions bash)"` in `~/.bashrc`. It then
offers commands, options and the values of enums by asking the program itself, so nothing has to be kept in step by hand.

### std/work

```
use "std/work"
let pages = at_once(urls.len, 8, |i| page(urls[i]))      // f(0), f(1), ...: eight at a time, the results in order
var w = start(|| slow_report(year))                            // goes on beside what follows
if let r = w.wait() { print(r) }                               // also w.ready(), w.stop()
```

For things that take time: downloads, other programs, long computations that differ from each other. Each runs in a copy of the program as it is at that
moment: it sees everything, may print and use files and the network, and gives back only its result, any value with a JSON form. What it changes in variables, the
others do not see. A result is `none` if its copy crashed. For computing on a list `par for` is faster, it needs no copies. On Windows a copy
cannot use the network or start programs; then `f` runs in the program itself, one after the other. In a web server use `req.work`.

### std/crypto, std/random, std/time, std/fs, std/growing, std/csv

- crypto: `sha256 sha384 sha512 hmac_sha256(key, data) hash_password check_password(password, stored) same_secret hex from_hex base64
  from_base64`; `encrypt(key, data)` and `decrypt(key, sealed)` (`none` if anything was changed) with a key of 32 bytes (more or fewer stop the program) from
  `random_bytes(32).str()`; `seal` and `unseal` are the bare ChaCha20-Poly1305 for protocols; `wipe(mut key)` overwrites a key that is not needed any more, see [below](#secrets-in-memory)
- random: `random_token(n)` and `random_bytes(n)` for secrets; `rng(seed)` with `next range(lo, hi) float chance(p)`, and `shuffle`, for everything else
- time: `now()` in seconds, `now_ms sleep_ms date_of(seconds) parse_date(text)`; a `Date` has `year month day hour minute second`, `d.seconds()`, `d.weekday()` (0 is Monday), and prints as `2026-12-25T23:59:59Z`; all in UTC. What the clocks here show: `local_zone().text(now(), "D MMM YYYY, hh:mm")`; `zone("Europe/Berlin")` is
  another one, or `none` (Windows knows no names); `z.offset(seconds)` is how far it is ahead of UTC, `z.seconds(date)` the moment at which its clocks show a date. `parse_date` reads this
  form, also without the time; `parse_date_as(text, "DD.MM.YYYY")` and `d.format("D MMM YYYY, hh:mm")` any other: `YYYY MMM MM M DD D hh mm ss`, and the rest stands for itself
- fs: `exists is_link make_dir remove_dir replace_file` (old or new content, never half), `full_path(path)`;
  `file_info(path)` gives `size`, `modified` (seconds since 1970), `modified_ms` and `is_dir`, or `none`; `list_dir(path)` the bare names in a folder, sorted;
  `walk(path)` the paths of all files below it;
  `for line in open_lines(path)! { ... }` reads a file of any size line by line and needs memory for a small part of it only (see below); and
  `data_dir("myapp")`, the folder where a program keeps what belongs to its user, on each system where it should be
- growing: `Growing{}` is text that only grows, `g.add(text)`; `g.str()` is what it holds so far, without the copy that `str()` of a `List<u8>` makes
- csv: `parse_csv(text)`, `read_csv(text)` (a `Result`: refuses a text that was cut off within quotes), `csv_row(fields)`, which ends the line, too.
  `csv_rows(text, ';')` gives rows with `line` and `fields`, for messages (a `Result<List<CsvRow>, str>`); `csv_between(text)` guesses what stands between the fields; `csv_line(fields, ';')`. Empty lines are left out;
  `csv_reader(path)` reads a file of any size row by row, also where a field in quotes goes over several lines

```
let rows = csv_reader("sales.csv")!           // none if there is no such file; `.between(';')` for another character between the fields
var total = 0.0
for row in rows { total += row[3].parse_float() ?? must(Result<f64, str>.Err("line {rows.line()}: no number")) }
if let e = rows.error() { eprint(e) }         // it ended early: a quote that is never closed, or a disk that failed
```

Both `open_lines` and `csv_reader` close the file at its end; whoever leaves the loop before that calls `close()`. `next()` gives one line or row, for a header: `let names = rows.next() ?? []`.

### std/net

```
let c = must(connect("example.org", 80))      // TCP; Err says why: no such name, nobody listens, no answer in time
c.send("GET / HTTP/1.0\r\nHost: example.org\r\n\r\n")
let first = c.read_line() ?? ""
while let part = c.read() { write(part) }     // none: the other side is done
if c.failed() != "" { eprint(c.failed()) }    // or this says what went wrong
c.close()
```

For any protocol: `wait(ms)`, `is_open()`, `read_most(n)`, `read_exact(n)`, `read_until(mark, most)`, `limit(seconds)` for one call (30 at first), `connect_in(host, port, seconds)`
(10), `lookup(name)`, `lookup_all(name)`. IPv4 and IPv6: all addresses of a name are tried, a silent one holds the others up for a quarter of a second. In an url an IPv6 address stands in brackets: `http://[::1]:8080/`. In a web server, talk to others inside `req.work`.

### std/tls

```
let c = must(connect_tls("example.org", 443))       // the same kind of connection, encrypted; Err if it is not really example.org
let d = try start_tls(open_connection, "db.example.org")          // for protocols that begin in the open, like PostgreSQL
```

TLS 1.3 and 1.2 written in Fang, without OpenSSL: X25519, P-256 and P-384, ChaCha20-Poly1305 and AES-128-GCM, certificates with RSA or ECDSA.
Trusts what the system trusts, or the file in `SSL_CERT_FILE`; `start_tls_with(c, host, pem)` trusts only what you give it. `new_key(256)`, `read_key(pem)`, `read_key_file(path)`, `sign(key, data)`, `key.wipe()`, `check_signature` and `x25519` can be used alone (refuse a result of `x25519` that is all zeros). An encrypted connection works only in the program that
opened it: in a copy made by `start` or `at_once` of std/work it fails, so open one there. It offers no
certificate of its own as a client, and nobody outside has examined it yet: where lives or fortunes hang on it, use a proxy with a proven library.

Whether a certificate was revoked is asked in two ways that tell nobody anything and need no network: the server may send the word of its authority along (OCSP;
a certificate that demands it is refused without it), and if [`upki`](https://github.com/rustls/upki) keeps its files on this computer, they are looked at: they
know the revoked certificates of all public authorities, as of a few hours ago. Without `upki`, a revoked certificate passes if the server keeps quiet about it, and most do.
A program that wants more says so once, before it connects; it counts for `fetch`, `pg_open` and all others that encrypt:

```
check_revocation(true)          // use "std/tls": fetch the lists of the authorities (CRL) that the certificates name; no list, no connection
check_revocation(false)         // the same, but go on if a list cannot be had: whoever can stop it on the way can also bring this about
```

It is not on by itself because the first connection takes longer, the authority sees who asks (though not for which server), and it has to be reachable: with
`--allow connect=...` name its computer as well, with port 80. The lists come over http and are signed. Where the server sends a valid word of its authority along, that is enough and no list is fetched: it may be some days old, and somebody with a stolen key will send the last good one for as
long as it counts. Fetching takes at most 10 seconds for each connection and 100 MB for each list; one is kept in
memory for up to a day (256 MB for all), and longer, but not beyond the end that it names itself, if a new one cannot be had, by each program for itself: in a server, connect once before `req.work` or `at_once` make copies of it. Certificates of authorities in between are checked
too (on Windows, where the system finds the way to the authority, only as far as the server has sent that way). Where a
certificate names no list, `check_revocation(true)` refuses it, unless it lives for a week at most. The files of `upki` cannot be read under `--allow connect` alone: add `read`, or `read=/var/cache/upki`.

### Secrets in memory

What std/crypto, std/tls, std/https, std/acme and std/postgres make of a key or password on the way is overwritten with zeros as soon as it is not needed any more, also when something goes wrong: the numbers that a private key is calculated with, the secrets of a handshake, the state
of hashes that began with a key. The keys of a connection go when it is closed. So what is left is what the program itself has:

```
var key = random_bytes(32)
let sealed = encrypt(key.str(), text)         // reads the bytes where they are, without a copy
wipe(mut key)                                 // zeros, also where an optimizer would leave them out since nobody reads them again

let k = try read_key_file("key.pem")          // `read_key(read_file("key.pem")!)` would leave the text of the file in memory
let proof = sign(k, data)
k.wipe()                                      // whoever took `k.secret` out sees zeros as well; `sign` with this key stops the program
```

`wipe` takes a list, slice or array of bytes and overwrites these bytes. It does not find copies, and these are easily made:

- A `str` never changes, so it cannot be wiped: what `read_line`, `read_file`, `env` or a form gives stays in memory until something else is written there, and so does a text that a function returns (`decrypt`, `x25519`, `key_text`). `b.str()` is a copy. Only where it is an argument of
  `hmac_sha256 pbkdf2 hash_password check_password same_secret encrypt decrypt seal unseal x25519 read_key sha256 sha384 sha512 pg_open`, and the others are plain variables or constants, the bytes are read in place.
- A list that grows leaves its old places behind. Fixed room does not: `var b = [0 as u8; 32]`, or a list that was filled once to its largest size and cleared.
- A loop that gives memory back moves what is still needed (so does `scratch`, which gives back without overwriting). Wipe before the loop ends, or make the key outside of it and leave it alone within.
- The processor's registers, and what the system writes of memory to a swap file or a core dump, are out of reach. So are copies of the process (`start`, `at_once`, `req.work`), which have all that the program had when they began.
- `sha256`, `sha384` and `sha512` by themselves wipe their buffers, but not the stack, which may keep some of what went through them last.
- A server needs its private key as long as it runs, so it is in memory then, also as the text of its file, for a start after a crash. What goes through a connection, such as a request with a password in it, is not wiped.

### std/postgres

```
use "std/postgres"
let db = try pg_open("postgres://ann:secret@localhost/shop")
let old = try db.all<User>("select id, name from users where age > $1", ["60"])     // rows as structs
let n = (try db.run("update users set age = age + 1 where id = $1", ["7"])).changed
let r = db.together(|| { ... })                                                      // all or nothing
```

A client written in Fang alone. Values travel beside the SQL as `$1`, `$2`, so they cannot change it; a missing one is `none`. `run` gives `Rows` with
`columns rows changed`. It logs in with SCRAM-SHA-256 only and wants proof that the server knows the password too. To other computers the
connection is encrypted and the certificate checked (`SSL_CERT_FILE` for your own; `?sslmode=disable` turns it off, `require` turns it on for this
computer too). A command may take 30 seconds, `db.limit(300)` allows more; after that the connection is over. In a web server, open the
connection inside `req.work(|| ...)`, so that a slow query holds nobody up.

### std/window and std/draw

```
use "std/draw"                                // brings std/window along
fn main() {
    var w = must(open_window("Hello", 800, 500))
    var x = 100
    while w.next() {                          // 60 times a second; false once the window is closed
        for e in w.events {
            match e {
                .KeyDown(k, m) => { if k == KEY_ESCAPE { w.close() } }
                .MouseDown(mx, my, button) => x = mx,
                else => {}
            }
        }
        scratch {                             // the memory of each picture is given back
            let c = w.canvas()
            c.fill(0xF6F6EE)                  // colours are 0xRRGGBB
            c.round(x, 100, 200, 80, 12.0, 0xFA5024)
            c.text(ui_font(), 20.0, x + 16, 146, "Hello", 0xFFFFFF)
            w.show()
        }
    }
}
```

One source for Linux and FreeBSD (X11, also under Wayland through Xwayland), Windows, macOS and a web page (`--target web`; Chrome or Edge 137 and
later). Nothing has to be installed. The window is a rectangle of pixels in memory, drawn by the processor.

- `w.next()` waits for the next picture, `w.wait(ms)` until something happens: use it for programs that stand still most of the time.
- `w.width height scale pixels mouse_x mouse_y seconds`. Sizes count real pixels; multiply your own by `w.scale` (2.0 on most Macs).
- Events: `KeyDown(key, mods) KeyUp(key) Text(str) MouseMove(x, y) MouseDown(x, y, button) MouseUp(x, y, button) Wheel(lines) Resize(w, h) Focus(on)`.
  Keys are `'a'`, `'1'`, `' '` or `KEY_ENTER KEY_LEFT KEY_F1` and so on; `mods.ctrl` is also the command key of a Mac. Take typed text from `Text`.
- `w.key('w')` and `w.held(1)`: is it down now? `w.capture(true)` hides the mouse and gives `MouseTurn(dx, dy)`, for games.
- `w.copy(text)` and `w.paste()` use the clipboard of the system.
- Canvas: `fill rect frame dot round circle line polygon picture text`, `clip(x, y, w, h)` for a part that nothing leaves, `png()` for a
  file (std/image reads them, and JPEG). `canvas(w, h)` makes one without a window. `fade(color, 0.5)` is see-through, `blend(a, b, t)` mixes, `rgb(r, g, b)`.
- Text: `c.text(font, size, x, y, text, color)` stands on `y` and gives the x where it ends. `font.width(size, text)`, `font.above(size)`,
  `font.below(size)`. `ui_font()` and `mono_font()` come along; `open_font(embed("my.ttf"))` reads any TrueType font. Letters are placed one
  after the other: no right-to-left scripts and no joined letters.
- There is no menu, no sound and one window for each program.

### std/image

```
use "std/image"
let photo = try read_image(read_file("photo.jpg") ?? "", 50_000_000)      // Result<Canvas, str>; at most so many pixels
let ok = write_file("small.jpg", photo.resized(400, 300).jpeg(85))
w.canvas().picture(photo, 0, 0, photo.width, photo.height)
```

- `read_image(data, most)` reads PNG (every kind) and JPEG (with one or several passes, grey, colour and CMYK) and says in words why it cannot.
  Photos stand upright, however the camera was held. A small file can claim to be huge: `most` is the limit.
- `image_size(data)` needs only the beginning of a file. `c.resized(w, h)` leaves nothing out. `c.png()` loses nothing, `c.jpeg(quality)` is small.
- A pixel is `0xTTRRGGBB`, where TT is how much one sees *through* it: 0 is solid, 255 is nothing. `picture` lets the page shine through.
- Colour profiles are not applied. No GIF, WebP or HEIC, no JPEG with arithmetic coding or 12 bits.

### std/ui

Buttons, fields, lists and dialogs in such a window. The page is described anew for each picture, and what the user does is the answer:

```
use "std/ui"
fn main() {
    var ui = must(open_ui("Tasks", 500, 400))
    var name = ""
    var tasks = List<str>{}
    while ui.next() {                         // waits until something happens
        ui.title("Tasks")
        ui.row([0, 90])                       // side by side: what is left, and 90 units
        ui.field("What is to do?", mut name)
        if ui.main_button("Add") or ui.key(KEY_ENTER, false) {
            if name != "" { tasks.push(name) }
            name = ""
        }
        for i, t in tasks { if ui.item(t, false) { tasks.remove(i) } }
    }
}
```

- Things: `title text note colored`, `button main_button`, `check(name, mut on)`, `choice(options, mut picked)` for a few and `pick(name, options,
  mut picked)` for many, `slider(name, mut value, low, high)`, `progress(part)`, `item(name, on)`, `line`, `space(height)`. What can be used
  returns true when it was just used.
- Fields: `field(name, mut text)`, `secret`, `area(name, mut text, lines)` (0 lines: the height that is left). With selection, undo, copy and paste,
  and the keys one is used to. `focus(name)` puts the keyboard there. In a `scratch` block use `entry(name, lines)` with `value(name)` and
  `set(name, text)` instead: texts from outside cannot be changed there.
- Places: `left(w) right(w) top(h) bottom(h)` take a strip of the window, `rest()` is what remains. Each scrolls if it holds too much. `row([0, 80])`
  puts the next things side by side. Sizes are units of 1/96 inch or so, whatever the screen.
- `dialog(title, width)`: what follows stands in front, and the rest is quiet until the page is described without it.
- Files: keep a `var files = FileChoice{}`; `files.open("")` or `files.save("letter.txt")` when a button was pressed, and at the end of the page
  `if let path = ui.file(mut files) { ... }`. It asks before it gives back a file that exists already.
- Long lists: `let v = ui.visible(count)`, then only `item`s `v.from..v.to`. A million lines cost no more than thirty.
- `paint(height)` gives a canvas and a place in it to draw into yourself; `over clicked clicked_right` ask about the thing before.
- `key('s', true)` is Ctrl+S, on a Mac also Command+S. `again(ms)` asks for a new picture even if nothing happens, `close()` ends the loop.
- `look(dark_look())`, or a `Look` of your own: colours, size of the text, corners.
- The same name twice on a page is fine. Tab and Shift+Tab go from one thing to the next, space and Enter press it.

Tests need no window: `test_ui(w, h)`, then `press("Add")`, `enter("What is to do?", "Sleep")` and `page()`, which is the page as text
(`field What is to do?: Sleep`, `button Add`). [examples/notes](../examples/notes) is an application with such a test.

Screen readers see nothing of it, there are no right-to-left scripts, and no native menus; the file dialog is its own.

## Tests

```
test "addition" { assert 1 + 1 == 2 }
```

`fang test FILE` runs them all, also after one has failed, and lists those that failed at the end; `--only NAME` runs those with NAME in
their name. When `assert a == b` (or `!= < <= > >=`) fails in a test, it says what both sides were, or the text behind the comma if there is one. A test that ends the program with
`exit` has not passed.

`fang build FILE` takes its time (seconds) for a fast program; `fang build --dev`, `fang run` and `fang test` take milliseconds, for trying things.
`fang build -g FILE` makes a program for gdb, lldb or an editor's debugger, with your lines, variables and fields. It is not optimized.

## Other systems

```
fang build --target windows-x64 app.fang      # app.exe
fang build --target web app.fang              # app.html: one page that runs the program
```

Targets: `linux-x64 linux-arm64 linux-riscv64 macos-arm64 macos-x64 windows-x64 windows-arm64 freebsd-x64 wasm web`. Building for a
system other than your own needs [zig](https://ziglang.org/download) in PATH, which brings every C library. `platform()` says where a
program runs: `"linux-x64"`, `"windows-x64"`, `"wasm"` and so on. `fang test --target NAME FILE -o OUT` builds the tests to run there.

`fang release app.fang` builds for Linux, macOS and Windows at once and packs each into `dist/`, with `README.md`, `LICENSE` and what `--with FILE` names, and
a `SHA256SUMS`; the same source gives the same files. `--url https://...` says where you will put them, and adds an `install.sh` for that address which checks
the sums: people install with `curl -fsSL https://.../install.sh | sh`. `--target NAME`, as often as needed, picks the systems.
The language and `std/` are the same everywhere, except:

- The millisecond compile is for Linux on x86-64. Elsewhere `run` and `test` go through clang or zig,
  and take a second or so (with zig, the very first build of each kind takes up to a minute).
- The kernel lock behind `--allow` is Linux only. With `run` or `c` there is none: it would hold for the started program, too. Elsewhere it is checked while compiling, and the compiler says so. `hunt` skips
  functions that touch files, programs or the network there.
- Making room in a store on a full disk works on Linux only.
- `wasm` is WASI preview 1, for node, wasmtime and others; `web` keeps files in memory until the page closes. Neither has a web server, other programs or `fetch`, and memory ends at about 1 GB. A store does not notice a second
  program that has it open.
- `par for` runs on one thread for `wasm`. For `web` it uses up to 16, if the server sends the page with the headers `Cross-Origin-Opener-Policy: same-origin` and
  `Cross-Origin-Embedder-Policy: require-corp`: browsers share memory between threads only then. The threads share another 1 GB. Without the headers, from a file, or if
  the page was not built with zig, one thread does it, with the same results. One thread also does the loops that may read files, because only the first one has them. Where headers cannot be set, a service worker can add them, see `examples/voxel/sw.js`.
- Paths may use `/` on Windows too. `serve_file`, `make_dir` and the rest take both.

## Packages

```
fang add github.com/someone/colours           # newest; or @v1.2, @BRANCH, @COMMIT; a second word chooses the name
fang add                                      # get everything listed, for example after cloning a project
```

A package is any git repository with a `lib.fang`. It lands in `vendor/NAME`, and `fang.pkgs` keeps its name, address and exact commit:
commit that file and leave `vendor` out of git. `use "pkg/colours"` reads its `lib.fang`, `use "pkg/colours/hsl"` its `hsl.fang`. Packages
that a package needs come along; if two want different versions of a third, the one listed first is used and you are told.

All names of a package are visible. If two packages define `parse`, each keeps using its own, and elsewhere they are
`parse__colours` and `parse__shapes` (`-` in a package name becomes `_`); a name of your own wins over a package's in your files. The library's names
are not taken either: define your own `sum` or `Server` if you like, the library goes on using its own (for a package's, write `sum__colours`).
`fang add` says what each package may touch (files, the network, other programs, C), and with a new version what it may now touch that it could
not before. It goes by the names in the source, so it may say too much. `fang audit FILE` lists what a program really can do with everything it
uses. `embed` in a package takes only files of that package.
`fang test` runs only your own tests.

`fang build --locked FILE` (also `run`, `check`, `test`) refuses a package that is not in `fang.pkgs`, is at another commit, or has a file that differs from that commit. Use it where
you build what you hand out.

## Calling C

```
extern "sqlite3" {                                         // a library; also "libx.so.0", "framework:Cocoa", or "code.c" next to this file
    fn sqlite3_libversion() -> str
    fn open(path: str, mut db: Db) -> i32 = "sqlite3_open"     // `mut` passes an address; `= "..."` gives the name in C
    fn Db.close(self) -> i32 = "sqlite3_close"
    fn total(xs: []f64, n: i64) -> f64 requires n <= xs.len    // a slice passes the address of its first element
}
struct Db { handle: i64 }                                  // a struct of one i64 holds a pointer
```

`fang bind HEADER LIBRARY -o FILE` writes all this from the header of a library: every function, struct and constant, in a moment.

```
$ fang bind cairo.h cairo -o cairo.fang         # names stay as in C, types begin with a capital: `cairo_t` is `Cairo_t`
$ fang bind mylib.h ./mylib.c -- -Iinclude      # what follows `--` is for the C compiler
```

`use "cairo"`, and call it. The C compiler compares every struct and every constant with what was written. Look through the result: C does not say
whether a pointer leads to one thing or many, so the names of the parameters decide, and you may know better.

Numbers, `bool`, `str` (copied, with a zero at its end), plain structs, slices of plain data, and functions that take nothing along
can be passed. An empty slice is NULL, and so is `none` for a `?str` or a `?fn(...)`. For functions that take any number of arguments write a `...`
and behind it what you pass, once for each way: `fn log_two(how: str, ..., a: i64, b: f64) = "log"`.
A `char *` comes back as `str`, or `?str` if it may be null; the text is copied. `std/c` reads and writes memory behind a pointer
that is in an `i64`: `c_text(p)`, `c_bytes(p, n)`, `c_read(p, mut list)`, `c_write(p, list)`, `c_address(list)`, `c_new(n, size)`, `c_free(p)`. The compiler cannot check that
the declaration matches the C function: a wrong one can do anything. `fang audit` shows every use, and `--allow` refuses them without `c`.
Such programs always go through clang or zig, and do not work for `web` and `wasm`. Extra options for the C compiler: `FANG_CFLAGS`.
`examples/sqlite` is a complete binding.
In such a program structs of numbers lie in memory as in C, field after field, and an enum without values is an `int`. Everywhere else the compiler chooses the order that takes the least room.

## Libraries for other languages

```
export fn mean(xs: []f64) -> f64 {
    var t = 0.0
    for x in xs { t += x }
    return if xs.len == 0 { 0.0 } else { t / xs.len as f64 }
}
```

```
$ fang build --lib fast.fang -o fast                  # libfast.so (macOS libfast.dylib, Windows fast.dll), fast.h and fast.py
$ fang build --lib --target wasm fast.fang -o fast    # fast.wasm and fast.js
```

`import fast` in Python and `fast.mean([1, 2])` works, with nothing to install; so does `import { mean } from './fast.js'` in Node and in a page, and `fast_mean(xs, n, &result)` in C and
whatever can call C. `export` means this only in front of a `fn` at the start of a line; in programs the function is one like any other. Comments above it go along into the wrappers.

What can go in and out:

| Fang | Python | C | JavaScript |
| --- | --- | --- | --- |
| `i8` to `i64`, `u8` to `u64` | `int` | `int8_t` to `uint64_t` | number, or BigInt if a number would not be exact |
| `f32` `f64` `bool` | `float` `bool` | `float` `double` `bool` | number, boolean |
| `str` | `str` | `const char *` and a length | string |
| `[]f64` and so on, only in | list, `array.array`, NumPy array, `bytes`: what has the right numbers side by side is not copied | pointer and length | array or typed array, copied |
| `[mut]f64` and so on, only in | the same without lists: the library writes into it | pointer and length | typed array, copied there and back |
| `List<f64>` and so on, only out | `list` | pointer and length, to be given to `NAME_free` | typed array |
| `?T` of all these | `None` | null pointer, `has_result` | `null` |

Anything else is a compile error that says what is possible. For more, pass text, JSON for example.

Arguments are checked before the call: the range of numbers, the UTF-8 of a text, lengths and addresses, `requires`, and that what is written overlaps nothing else. In C a wrong pointer stays a wrong pointer.

A trap ends the call, not the program around it: Python gets a `FangError` and JavaScript too, C the code `NAME_FAILED` and the reason from `NAME_error()`. So do `panic`, `exit`, no more
memory, and a recursion that goes too deep. The next call begins anew. What a `[mut]` slice holds after a trap is what had been written until then (in JavaScript it is as before the call).
Nothing stays from one call to the next: all memory of a call is given back when it ends. Files that were open at a trap stay open until the host ends.

Any thread may call, but one call runs at a time and the others wait; Python's other threads go on meanwhile. Do not change an array from another thread during a call. `par for` uses all processors, for `wasm` one.
A library leaves the signals, the standard streams and the locale of its host alone, and different libraries do not meet, also if their functions have the same names.
What it prints goes to the real standard output, past a replaced `sys.stdout`. Environment variables are those of the first call.

A library cannot start programs, open ports or windows, or read standard input; for `wasm` there are no files either. `--allow` is checked while compiling and nothing more: the kernel's lock would hold for the
host, too. `fang audit FILE` takes a library as well. `fang run` and `fang test` need no `--lib`; `main` is not needed for a library, and ignored.

A library is made for this computer's processor. To hand it out, build with `--generic`; with `--target linux-x64` and zig it runs on every Linux with glibc 2.28 (2018) or later. The Python wrapper needs CPython 3.8 or later.
`examples/library` shows all this, with measurements: a call from Python costs about a microsecond, so let one call do much.

## Building an app

`fang new myapp` makes a web app with accounts, sessions, a JSON API, a page and storage to start from, with tests and
notes on putting it on a server. `fang build main.fang -o app` gives one static file that needs nothing installed (unless it calls C);
`embed("page.html")` puts files inside it. `fang fmt FILE` tidies the layout. `fang lsp` is the language server for editors, see `editors/README.md`.

## Errors for programs

`fang check FILE --json` prints one JSON object per error: `code`, `at`, `message`, `fix`. `fang test FILE --json` prints one per test: `test` and `status` (`passed`,
`failed`, `ended` if the test ended the program, `unknown` if the program was killed before); what the tests print themselves goes to standard error.

## What you can rely on

**From 1.0 on**, a program that `fang check` accepts with one 1.x is accepted with every later one and does the same.
What changed is listed in [CHANGES.md](https://github.com/samer2373/fang/blob/main/CHANGES.md).

What that covers:

- The language as this guide describes it, and which programs are accepted. More may be accepted later, never fewer.
- Names, parameters, defaults and results of everything public in `std/`. What begins or ends with `__` is not public.
- What is kept for long: the file of a `Store`, the JSON that `to_json` writes, what `hash_password` and `encrypt` give (a later version still reads it), `fang.pkgs`.
- The text that `print` makes of a value, the order of a map or set (as put in; `remove` moves the last one into the gap), the numbers that `rng(seed)` gives.
- The commands and options of `fang`, exit codes, and the fields of `--json`; there may be more fields. A trap (index, overflow, `none!`, a shift too far, a broken contract, `panic`)
  always ends the program with exit code 101 and never goes on with a wrong value; `std/http` answers the request with 500 first and starts the server again.
- The order in which things run: operands and arguments from left to right, the value of an assignment before its place, in `xs[f()]` first the index; in `m[key, start]` `start` is
  worked out also if the key is there.
- New names in the library never take over yours: your functions, types, constants and methods come first in your files, also where a later version has one of the same name. New words of the
  language will only be words where nothing else could stand.
- The same source, compiler and target give the same C text and, with the same C compiler, the same program.

What may change within 1.x:

- **Young modules**: `std/ui`, `std/window`, `std/draw`, `std/image`, `std/tls`, `std/acme` and `std/postgres` may still change where use shows that they have to, never without a line in CHANGES.md.
  `std/compiler` is there for the compiler itself.
- A program that is accepted by mistake: one that breaks memory, or that this guide says is an error. If something has to mean something else because it was wrong or not safe, CHANGES.md says so at the top.
- The wording of messages, and warnings: there may be new ones. `hash(x)`, addresses, how much memory and time something takes, the text of the generated C, what a debugger or profile shows, when `par for`
  runs what, and the last digits of a floating-point sum in a `par for` or with `--fast-fp`.
- Which old systems are supported: a system that its maker has given up may be dropped.

Good to know: a `Store`, `Server`, `Connection`, `Live`, `Regex` and the like stand for one thing outside of the variable, so two copies of the variable are the same store. Everything else is a value of its own.
