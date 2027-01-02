# Changes that may concern your programs

## 1.3.0

Nothing to change in your programs: what 1.0 accepts, this version accepts. Results that are different now were wrong, or depended on chance:

- `mono_font()` stopped every program in development builds ("this font is not open"), since 1.0. `ui_font()` could be lost in a program that is also a web server.
- `a.union(b)` changed `a`, and `a.has(x)` could stop the program afterwards.
- `m[f(mut m)]` reads the map after `f` has run, so it also finds keys that `f` added.
- `show(xs[0..3], grow(mut xs))` no longer depends on how much room the list had: the slice shows what was written until the list grew. A loop that grows a long list in this very way in each round is slower, as the list then moves each time.
- A `Map` written as its two lists stops at once if their lengths differ, and its keys are found.
- `pbkdf2` and `check_password` run in `par for` again, as in 1.0.
- `fang profile` on Linux for arm64 counted up to a tenth of the time as outside of the program.

Safer:

- Keys, passwords and what is made of them are overwritten in memory once they are not needed any more: in std/crypto, std/tls, std/https, std/acme and std/postgres, also when something fails. New: `wipe(mut bytes)`, `key.wipe()` and
  `read_key_file(path)`. The guide says what they cannot reach (*Secrets in memory*).
- TLS connections notice revoked certificates: the server's stapled OCSP answer is checked, a certificate that demands one is refused without it, and the files of [`upki`](https://github.com/rustls/upki) are used if they are on the computer.
  `check_revocation(must)` also fetches the authorities' lists (CRL), for servers and the authorities in between. Without any of these, a revoked certificate still passes.
- `srv.only_hosts(names)` refuses requests for other names with 421, so that no web page can reach a server on your computer through a name of its own (DNS rebinding). `fang new` writes it; add it to servers that listen for this computer only.
- `find_all`, `replace` and `split` of std/regex take time in proportion to the text, for every expression.
- `fang bind` leaves out macros that double each other, and limits the time and memory of the C compiler.
- Signing with an RSA key took a step less for each secret number of the key that begins with a zero byte, as about one key in a hundred has one. Now every key of one size takes the same steps.

Faster:

- A `match` whose arms do nearly the same (`x += 1`, `x -= 1`, `y += 1`) looks up what differs instead of jumping: 4 to 6 times as fast in small loops where the next arm cannot be guessed, and a little slower where it can.
- Short functions whose loops run as often as a parameter says are written into the few places that call them: small matrices and layers of a neural network.
- Loops that allocate only in some branches ask only there whether memory is to be given back.
- SHA-256 and similar loops that turn their state take about a quarter less time. Sums with one small side need one instruction for the overflow check instead of three.
- Lists and slices of whole numbers and bools are compared as memory, up to five times as fast.
- Maps of numbers use their old slots again when they grow, and loops return unused pages to the system.

For people who examine Fang: [SECURITY.md](SECURITY.md) says how to report a hole, [docs/REVIEW.md](docs/REVIEW.md) what is promised, which code it rests on and where to begin.

## 1.2.0

Nothing to change in your programs: what 1.0 accepts, this version accepts, and it does the same, but for a few results that were wrong or never had a meaning:

- A decimal of type `f32` (written in a program, from JSON, or an option) was rounded twice, and could end up beside the nearest value.
- The order that `sort_by` or a key with several parts gives to data with NaN in it may be another one. `sort` and `sort_by_key` with one number put NaN where they did.
- `f64_bits`, `f32_bits`, `hash` and `sorted` see one and the same default NaN, however it came about.
- After `let v = o.r`, a call `f(v, mut o.r)` could show `f` the changed list. It gets the earlier one.
- What is refused for safety, see below: odd archives, packages with links in them, types of more than 2 GB, some arguments for `.bat` files.

For more kinds of programs:

- `export fn` and `fang build --lib`: call Fang from Python, C and, with `--target wasm`, JavaScript. Mistakes become exceptions or error codes, and the host goes on. See `examples/library`.
- `fang release app.fang` packs a program for Linux, macOS and Windows, with checksums, and with `--url` a script that installs it.
- Programs that use `std/args` offer commands, options and values to the Tab key: `prog --completions bash` (or `zsh`, `fish`).
- `fang new --mcp` and `std/mcp`: servers with tools for AI agents. `--allow read=DIR`, `write=DIR` and `connect=HOST:PORT` hold any program to a folder, a file or a computer, and
  `--env` takes environment variables away. `fang run -` reads the program from the input.
- `open_lines(path)` and `csv_reader(path)` read files of any size in little memory; `for` goes over everything that has a `next` method.
- Ready-made compilers for five systems, and a script that installs them.

Safer, found by a round of attacks on our own code:

- The web server refuses line feeds, NUL and other control characters in lengths, chunk extensions, trailers and addresses, which a proxy in front might read differently. Nothing is read after a `CONNECT`.
- Unfinished WebSocket messages share a limit of memory (256 MB, or four of the largest allowed), and so do answers that nobody reads (a quarter of the computer's memory; `srv.limit_unread(bytes)`).
- `fetch` refuses answers whose lengths contradict each other, and addresses with a `\` where the server is named.
- Time in proportion to the input, whatever a stranger sends: `find`, `rfind`, `split` and `replace` with texts made to be slow, not-a-number as a key of a `Map`, numbers with very many
  digits, regular expressions full of empty groups, and long rows or lines from a pipe.
- `unzip` refuses archives that two programs could read differently: two ends that differ, another name in front of the data, more files than it says.
- Postgres: a command and its values may have 1 GB at most, notices are not kept in memory, and a second login step is refused.
- JSON errors stay short, however long the names are. `image_size` gives `none` for a PNG with a size that PNG does not allow.
- A store file made to do harm is refused as damaged. `replace_file` and stores follow no links under their temporary names, and `.lost` files are private.
- `--allow read=DIR` also holds for `embed`. `fang test` refuses limits to folders and hosts, which it cannot keep. With `--env`, a program that may read files no longer finds the wiped
  variables in the program that started it (Linux with Landlock).
- Windows: arguments for `.bat` and `.cmd` files cannot start other programs; those with `"`, `%` or a line break are refused. `--env` also holds for started programs, `is_link` works, and
  `unzip` refuses names that are no files there.
- Packages: settings and hooks inside `vendor/` start no programs, `--locked` verifies every list of files, a pinned hash means only that commit, links in `vendor` or `fang.pkgs` are
  refused, and a package can only embed files of its own. `fang add` says what a package may touch, and after an update what is new.
- A type of more than 2 GB is an error, and so are more than 2 GB of variables in one function in dev builds: these sizes wrapped around, and safe code could reach memory that was not its
  own.
- Messages spell out control characters, and the warnings `turned-text` and `hidden-line` point at source that reads differently from how it compiles. `fang audit` says where embedded
  links lead. Types and constants that grow without end are errors.
- `fang release` leaves out a README.md or LICENSE that links out of the folder, and does not write through links. VS Code on Windows takes `fang` from PATH, never from the opened folder.
- `bootstrap/check.sh` shows that the seed of the compiler comes from the source and nothing else.
- RSA signing in release builds takes no steps that depend on the private key; clang had made a branch out of a mask. A new test watches every step of the optimized code.
- A server on Windows lets 4096 connections wait while it starts again after a crash, not a few hundred.
- An encrypted connection works only in the program that opened it. In a copy made by `std/work` it fails with a message, where it used the same keys twice. Long TLS 1.3 connections renew
  their keys.
- Certificates with doubled or damaged extensions, or with thousands of names and limits, are refused, as are ECDSA signatures written in more than one way.
- A slice that a function holds while it calls another one could show memory that was given back, if a loop down there put new values into the list and took them out again. And after a
  `scratch` block with a `par for` in it, a text made later in another thread could be changed by joining onto a slice of its beginning (release builds). Both since 1.0.

Easier to write:

- A line that begins with `.name`, `+`, `and` and the like goes on with the one before it.
- `xs[a..b].fill(x)` and `xs[a..b].copy_from(ys)`.
- More errors say what a name from another language is called here.

Faster and smaller:

- Chains such as `xs.filter(..).map(..).sum()` run as one loop without lists in between, up to 7 times faster. `xs = xs.filter(..)` works in the list itself.
- Loops with computed indices (`a[i * n + j]`, strides, neighbours, small loops inside) check their indices once before the loop in release builds: matrix, image and big-number code runs
  1.4 to 4 times faster, with the same stops and messages. Overflow checks that can never fail are left out for numbers from smaller types.
- Loops that give memory back ask for it with one jump less in every round, and loops of 8 to 11 rounds check their indices once, too.
- Large structs are passed by address where nobody can notice, and checks take less room: the compiler checks programs about a quarter faster, and some programs run 4 to 10 % faster.
- Floats with many digits are printed and read 60 to 80 times faster, also in JSON; the text and the value of every `f64` are the same as before.
- Sorting is several times faster for texts, for `sort_by_key` with numbers and for lists with many equal values. Numbers that are nearly in order take about a tenth longer.
- SHA-256 uses the processor's own instructions where it has them (8 times faster); HMAC, PBKDF2 and passwords gain too.
- `find`, `contains`, `split` and `replace` are 2 to 3.5 times faster on long texts where matches are rare.
- A constant table lies in the program once; reading `TABLE[i]` no longer makes it again.
- Values take less room: the compiler puts the fields of structs, tuples and enums in an order that wastes little, and `?str`, `?List<T>`, `?Map<K, V>`, `?fn` and `?bool` need no flag.
  What C sees keeps C's order.
- Memory comes back after recursion, and after each round of a `par for` that only leaves numbers behind.
- `let .A(x) = value else { ... }` and `t = Tree{kids: [t]}` no longer copy.
- `read_line` is twice as fast on large input. `read_stdin` after it no longer loses what was read ahead.
- Small programs build a third faster with `fang run`: functions of the library are only read when they are needed.

## 1.1.0

Nothing to change in your programs: what 1.0 accepts, this version accepts, and it does the same. It is about speed. We looked in the machine code for why other languages were ahead
where they were, and these were the reasons:

- `text += "{a}, {b}"` and `bytes.add("{a}, {b}")` put the new piece together where the text ends. Until now it was made elsewhere and copied. Texts that grow next to others get room to grow after they are
  joined for the second time, and keep it when a loop gives memory back; before, each of them left copies of itself behind. Building a large page takes half the time.
- Whole numbers become text eight digits at a time. Printing numbers takes half the time.
- `for w in line.split(' ')` and `for line in text.lines()` go from piece to piece and make no list of them, and `line.split(' ')[0]` stops after the first one.
- A loop that gives memory back looks only at what came since the last time, not at all it holds.
- `Map.remove` looks the key up once, not twice.
- A number that one round of a loop stores and the next one reads stays in a register (`cur[j] = min(cur[j - 1] + 1, ...)`, `sums[i + 1] = sums[i] + x`): edit distances take two thirds of the time.
- The processor no longer guesses where a search goes on (`if xs[mid] < x { lo = mid + 1 } else { hi = mid }`): a binary search in 1000 numbers takes a third of the time. `Heap.pop` does the same.
- In programs of ordinary size jumps lead to places at multiples of 32 bytes. Functions that call themselves ran up to a fifth slower if they happened to lie badly.
- The compiler needs a quarter less memory and checks large programs a seventh faster.

## 1.0.0

From here on, what compiles goes on compiling and doing the same; what that covers is in the last chapter of `fang guide`. This is the last version with changes that can refuse programs written for an older one (0.4). Each error says what to write.

What may concern your programs:

- A name of a module of the library needs the `use` of that module in the program: that another module, or a package, uses it too is not enough. `std/https` and `std/acme` bring `std/http` along,
  `std/tls` brings `std/net`, `std/draw`, `std/image` and `std/ui` bring what they draw on.
- Shifting by less than 0, or by the number of bits or more, stops the program (exit code 101). Until now only the low bits of the count were used. Write `x << (n & 63)` for that.
- In a pattern, a name in small letters always takes any value. A constant that is compared needs a capital letter at the beginning; one with a small letter in the same file is an error.
- A slice, or something with a slice in it, can no longer be the key of a map or set: what it points at may change, and then it was not found again. Use a `str` or a `List`.
- `m[k] ?? x` is an error where the map holds optionals: it could mean two things.
- `match` on an `Event` of `std/window` needs an `else`: there will be more kinds.
- Renamed: `escape` of `std/http` is `escape_html`, `open()` of a connection and of `std/live` is `is_open()`, `rename` of `std/fs` was the same as `move_file` and is gone.
- `Store.save` gives `false` for a `str` that is not UTF-8. Until now the bytes that JSON cannot hold were replaced, and it said that all was well.
- `encrypt` puts one byte in front that says how it was done. `decrypt` reads what older versions made; older versions cannot read the new.
- What was never meant for programs is no longer visible, like `Map.entry`, `List.grow`, `hash_int` (`hash(x)` is there), `write_exe`, and the inner parts of `std/tls`, `std/zip` and `std/regex`.
- No type or function may have a name that ends in `__`.
- Release builds no longer put `a*b+c` into one step, so their floating-point results are the same as those of `--dev`, to the last digit. `--fast-fp` brings that back; it made
  programs like the Mandelbrot benchmark a fifth faster. `--strict-fp` is still taken and is what happens anyway.
- `fn List<u8>.total(self)` is an error. It looked like a method for lists of `u8`, but `u8` was only a name for any type there, so every list got it. Write a function that takes a `List<u8>`.
- A constant cannot call functions (but `min max abs sqrt floor` and `embed`): they ran again at each place that used it.
- A line with nothing but `xs.sorted()`, `s.trim()` or `table(rows)` is an error: it changes nothing, and what it gives was lost.
- A method that a program or a package adds to a type of the library counts in its own files and where that package is used, also where the library has a function of that name (`fn List<T>.sorted`): until now
  it counted in all packages and in the library itself.
- `fn i64.show`, or one for another type of the language or the library, is an error: `print` did not look at it for some types, and one for `List` in a package changed what
  the whole program printed.
- `-x as T` means `(-x) as T`, as in C and Rust. It was `-(x as T)`, so `-1e30 as i64` was not the smallest number.
- `m.vals` of a map: its elements can be changed, but not how many there are or their order. That gave the keys the wrong values.
- `Store.save` also gives `false` for a number that is `nan` or infinite and for more than 200 levels, for the same reason: it saved them, and `load` stopped the program.
- A struct that holds one with private fields cannot be made without giving it, and a number cannot be turned into an enum with private variants, outside of the file that declares them.
- `print` no longer shows what a type of the library keeps for itself.
- `fang run --locked` and the others look at all files of a package, not only at `.fang`: what it gives to the C compiler or takes in with `embed` could be changed without a word.
- `-x` where `x` is known to be the smallest number of a type below 64 bits stops the program, as it does when `x` is not known. It gave a number that the type cannot hold.

New:

- `fn str.trim(self) -> str`: a program or a package may have a method of its own with the name of one in the library. It counts in its own files only.

Faster and smaller:

- Programs that make many texts, lists and maps take less memory: a log analysis 100 MB instead of 258, a large text 114 instead of 184, sorting records 76 instead of 137. Loops give memory back when up to half of
  it is still needed (it was a quarter), sorting gives back its own at once, and `replace`, `split`, `upper`, `map`, `append` ask for what they need.
- A loop that changed a list with much unused room stopped giving memory back after a while.
- Optimized builds of small programs take about a third less time, and the programs are up to a fifth smaller: what only runs after a crash is no longer made fast.
- Maps grow without working out the hashes of their keys again.
- `for i in 0..min(a.len, b.len) / 8 { ... a[8 * i + k] ... }` needs no checks at run time: such loops are up to twice as fast.

Fixed:

- `--allow` and `fang audit` did not see four ways out of a program: `lookup_all` (asks name servers), `run_patiently` (starts programs), `private_dir` (makes a folder) and `is_link` (looks at files).
  On Linux the lock in the kernel refused them all the same; on other systems nothing did. A test now follows every public function of the library to the system calls it can reach.
- Whole numbers that are written down and too large when put together, like `4294967296 * 4294967296`, wrapped around without a word. They stop the program like any other sum.
- Private functions, constants and variants (`__name`) of another file or of the library could be reached in roundabout ways: as a value, as a method, from a lambda, through JSON.
- `for b in a..=b` with a small type can go up to its largest number: `0 as u8..=255 as u8` stopped with an overflow.
- A constant can stand in a pattern beside `none`: `match x { LIMIT => ..., none => ..., _ => ... }`, and further inside: `.Num(LIMIT)`, `(LIMIT, n)`. There a name with a capital letter was a new name for
  whatever is there, which was an error for constants of the same file but went unseen for one of another file. A capital letter now always means a constant.
- Two sets with the same in them are equal, and are the same key of a map, whatever order it was put in.
- `sort(mut xs[1..])`, and everything else that fills a part of a list, failed to build with `--release`.
- `fang add ADDRESS` for a package that is there already failed when its main branch had changed, and `fang add ../lib` kept the old version and said nothing.
- `fn Date.format(...)` in a program: a method of your own on a type of a module (`std/time`, `std/collections` and so on) was refused where the module has one of that name. Two packages may add
  a method of the same name to a type of the library; each uses its own.
- `--allow run` started no program at all.
- `if let (.Int(x), .Int(y)) = (a, b)`, and the same with `let ... else` and `while let`; `x.sqrt()`, `x.floor()`, `n.popcount()`; a brace between two ` in a value of a text.
- `fang bind`: constants above the largest `i64` get the type `u64`.
- `-(-17)` was refused, and so were `match`, `test`, `prove` and other words as names of variables in some places, like `"{test}"`.
- `Canvas.polygon` could not be called at all. A test now checks every function of the library, also those that no example uses.
- `req.work`, `at_once` and `start` carry `nan`, infinite numbers and deep values; they stopped the program.
- A server could run out of memory when hundreds of connections sent large bodies and never finished. All that is on its way in may now take 256 MB; what is too much gets a 503.
- `pretty_json` of a text like `[[[[...` could fill the memory with spaces.
- A folder `std` in your own program was taken for the library, depending on the folder `fang` was started in.
- `use "std/live"` is enough for the `Call` that `join_with` takes.
- `find_from` and `index_from` with a place near the largest number stopped the program; `{c:c}` of what is no character gives the replacement character; a width over 1,000,000
  in `{x:{w}}` stops the program with a message instead of filling the memory.
- Larger programs with `par for` that also use functions as values could fail to build with `--release`: two names in the generated C could be the same. Also in all earlier versions.

## 0.4.8

- Long texts that grow piece by piece are quick in all ways to write it: `s = s + x`, `s = "{s}{x}"`, also in a field of an object, and when other texts are made in between. Until now
  that was so only where nothing else was made between two rounds; else each round copied all of `s`. A page of 2.3 MB put together in 200,000 rounds took 25 s and takes 0.1 s.
- `s += x` works for texts.
- The warning that `s = s + x` in a loop may copy all of `s` is gone, for that reason.
- `match` works on what may be missing and on `bool`: `match find(x) { none => ..., 0 => ..., n => ... }`, `match o { .Word(w) => ..., else => ... }`.
- The last arm of a `match` may give the rest a name: `other => ...`, in small letters. If there is a variant of this name, that is an error where it would take every value.
- `for i in 1..=15`, `'a'..='z'`, `s[1..=3]`: ranges with their end.
- `ok_or(x, error)` makes a `Result` of an optional: `let v = ok_or(m.get(k), .NotFound(k))?`.
- `"{c:c}"` writes a number as the character it stands for.
- Maps with entries: `{"a": 1, "b": 2}`, and `{}` where the type is known. `m[k] ?? 0` is `m.get(k) ?? 0`. `m.pairs()` is a list of `(key, value)`.
- `Set<T>` and `set_of([1, 2])`, with `add`, `remove`, `has`, `union`, `common`, `without`, `within`.
- Lists have `get(i)`, `sorted()`, `sort_by_key(|x| ...)`, `filter_map`, `partition` and `zip`.
- Tuples have an order: `(1, "a") < (1, "b")`. So they can be sorted, and be the key by which something is sorted.
- `i64.max`, `u8.min`, `f64.max`: the limits of the number types.
- `let u: User = from_json(text)!`, `try read_json(text)`, `from_json(text) ?? []` and `let u: User = from_json(text) else { ... }` need no `<User>` any more.
  With `else`, the type that was written there was not looked at: `let x: str = number() else { ... }` was accepted, and is an error now.
- `fang version` prints the version.
- `else` may stand on the line after the brace. `{x:.2f}` and `{n:5d}` are taken as `{x:.2}` and `{n:5}`.
- Fixed: `let s = if let v = o { return ... } else { "a" }`, where one way leaves and the other gives a text, a list or an object, could not be built with `--release`.
- One mistake leads to fewer errors that only follow from it. `parse_json`, `stringify`, `chr`, `char`, `trait`, `impl`, `use fs`, `[u8; 4]` and others get a hint at what there is instead.

## 0.4.7

- Loops give memory back in programs with references, too: objects made with `new` that nobody can reach any more are given back while the loop runs. A loop that
  made three million linked objects took 750 MB and takes 20. Nothing has to be written for that. What is not given back is in the chapter on memory of `fang guide`.
- Loops begin to do so after 1 MB instead of 8. Small programs need about 3 MB instead of 10, at the same speed.
- A loop that calls functions which call each other in a circle could keep all memory until its end.
- A function that calls itself gives back what it made at its end, if it returns a number or the like and is handed nothing in which it could leave something. A search
  that tries all ways (queens on a board of 12) took 155 MB, and more the longer it ran; it takes less than 1.
- `"abc".reverse()`, and `sort`, `sum`, `map` and others of a list on a text, said that a type cannot be inferred. Now the error says that a text has no such method, and what to write instead.
  `sum` of texts and changing an object in a lambda got a fitting hint, too.

## 0.4.6

- `same(a, b)`: do two references lead to the same object? Until now one had to number the objects. The error for `a == b` names it.
- The example `stock` makes invoices and credit notes, and several people can use it with their own logins. A barcode scanner works everywhere in it. Data of the older version is read as it is.

## 0.4.5

- `s = s + x` in a loop no longer goes through all of `s` in every round: 200,000 rounds took 3.7 s and take 0.01 s.
- Big lists leave no copies of themselves behind as they grow, where there is plenty of address space (not on Windows and in WebAssembly). Two lists of 40 MB side by side: 209 MB before, 119 MB now.
- Programs that push to lists in their innermost loop are faster: two interpreters written by models need about 30 % less time.
- `vm.show(x, mut vm.out)` copies at most the field of `vm` that is changed, not all of `vm`, and nothing if `show` never looks at it. The warning names the field.
- A list next to a `&mut` that holds such lists is no longer copied when there is no slice that could reach it.
- The first thread has 120 MB for calls within calls, instead of 8: a parser that calls itself no longer stops after some thousand levels.
- Better hints for a `{` that belongs to a text and for `print(a, b)`.

## 0.4.4

- `match (a, b) { (.Red, 0) => ..., (_, n) => ... }`: several values are matched at once, in one another as deep as you like, with `true`, `false` and `none` as patterns. Cases that are left out and arms that never have a turn are errors.
- A pattern may look into more than one value of a variant: `.Add(.Num(a), .Num(b)) => .Num(a + b)`.
- The name of a constant in a pattern within a pattern, `.Ok(LIMIT)`, is an error: it took any value.
- `fang build -g` works for programs with tuples: it ended in an error of the C compiler.
- `let t: ?(i64, ?str) = (1, none)`: a tuple is told its type where an optional one is wanted, too.

## 0.4.3

- Loops give memory back without a `scratch` block: when the rounds of a loop have made more than 8 MB, what is still needed is moved together and the rest is
  free again. A calculator that a model wrote needed 965 MB for 300,000 lines and now needs 45 MB, in about a third of the time; a JSON formatter went from 1,100 to 210 MB. The guide says where this is left out.
- `line.split(" | ")` splits at a text, like `split_on`, and `bytes[a..b].str()` makes a text of a part of a list. Both were errors.

## 0.4.2

- Fewer copies: after `let v = self.vel`, a write to `self.pos` no longer makes `v` a copy: another field of the same variable has lists of its own. In the compiler itself 12 of 81 copies went away.
- `req.error(match why { .Missing => 404, .Full => 507 }, "...")` no longer copies `req`: a `match` among the arguments counted as something that may change anything.
- One arm for several variants that hold something: `.Wrong(why), .Missing(why) => why`. Each pattern gives the same names, of the same types. It was an error.
- `assert n < max, "{n} of {max} places"`: a text for whoever sees it fail.
- `let twice = |x: i64| x * 2`: a lambda that names the types of its parameters needs no type around it.
- A text of one character counts as that character where one is wanted: `path.split("/")`, `s[i] == "/"`.
- Patterns within patterns: `.Err(.Lost(n)) => ...`, `.Ok(0) => ...`, also in `if let`, `let ... else` and `while let`.
- `while Day{year: y}.number() < n { ... }`: a struct with its fields in the head of `if`, `while`, `for` and `match` needs no parentheses.
- Tuples: `fn ends(xs: []i64) -> (i64, i64)`, `let (first, last) = ends(xs)`, `t.0`, `(a, b) = (b, a)`, also in `for`, `if let`, patterns and lambdas; two to four parts. Three of twenty programs that models wrote
  in Fang for the first time took it for granted that they exist.
- `result!` and `result ?? x` say how to get the value out of a `Result`.
- `f() ?? { return }` is an error that says what to write instead.
- New example, `examples/stock`: stock and orders of a small shop. The first three changes come from writing it, the others from watching two models write programs in a language they had only read the guide of.

## 0.4.1

**Please update: 0.4.0 and older versions have holes that this one closes.** Found by the reviewers and by the tests made after their finding.

- Memory safety: a function got an element as `mut`, and next to it a list, map, struct or enum in a variable, holding a writable slice of the same list
  (`let ws = [base.view_mut()]`, `put(mut base[0], ws, mut xs)`). The compiler took them to be apart and left out a check: a release build could read and write outside of a list.
  It is an `aliased-mut` now, whatever holds the slice.
- A race: a `par for` that wrote to a list and read it through a slice kept in another list or map (`vs[0][k]`). The result changed from run to run. It is a `par-alias` now.
- A copy that was none: `let ws = [xs.view_mut()]`, `let m = xs`, and a write through `ws[0]` showed in `m`; also when a function wrote through it, or the list was an argument.
- The same with one object under two names: in `merge(mut a.xs, b.xs)`, with `a` and `b` references to one object, `merge` saw its second parameter change; also `let src = f.xs` next to
  a `mut` parameter that was that very list, or a number or struct out of it (`f(mut r.xs[0], r)`). The value is a copy now where the types and fields allow that they are the same (`fang copies` shows it).
- `contract-effect` also when a contract changes something through a slice or reference that it first puts into a list or struct of its own.

A call that has to work on a copy because of such a slice says so (warning `copies`): with a large value and many calls that costs time and memory.

These rules go by what could be, so some harmless programs are refused, too: when the slices in the list look into something else altogether. Bind the slice to a `let` before
the call or loop, or keep lists instead of slices in there.

**No longer refused**

- `scratch { users[0].touch() }` with `users` from outside, when `touch` (and what it hands `self` on to) only writes numbers and the like. It was a `scratch-escape` whenever the
  element held a text or a list, which servers met all the time.
- `swap(mut users[0], mut users[1])`, `f(mut p.pos.x, mut p.size)`: places that cannot overlap, by what is written there. It was an `aliased-mut`.
- `add(mut self.pos, self.vel)` no longer copies `vel`: two fields are never the same list.
- A slice given in `new` can be taken again.
- `par for` over lists of lists: `out[y][x] = f.cells[y][x]` when `out` is a variable of the function and the other grid lies elsewhere, also behind a reference. It was a `par-alias`.
  With `mut out` as a parameter, take the other grid as a parameter, too (`cells: List<List<i64>>`): the call then sees to it that they differ.

Checking large programs is about a sixth faster again.

## 0.4.0

Three language experts attacked 0.3.0 (one Fable, two Astra models, each with its own copy). What they proved is fixed here. Some programs may be refused now.

**Refused now**

- `stale-view`: reading a slice whose list may have grown and was written to after that, and writing through one whose list may have grown. What the slice showed
  depended on how much room the list happened to have, so even a line that only made a text for a log could change a result. Take the slice again, or copy it before.
  The compiler follows lists through functions: taken out of a struct, handed from one place to another, returned together with a slice of themselves.
  Also a struct that holds a list and a slice of it, such as a buffer with a window into what is not read yet: a function that gets one is looked at
  together with what its callers put in there.
  Methods count, too: `users[0].touch()` writes to an element of `users`.
- `aliased-mut` also when the slice comes in a struct, from a function, or in a variable: `f(mut xs, V{v: xs[..]})`.
- A contract that changes something through a reference or a slice it is given.
- Methods and enum variants whose names begin with `__`, outside of the file that declares them. Until now only fields and functions were private.
- `par for`: reading a running total inside the loop, also when another `par for` follows in the body. That hid the mistake, and the value depended on the number of cores.
- `par for`: handing on `mut rs[i].list` together with a slice that is kept in `rs[i]` and may look into another element's list. It was a race.
- A field's default that needs itself: `struct R { r: i64 = R{}.r }`.

**New**

- `xs[a..b].to_list()`: a list of its own from a slice. (The notes for 0.3.0 already advised it, wrongly: it did not exist.)
- `par for` may write to what lies in its own element (`rows[y][x] = 1`, `rs[i].marks[0] += 1`), and add to a sum from inside a `scratch`.
- `fang test --json`: one object per test. What the tests print goes to standard error.

**Mended**

- `par for` in a browser: loops that read files got nothing on all threads but the first, silently. They run on the first now.
- Whole-number totals of a `par for`: near the limits of their type, a release build could stop where `--dev` went on. Both add in the same parts now and stop at the same place.
- `now()` in a `par for` in a browser gave the time since the page was opened, not the time of day.
- `par for` in a browser stopped with a `RangeError` once a page used more than 2 GB of memory.
- A call that can never fulfil `requires` was refused by `fang check` and in release builds, but `fang run` started the program. All refuse it now.
- The compiler crashed on generic functions that call themselves with ever larger optionals, and never ended on structs that mention themselves with ever larger types.
- `fang hunt` wrote tests that did not compile for functions that return a `Result`.

## 0.3.0

Programs that compiled with 0.2.0 may be refused now. Each error says what to write instead.

**Means something else now**

- `[1, 2]` and `[0; n]` are lists, and so values, everywhere. Until now they were a slice unless the compiler saw them grow, and then `var b = a` could share
  its elements with `a`: writing to `b[0]` changed `a[0]`. In `[[0; w]; h]`, all rows were the same row. Both were mistakes. Where a type asks for a slice
  (`let xs: []i64 = [1, 2]`), it is still one.

**Refused now**

- `let xs = [3, 1, 2]` and then `xs[0] = 1` or `sort(xs)`: declare it with `var`.
- `sort(xs)` for a list: `sort(mut xs)`, as for every other function that changes what it gets.
- `f(mut xs, xs[1..])`: the function would look into a list that it is changing. Pass `xs[1..].to_list()`.
- A `Result` that nobody looks at, and `write_file(...)`, `db.put(...)` and the like whose `false` nobody looks at. If it does not matter: `let _ = ...`.
- An enum field that is neither given nor has a default. It used to be the first variant, silently.
- A contract (`requires`, `ensures`) that prints, writes files or changes its arguments, and a call that can never fulfil `requires`.
- Unknown names in a generic function that nobody calls; generic functions that call themselves with ever larger types; reading `_`.
- A zero byte inside a constant text that goes to a C function.

**New**

- Defaults for fields: `struct Account { name: str, level: Level = .User }`, also used by `read_json` for what a text does not have.
- Fields and functions whose names begin with `__` can be used in the file that declares them, and nowhere else.
- `fang build --locked` refuses packages that are not exactly what `fang.pkgs` says.
- `fang profile --memory` says who makes the memory grow.
- A warning (`twice`) where a request changes a store and then calls `req.work`, which handles the request again from the top.
- An error inside a generic function says which call, with which types, led there.
- `par for` uses all processor cores in the browser, too (`--target web`), if the page is sent with two headers; see "Other systems" in the guide.
- What a program had printed is no longer lost if it stops inside a `par for`.
- `std/growing`: text that grows and is handed out in between without a copy.
