<img src="brand/social.png" alt="Fang. Code review, compiled." width="640">

# Fang

A small, memory-safe, self-hosted programming language for code that is written by AI and has to be
trusted by people, with what a web app needs built in. Version 1.1.0. Linux, macOS, Windows and WebAssembly.

```
./build.sh                                  # one to two minutes; needs clang (Windows: ./build.ps1 and zig)
./fang run examples/wordcount.fang < README.md  # native code in milliseconds, no LLVM, no linker
./fang hunt examples/hunt.fang --grade      # let the compiler attack the contracts
./fang guide                                # the whole language in one page: give it to your agent
./fang add github.com/someone/package       # packages from git, pinned to a commit
./fang build -g app.fang                    # for gdb and lldb
./fang new myapp                            # a web app with accounts, JSON API and storage to start from
```

## Building apps

`fang new myapp` copies `examples/tasks`: accounts, sessions, a JSON API, a page and storage in one 200-line file, with
tests that start it and talk to it. [examples/chat](examples/chat) is a live chat over WebSockets in one file and one page. `fang build` turns an app into one static file of about 290 KB.

`fang new --mcp mytools` starts an MCP server, tools for an AI agent: a tool is a function that takes a struct, the schema comes from the struct and its comments. Built with `--allow read --env none`, the example is a 180 KB file that the
Linux kernel keeps from doing anything but reading files and answering, and `fang audit` shows which calls use even that.

The compiler carries these modules, so there is nothing to download: `std/http` and `std/https` (web servers), `std/acme` (certificates from Let's Encrypt, fetched and renewed by the program itself), `std/store` (storage that
survives crashes), `std/postgres` (a PostgreSQL client in Fang alone, [example](examples/postgres)), `std/json`, `std/regex` (no pattern or text can make a search slow), `std/zip` (gzip and zip archives), `std/fetch` (calls to other servers over https, also with answers that stream), `std/live` (the client end of WebSockets), `std/net` and `std/tls` (connections for any protocol, plain or encrypted; TLS 1.3 written
in Fang, no OpenSSL), `std/crypto`, `std/random`, `std/time`, `std/work` (several slow things at once),
`std/fs`, `std/csv`, `std/args` (options of a command line read into a struct; `--help` comes from its comments), `std/collections` (double-ended queue, heap, sorted map), `std/window` and `std/draw` (desktop windows, text and drawing), `std/ui` (buttons, fields, lists and dialogs in them), `std/image` (PNG and JPEG: read, resize, write). C libraries can be called directly, and `fang bind cairo.h cairo`
writes the declarations from the header in a tenth of a second ([examples/sqlite](examples/sqlite) is written by hand). `fang fmt` tidies code, `fang lsp` gives any editor errors while you type, completion, hover, go to definition and renaming ([editors](editors/README.md)), and `docs/LANGUAGE.md` describes all of it.

How it held up on this machine:

| test | result |
|---|---|
| example app, 12 users at once for 60 s | 379,715 requests, every answer checked and right, memory about 0.5 MB throughout |
| one connection, small JSON requests | 160,000 to 230,000 per second |
| broken, slow, oversized and random requests | refused with the right status; the server keeps going |
| storage killed 60 times while writing (405,169 writes) | nothing it had reported as safe was lost |

## Made with it

![The spreadsheet](docs/images/sheet.png)

| | |
|---|---|
| [stock](examples/stock) | stock and orders of a small shop, in the browser and in one file on your computer: deliveries, sales, returns, what to reorder, tables for a spreadsheet. `stock --demo` shows an example shop |
| [sheet](examples/sheet) | a desktop spreadsheet with 44 functions, charts and undo. Computes 200,000 formulas in 40 ms |
| [notes](examples/notes) | a notes app for the desktop in 170 lines with `std/ui`: list, search, editor, dark mode, its own test. One file of about 330 KB, 3 MB of memory |
| [voxel](examples/voxel) | a 3D engine that follows light with the processor, and a world to dig and build in |
| [sql](examples/sql) | an SQL database: B+ trees, joins, subqueries, transactions. 15,000 random queries give the answers of SQLite |
| [search](examples/search) | a code search tool with its own regular expressions. Faster than GNU grep (which uses one thread) in all five cases measured, slower than ripgrep in four of them |

`sheet` and `voxel` open their own windows on Linux, Windows, macOS and in a browser, from the same source and without any library.
Their pages say how they were measured and where they lose.

![Stock and orders](docs/images/stock.png)

![The voxel world](docs/images/voxel.jpg)

## The idea

An agent writes code faster than anyone can review it. So Fang moves the review into the compiler:

1. **`fang hunt`** reads the types and contracts of your functions, writes the generators itself, runs
   thousands of inputs in a locked child process, and returns the *smallest* failing input as a test.
2. **`fang hunt --grade`** judges the contracts. It plants small bugs in your code and lists the ones your
   contracts did not notice. 25 altered programs are compiled and attacked in about 0.3 s, which is
   practical because a compile takes a few milliseconds.
3. **`fang audit` / `--allow`** list what a program can touch, with the call chain, refuse the rest at
   compile time, and lock the process in the kernel as well.
4. **What failed cannot be overlooked.** A `Result` nobody looks at, an enum field nobody set, a contract that changes something and a call
   that can never fulfil its contract are errors, and a list is a value everywhere: no other variable changes with it.
5. **`fang prove`** removes run-time checks it can prove. `prove x` makes that mandatory.
6. **`fang profile`** runs the optimized program and says which lines and functions took the time, or with `--memory` the memory (Linux). Its first use on the compiler
   itself found a function that took half the time of `fang check`; without it the check took 110 ms instead of 182.

Property testing, mutation testing, contracts and sandboxes all existed before. What is unusual is having
them in one compiler that answers in milliseconds, with nothing to install, configure or write. What changed between versions stands in [CHANGES.md](CHANGES.md).

No garbage collector in the background, no lifetimes, no `unsafe`: memory lives in arenas, loops give back what their rounds no longer need when a round begins, `scratch { }` gives back everything
made inside it, and the compiler rejects anything that would escape. A sum that does not fit its type stops the program, in optimized builds too, where Rust and Odin by default go on
with the wrapped number and C promises nothing. `par for` rejects data races at compile time and gives
bit-identical results for any number of threads.

## Can an AI use a language it has never seen?

A small model (Claude Haiku) got only `fang guide` and task texts. The same model solved the same tasks in
Rust. 40 hidden tests per program. (`eval/`)

| | built on first try | all hidden tests on first try | all tests at the end |
|---|---:|---:|---:|
| Round 1, Fang | 2 of 12 | 2 of 12 | 10 of 12 |
| Round 1, Rust | 12 of 12 | 12 of 12 | 12 of 12 |
| *Fang and its guide changed using round 1's failures* | | | |
| Round 2 (new, unseen tasks), Fang | 11 of 11 | 11 of 11 | 11 of 11 |
| Round 2, Rust | 11 of 11 | 11 of 11 | 11 of 11 |
| *Round 3: eight larger programs, two runs per language* | | | |
| Round 3, Fang | 13 of 16 | 12 of 16 | 15 of 16 |
| Round 3, Rust | 16 of 16 | 15 of 16 | 15 of 16 |
| *Round 4: eight new programs of that size, two runs per language* | | | |
| Round 4, Fang | 16 of 16 | 16 of 16 | 16 of 16 |
| Round 4, Rust | 16 of 16 | 16 of 16 | 16 of 16 |
| *Fang 0.3, which refuses more: the programs of rounds 3 and 4 again, one run* | | | |
| Rounds 3 and 4 again, Fang | 15 of 16 | 15 of 16 | 15 of 16 |

Round 3 has a JSON tool, an order book, a query language, a spreadsheet, regular expressions, a big-number calculator, a template
engine and a small version control system; the programs have 170 to 570 lines. The tasks were fixed before any model saw them. The model
ends up equally often with a correct program, in a language it met minutes before. It still writes Rust, which it knows from training,
better on the first try. So this shows parity in the end, not superiority. All three failed first builds
were about `mut` with a literal or `{` in a string. Since then `"{"` simply works, texts join with `+`, and the messages say what to do.
Round 4 (a Lisp, Markdown, a file system shell, poker, a ledger, calendars, a scheduler, text tables) came after that. Both languages got
everything right at once, so it shows no difference between them; the tasks are others than in round 3, so the rounds do not compare exactly.
With 0.3 the stricter rules cost no first try: the one failed build was again about `mut`, a rule that is older. The model's calculator has a mistake
of its own in the end (it calls `x * 0` a division by zero).
For 0.4.2 two smaller models wrote 80 programs in four rounds of new tasks, all ten of a round before the first was built, after reading the
guide once. Of these first versions 50 build with 0.4.1 and 62 with 0.4.2; in the last round, whose tasks and programs nobody had seen while the language
was changed, 10 and 17 of 20. The rounds differ a lot (8 to 19 of 20), the programs were written from the guide of the newer version, their tests are the
models' own, and no other language was measured next to it: it shows that these changes help, not how Fang compares. What still fails most is `{` in a text.

The same two models then wrote eight new programs each in Fang, Rust and Odin, from exact descriptions, and 480 hidden tests per language and model judged them.
Fang had its guide, Odin its official tour and library sources, Rust what the models know. **Rust did best**, and Fang did not beat Odin on correctness:

| first versions, of 16 | Fang | Rust | Odin |
|---|---:|---:|---:|
| build | 16 | 16 | 15 |
| pass every hidden test | 14 | 16 | 15 |
| after the writers' own repairs | 15 | 16 | 16 |

Both misses in Fang are in the calculator, about rules that can be read two ways (is a line of spaces empty, where is the mistake in `f()`); the other writers read them as meant. Sixteen programs are few: a difference of one or two proves nothing.

Round 1 also exposed a memory-corruption bug in the dev backend (an ignored
struct or optional result was written through a wrong pointer). It is fixed, tested and now fuzzed.

## Speed

i7-11800H, all compilers at their optimizing settings, best of 9 interleaved rounds, seconds, version 1.1.0, measured on 1 January 2027. Fang asks
Linux for huge pages, which the others do not; "4k" is Fang without that.

| | Fang | Fang 4k | Rust 1.99.1 | Odin 2026-12 | Blood 0.0.23 | C (clang 21) |
|---|---:|---:|---:|---:|---:|---:|
| fib | **0.354** | **0.354** | 0.508 | 0.545 | 0.864 | 0.546 |
| nbody | 0.602 | 0.602 | 0.703 | 0.604 | 0.644 | **0.544** |
| spectral | **0.158** | **0.158** | 0.161 | 0.161 | 0.367 | **0.158** |
| mandel | **0.906** | **0.906** | 0.932 | 0.933 | 0.935 | 0.936 |
| matmul | **0.152** | 0.161 | 0.172 | 0.174 | 0.177 | 0.169 |
| sieve | **0.059** | 0.079 | 0.099 | 0.137 | 0.140 | 0.080 |
| trees | **0.205** | 0.209 | 0.366 | 0.385 | 0.409 | 0.370 |
| hashmap | **0.054** | 0.068 | 0.077 | 0.067 | 0.068 | 0.065 |
| sort | **0.155** | 0.179 | 0.178 | 0.251 | 0.199 | 0.203 |
| dot | **0.294** | 0.332 | 0.347 | 0.341 | 0.335 | 0.308 |
| spectral_par | 0.024 | **0.023** | **0.023** | 0.030 | 0.057 | 0.024 |
| mandel_par | **0.068** | **0.068** | 0.070 | 0.071 | 0.071 | 0.070 |
| matmul_par | **0.022** | 0.024 | 0.030 | 0.029 | 0.031 | 0.025 |
| dot_par | 0.189 | 0.177 | **0.174** | **0.174** | 0.179 | 0.177 |

Compared by geometric mean, C takes 15% longer than Fang, Rust 21%, Odin 27% and Blood 47%. Without huge pages, which is the fairer comparison of the compilers, C takes 8% longer, Rust 14%, Odin 20%
and Blood 38%. **Much of that comes from two programs**, `fib` (calls) and `trees` (many small objects). Over the other twelve, without huge pages, Fang and C are equal (C takes 1% longer), Rust takes 8% longer, Odin 13%, Blood 27%.

**Where Fang loses:** `nbody` to C by 11%, because C is allowed to put `a*b+c` into one step there, which changes the last digits of results; Fang does it with `--fast-fp`. `dot_par` to all four by 6 to 9% with huge pages
and to Rust and Odin by 2% without. Without huge pages also `dot` to C by 8% and `hashmap` by 5%. All five use LLVM for this, so large differences should not be expected.

Huge pages depend on the state of the machine. This one had been running for 18 days and had few large pieces of free memory left. In `dot_par` sixteen threads ask for them at once, and Linux stopped them about 25 times
per run to make room. What made the others faster where they were, and what 1.1 does about it, is in [CHANGES.md](CHANGES.md); see also `bench/NOTES.md`.

Peak memory and processor time of eight ordinary programs, each written in the usual way of its language (`bench/memory`, best of 5):

| | memory, Fang | Rust | time, Fang | Rust |
|---|---:|---:|---:|---:|
| logs: summary of a log of 30 MB | 83 MB | 53 MB | 0.13 s | 0.16 s |
| csv: table to structs to JSON and back | 94 MB | 156 MB | 0.07 s | 0.19 s |
| text: building and changing a large text | 74 MB | 70 MB | 0.04 s | 0.07 s |
| index: which word is in which line | 40 MB | 30 MB | 0.06 s | 0.08 s |
| sortrec: sorting 500,000 records | 76 MB | 57 MB | 0.19 s | 0.28 s |
| graph: shortest ways, a million edges | 40 MB | 36 MB | 0.05 s | 0.08 s |
| longlive: 200,000 customers whose lists change | 71 MB | 47 MB | 0.07 s | 0.15 s |
| lru: cache with 3 million requests | 32 MB | 12 MB | 0.12 s | 0.15 s |

**Fang needs more memory than Rust in seven of the eight**, up to 2.6 times as much: loops give memory back in portions, and a list that grows leaves its old block behind until then, where Rust uses both again at once. In processor time Fang is ahead
in all eight (1.0.0 was behind in three).
Rust's own map is slower than others that can be had for it, and Fang has CSV and JSON in its library, which the Rust program does by hand: another choice there would change these numbers.

Debug build of the 14 small programs above (median program, best of 5 builds each): **Fang 4.7 ms**, C 44 ms, Rust 53 ms, Odin 274 ms,
Blood 552 ms. Most of that is start-up, linking and standard-library work that Fang does not have. The compiler
compiles itself, 30,600 lines with the library, in about 0.25 s (debug build); nearly all of that is checking. The optimized build of the same program goes through clang and takes about 28 s.

## Platforms

| | how it was tested |
|---|---|
| Linux x86-64 | everything, on this machine |
| Linux arm64 | the language, library and trap tests, the tools and the example web app, on GitHub's ARM machines |
| macOS arm64 | the same, there and on a real M5 Mac, where windows, the spreadsheet and the voxel world were tried too |
| macOS x64 | the same on GitHub's Intel Macs; the notes app opened there once |
| Windows x64 | the same on GitHub's Windows machines; the notes app opened there once, the others only in Wine |
| WebAssembly | the language, library and trap tests in Node, and a page with files, storage, input and threads in Chrome; threads and the voxel world in Firefox, too |
| Linux riscv64 | those tests in an emulator |
| Windows arm64 | crash reports and the tools, once, on GitHub's machines; no windows yet |
| FreeBSD x64 | it builds; nobody has run it yet |

`fang build --target NAME` builds for any of them from any of them. `tests/platform_test.py` runs the tests elsewhere, and
`.github/workflows/test.yml` does it on real machines. On Windows `build.ps1` builds the compiler. What differs between systems is in
`docs/LANGUAGE.md`, *Other systems*.

## Tests

`python3 tests/run.py ./fang` runs about 1,500 checks on both backends in two to three minutes, including the web servers over real sockets, the
example app, certificates from Let's Encrypt's test server, crashes during writes and short runs of the fuzzers. `build.sh` ends by checking that the compiler reproduces itself byte for byte.

- `tests/fuzz.py`: random programs, compared between backends and with and without the prover.
- `tests/fuzz_values.py`: random programs that copy, share and change nested lists and maps, compared with Python.
- `tests/fuzz_share.py`: random functions that hand lists around, compared with a compiler that copies whenever in doubt.
- `tests/fuzz_refs.py`: the same for objects that lead to each other while callers hold references to them, with cases by hand (`tests/ref_loops.txt`) for each thing that keeps this safe.
- `tests/fuzz_tidy.py`: programs whose loops change what lies outside of them; they must print the same whether loops give memory back never, now and then, or in every round while the rest is overwritten. The other tests pass in that mode, too.
- `tests/fuzz_views.py`: programs that keep slices while lists grow; whatever is accepted must not depend on how much room the lists have.
- `tests/table_views.py`: every way to keep a slice, with every way to grow and to write to its list, about 16,000 programs; needless refusals count as mistakes, too.
- `tests/table_lent.py`: elements from outside of a `scratch` block, changed inside by functions in every way; what could store something from the block must be refused.
- `tests/table_apart.py`: 4,500 pairs of places given as `mut` together; those that can be the same must be refused.
- `tests/table_reach.py`: a `mut` place next to everything that can hold a slice or reference that leads there, 1,560 programs; the prover relies on nobody else changing it.
- `tests/table_race.py`: loops that write to a list and read it through whatever leads there, about 1,000 of them.
- `tests/table_names.py`: one object under two names, a list taken as a value through one and changed through the other, 6,450 programs; the value must stay what it was.
- `tests/table_fields.py`: a list out of one place of a variable, taken as a value, while every other place of it is changed, 68,688 programs (the suite runs a part of them).
- `tests/table_values.py`: every way to copy a list, while a slice of the original is kept in every kind of thing and written through; 4,065 programs.
- `tests/fuzz_par.py`: nested `par for` loops with totals; what is accepted must give the same on one core, on eight, and in the build without threads.
- `tests/fuzz_sums.py`: loops with numbers close to the limits of their types; both backends must stop, or give the same.
- `tests/fuzz_carry.py`: loops that read what the round before has written, with and without keeping it in a register.
- `tests/fuzz_math.py`: `exp ln pow` and others against exact arithmetic.
- `tests/store_full_test.py`: the store on a real 3 MB disk that is full, killed at random. `tests/store_power_test.py`: the same file as a
  power cut could leave it, rebuilt from the recorded disk operations with unsynced writes missing.
- `tests/fuzz_lists.py`: lists, maps, sets and tuples of random types against Python. `tests/guide.py`: every program in the guide compiles.
- `tests/powers.py`: follows each function of the library to the system calls it can reach; `--allow` must know all of them.
- `tests/whole.fang`: every function of the library is checked, also those that no example calls. `tests/crowd_test.py`: hundreds of megabytes of requests that never end; the server keeps its memory and answers others.
- `tests/long_test.py`: a web server under constant load and a program that allocates all the time, for minutes in CI, for hours before a release.
- `tests/compat.py`: the programs of an older version must compile and pass with the new one.
- `tests/fuzz_syntax.py`: damaged programs; the compiler must answer, not crash. `tests/storm.py`: damaged pictures, archives, JSON, expressions, keys, messages, fonts and stores; before 1.0 it tried 14 million.

Two other AI models, GPT-6 Astra and Claude Fable 5.2, were asked to break Fang after version 0.1. Together with what turned up here
while fixing, they found memory errors, data races, false proofs, wrong results and crashes. Every one of them was reproduced and fixed, and
almost all have a regression test.

A second, deeper round found more: seven ways to get a wrong proof or a different result in one of the two backends, a web server that
could be made to use gigabytes by a slow chunked upload, a store that lost data after a crash in its very first write, and inaccurate
`pow`. These are fixed too. It also showed a trap in the language itself, below under *Limits* (copies in loops).

A third round, by another Claude after C calls and capturing lambdas were added, found eleven problems, four of them memory errors and some of
them older. They are fixed, with tests in `tests/third_wave.fang`.

Two more rounds by Claude went after WebSockets, crash handling and the encryption. The last one compared 65,000 results of the
cryptography with other libraries and altered 500,000 certificates without a difference that matters, but found twelve problems around
it: `fetch` could be held up for ever or fed until memory ran out, limits on what an authority may sign were ignored if not marked as
critical, floods of empty messages kept others waiting, a damaged key or a bad certificate file could end the server, and a lying
PostgreSQL server could crash the client. All are fixed and tested.

The latest round took regular expressions, archives, the editor server, C bindings and certificates. Expressions and archives made to be
slow could keep a program busy for seconds or minutes, `fang bind` mixed up two C types that differ only in capitals and got large
unsigned constants wrong, a loop over a list that it also changed could depend on how much memory the list had to spare, and renaming in
the editor could change what a program means. Now `fang lsp` compiles the program again under the new name, and refuses if a single name
would point elsewhere. Constants and structs from 935 headers of a Linux system were compared with the C compiler.

Another Claude went for what version 0.2 does to be fast: handing lists over instead of copying them, and loops that
look for overflow at their end. It found eight mistakes, five of them in the first. A function that gave a list away and returned before
the variable got a new value left two lists sharing memory. All are fixed; the two fuzzers above would find them again.

The last attacker so far, Claude Fable 5.2, found six more mistakes, most of them silent wrong results, and two of the worst in every version so far: a list read through a
reference changed when a function changed it under another reference, a second variable with the same name confused the hand-over, and
`rows[i].push(f(mut rows))` lost the new value in development builds when `f` moved the row. All are fixed, with tests in
`tests/behind.fang`, and `tests/fuzz_share.py` now makes such programs. Its own first version had a blind spot, which planted bugs showed.
After that round four Claude agents wrote an app each (a job engine, a booking service, an interpreter with a VM, a container library).
Their notes decided what was added next: patterns in `if let`, `if let` as a value, text between backticks, and the field name in JSON errors.

None of them saw the next one, which turned up while reading the compiler: `var a = xs.first()!` gave a list that still shared memory with
`xs`, so `a[0] = 9` changed both; the same with `must(...)` and `xs.insert(i, a)`. The compiler believed a list of names that
was wrong, and so did the careful compiler that `tests/fuzz_share.py` compares with, which is why the fuzzer was silent. Now a generic
library function counts as making something new only if it is known to, and the two compilers no longer share that judgement: the changed
test finds the mistake in 42 of 496 programs of the version before. Tests: `tests/handed_out.fang`, and
`tests/pairs.py`, which needs no second compiler: every way to get a list out of something, with every place to put it, and then either
side changes in up to six ways, 78,170 programs in all. The other side must stay as it was.

## Limits

- Young: nobody outside this project has run it in production for long, and nobody outside has examined its safety. Do not put payments, medical devices or anything of that kind on it yet.
- What stays the same in every 1.x, and which modules are still young and may change, is in the last chapter of [the guide](docs/LANGUAGE.md#what-you-can-rely-on).
- No phones. Packages are plain git repositories without a central index, and there are hardly any yet. What a C header writes out as macros with arguments or
  inline functions, `fang bind` cannot use. Windows have no native menus and only Fang's own file dialog, and screen readers see nothing of them.
- Encryption is Fang's own code: checked against published examples, OpenSSL, hundreds of changed messages and real servers, but not by
  outside experts yet. It does not ask whether a certificate was revoked.
- The web server speaks HTTP/1.1, not HTTP/2, and with `std/https` only TLS 1.3. Handlers run one after another; slow work goes into
  `req.work(...)`, which runs beside the server. A request that crashes gets a 500 and the server goes on. On Windows slow work
  that uses the network or starts programs still makes others wait.
- The store keeps all data in memory and belongs to one program at a time. SQLite works through its C library, PostgreSQL with `std/postgres`; there is
  no client for other databases yet.
- Copies are invisible in the source. A function that starts with `var out = page` and is called once per row copies the page every time,
  and until a loop or `scratch` gives that memory back it adds up: one test app used 8.7 GB this way before 0.4.3. The compiler warns about the
  common forms, and `fang copies FILE` lists all copies of lists and maps. `FANG_MEMORY` limits the damage.
- Loops give memory back only where that is certain to be safe. A loop that changes a variable that holds slices or functions does not, nor does any in a program that calls C, and recursion without a loop gives nothing back until it is over: an interpreter that walks over a tree and works out `fib(32)` that way takes 1.1 GB.
- After a power cut, a store can refuse to open because changes that were never synced reached the disk in part. It says where to cut the file; everything up to the last `db.sync()` is there.
- There are no interfaces or traits; a struct of functions does that job. Debuggers work on `-g` builds, which are not optimized.
- The dev backend runs `par for` on one thread.
- A crash names its line; the way there (which function called which) is shown on Linux (x64, and arm64 with `--release`), Windows and macOS, but not in programs for macOS that were built on another system, nor on FreeBSD, RISC-V and the web.
- Safety is designed, tested and fuzzed, not formally proven. Version 0.1 had several holes that only outside attack found; assume some remain.
- `hunt` finds bugs, it does not show their absence. It tries generic functions with whole numbers only,
  skips functions that take functions, and cannot meet very narrow `requires`.
- `--allow` covers whole kinds of access, not single paths. `run` lets the started program do anything, and there is no lock in the kernel then.
- Not measured: Anthropic's Rattle, whose bootstrap needs 32 GB of memory and four to six hours. It proves programs down to their machine code, which Fang does not attempt.

## Licence

MIT, see `LICENSE`. The fonts in `site/fonts` have their own open licences next to them.
