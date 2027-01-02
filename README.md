<img src="brand/social.png" alt="Fang. Code review, compiled." width="640">

# Fang

A small, memory-safe programming language for code that is written by AI and has to be trusted by people.
You write what a function promises; the compiler attacks the promise, in milliseconds. Here somebody, or something, splits a bill:

```
fn split(total: i64, people: i64) -> List<i64>
    requires total >= 0 and total <= 1000000, people >= 1 and people <= 100
    ensures result.len == people
    ensures result.sum() == total
{
    var out: List<i64> = []
    for i in 0..people { out.push(total / people) }
    return out
}
```

```
$ fang hunt examples/split.fang
 BUG  split  examples/split.fang:2:4  after 1 input: examples/split.fang:5:26: postcondition failed: ensures result.sum() == total
        smallest input that breaks it, as a test to keep:

        test "split" {
            let total: i64 = 1
            let people: i64 = 2
            split(total, people)
        }
```

One cent between two people, and the cent is gone. Nobody wrote a test, a generator or a configuration for that. And what may a program touch that
you did not write yourself?

```
$ fang audit examples/split.fang
this program can
  compute, print, read the clock and use threads
and nothing else: no other files, programs or network, no foreign code, no system calls of its own
```

`fang run --allow read=data,connect=api.example.com:443 tool.fang` lets it do that much: the compiler refuses every other kind of access, and the Linux
kernel every other folder and address (elsewhere whole kinds only: `--allow read,connect`).

Programs run about as fast as C and Rust ([measured, with the cases where Fang loses](#speed)), a debug build takes about 3 ms, and the library has what an app
needs: web server, TLS, storage, JSON, windows. Linux, macOS, Windows and WebAssembly. It is young: read [the limits](#limits) first.

## Install

```
curl -fsSL https://samer2373.github.io/fang/install.sh | sh     # Linux and macOS: one file into ~/.local/bin, checksum compared
```

Windows: the zip from [the releases](https://github.com/samer2373/fang/releases). From the source: `./build.sh`, one to two minutes with clang (Windows: `./build.ps1` with zig).

```
fang run app.fang               # native code in milliseconds, no LLVM, no linker
fang hunt app.fang --grade      # attack the contracts, and plant bugs to see whether they would notice
fang guide                      # the whole language in one page: give it to your agent
fang new myapp                  # a web app with accounts, JSON API and storage to start from
fang new --mcp mytools          # tools for an AI agent, as an MCP server
fang build --lib fast.fang      # a library for Python and C; with --target wasm for JavaScript
fang release app.fang           # packages for Linux, macOS and Windows, with checksums
fang add github.com/someone/package
```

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

## Building apps

`fang new myapp` copies `examples/tasks`: accounts, sessions, a JSON API, a page and storage in one 200-line file, with
tests that start it and talk to it. [examples/chat](examples/chat) is a live chat over WebSockets in one file and one page. `fang build` turns an app into one static file of about 290 KB.

`fang new --mcp mytools` starts an MCP server, tools for an AI agent: a tool is a function that takes a struct, the schema comes from the struct and its comments. Built with `--allow read --env none`, the example is a 180 KB file that the
Linux kernel keeps from doing anything but reading files and answering, and `fang audit` shows which calls use even that.

The compiler carries these modules, so there is nothing to download: `std/http` and `std/https` (web servers), `std/acme` (certificates from Let's Encrypt, fetched and renewed by the program itself), `std/store` (storage that
survives crashes), `std/postgres` (a PostgreSQL client in Fang alone, [example](examples/postgres)), `std/json`, `std/regex` (one search takes time in proportion to the text, whatever the pattern), `std/zip` (gzip and zip archives), `std/fetch` (calls to other servers over https, also with answers that stream), `std/live` (the client end of WebSockets), `std/net` and `std/tls` (connections for any protocol, plain or encrypted; TLS 1.3 written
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

## Speed

i7-11800H, all compilers at their optimizing settings, best of 9 interleaved rounds, seconds, version 1.3.0, measured on 2 January 2027. Fang asks
Linux for huge pages, which the others do not; "4k" is Fang without that.

| | Fang | Fang 4k | Rust 1.99.1 | Odin 2026-12 | Blood 0.0.23 | C (clang 21) |
|---|---:|---:|---:|---:|---:|---:|
| fib | **0.353** | **0.353** | 0.508 | 0.546 | 0.864 | 0.546 |
| nbody | 0.603 | 0.603 | 0.704 | 0.604 | 0.643 | **0.545** |
| spectral | **0.158** | **0.158** | 0.161 | 0.161 | 0.368 | **0.158** |
| mandel | **0.907** | **0.907** | 0.933 | 0.933 | 0.935 | 0.936 |
| matmul | **0.148** | 0.157 | 0.173 | 0.174 | 0.177 | 0.170 |
| sieve | **0.063** | 0.083 | 0.099 | 0.137 | 0.140 | 0.080 |
| trees | **0.201** | 0.204 | 0.362 | 0.383 | 0.409 | 0.370 |
| hashmap | **0.054** | 0.068 | 0.076 | 0.067 | 0.066 | 0.064 |
| sort | **0.149** | 0.177 | 0.178 | 0.249 | 0.198 | 0.199 |
| dot | **0.293** | 0.326 | 0.349 | 0.334 | 0.326 | 0.302 |
| spectral_par | **0.023** | **0.023** | **0.023** | 0.030 | 0.057 | 0.024 |
| mandel_par | **0.068** | **0.068** | 0.070 | 0.071 | 0.071 | 0.070 |
| matmul_par | **0.021** | 0.024 | 0.030 | 0.028 | 0.031 | 0.023 |
| dot_par | 0.177 | 0.179 | **0.173** | 0.176 | 0.181 | 0.178 |

Compared by geometric mean, C takes 16% longer than Fang, Rust 23%, Odin 29% and Blood 48%. Without huge pages, which is the fairer comparison of the compilers, C takes 8% longer, Rust 14%, Odin 20%
and Blood 38%. **Much of that comes from two programs**, `fib` (calls) and `trees` (many small objects). Over the other twelve, without huge pages, Fang and C are equal, Rust takes 8% longer, Odin 13%, Blood 27%.

**Where Fang loses:** `nbody` to C by 11%, because C is allowed to put `a*b+c` into one step there, which changes the last digits of results; Fang does it with `--fast-fp`. `dot_par` to Rust by 2%.
Without huge pages also to C: `dot` by 8%, `hashmap` and `matmul_par` by 5%, `sieve` by 4%. All five use LLVM for this, so large differences should not be expected.

Huge pages depend on the state of the machine. This one had been running for 19 days and had few large pieces of free memory left. See also `bench/NOTES.md`.

**Sixteen longer programs**, closer to what programs do all day (`bench/work`), best of 7. They were written before anything in Fang was tuned for them, and 1.1.0 needed 1.8 times the time of C and 1.7 times that of Rust.
Then we looked for the reasons and changed the compiler and the library, not the programs. So this is no longer a neutral test: it shows what was learned from them.

| | Fang | Fang 4k | Rust | C | Blood |
|---|---:|---:|---:|---:|---:|
| json | **0.466** | 0.533 | 0.484 | 0.565 |  |
| vm | 0.824 | 0.829 | 0.775 | **0.723** |  |
| bignum | 0.355 | 0.355 | **0.354** | 0.355 | 0.386 |
| text | 0.704 | 0.703 | 0.968 | **0.681** |  |
| grid | 0.179 | 0.190 | 0.182 | 0.223 | **0.157** |
| btree | **0.218** | 0.256 | 0.248 | 0.253 | 0.300 |
| lz | 0.251 | 0.267 | **0.217** | 0.223 | 0.234 |
| sha256 | **0.238** | 0.248 | 0.243 | 0.337 | 0.246 |
| blur | **0.187** | 0.192 | 0.416 | 0.197 | 1.021 |
| fft | 0.187 | 0.185 | 0.184 | **0.177** | 0.191 |
| herd | 0.251 | 0.253 | **0.250** | 0.325 |  |
| nn | 0.372 | 0.372 | 0.307 | **0.272** | 0.790 |
| search | **0.294** | 0.342 | 0.339 | 0.345 | 0.351 |
| strsort | **0.175** | 0.201 | 0.360 | 0.382 |  |
| lu | **0.235** | 0.244 | 0.246 | 0.254 | 0.249 |
| uneven | 0.193 | 0.198 | 0.284 | **0.190** | 0.282 |

By geometric mean Fang takes 9% less time than C, 13% less than Rust, and 26% less than Blood in the eleven programs that exist for it. Without huge pages it takes 5% less than C, 8% less than Rust and 22% less than Blood. Peak memory is about that of C and Rust.
**Single programs differ much more than the mean.** Fang is behind in `nn` (1.4 times C, 1.2 times Rust: C keeps the small layers in registers), `lz` (1.1 to 1.2 times C and Rust), `vm` (1.1 times both: the checks) and, against Blood, in `grid` (1.1 times), and far ahead in
`strsort` and, against Rust and Blood, in `blur` and `uneven`. Optimized builds of these take 0.6 s with Fang, 0.1 s with C, 1.8 s with Rust and 0.8 s with Blood.

Peak memory and processor time of eight ordinary programs, each written in the usual way of its language (`bench/memory`, best of 5):

| | memory, Fang | Rust | time, Fang | Rust |
|---|---:|---:|---:|---:|
| logs: summary of a log of 30 MB | 70 MB | 53 MB | 0.13 s | 0.16 s |
| csv: table to structs to JSON and back | 97 MB | 156 MB | 0.07 s | 0.20 s |
| text: building and changing a large text | 70 MB | 70 MB | 0.04 s | 0.07 s |
| index: which word is in which line | 40 MB | 30 MB | 0.06 s | 0.08 s |
| sortrec: sorting 500,000 records | 76 MB | 57 MB | 0.19 s | 0.28 s |
| graph: shortest ways, a million edges | 40 MB | 36 MB | 0.05 s | 0.08 s |
| longlive: 200,000 customers whose lists change | 67 MB | 47 MB | 0.06 s | 0.15 s |
| lru: cache with 3 million requests | 24 MB | 12 MB | 0.12 s | 0.15 s |

**Fang needs more memory than Rust in seven of the eight**, up to twice as much: loops give memory back in portions, and a list that grows leaves its old block behind until then, where Rust uses both again at once. In processor time Fang is ahead
in all eight.
Rust's own map is slower than others that can be had for it, and Fang has CSV and JSON in its library, which the Rust program does by hand: another choice there would change these numbers.

Debug build of the 14 small programs above (median program, best of 5 builds each): **Fang 3.1 ms**, C 44 ms, Rust 54 ms, Odin 276 ms,
Blood 550 ms. Most of that is start-up, linking and standard-library work that Fang does not have. The compiler
compiles itself, 39,000 lines with the library, in about 0.38 s (debug build); nearly all of that is checking. The optimized build of the same program goes through clang and takes about 39 s.

## Can an AI use a language it has never seen?

Yes, about as well as Rust in the end, not better. Small models got only `fang guide` and task texts; hidden tests judged the programs. In the fourth round both languages
got 16 of 16 programs right at once. In a later comparison of 16 programs each, first versions passed every hidden test in 14 cases for Fang, 16 for Rust and 15 for Odin.
All rounds, what went wrong, and how little so few programs prove: [docs/EVAL.md](docs/EVAL.md).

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

`python3 tests/run.py ./fang` runs about 1,800 checks on both backends in two to three minutes, including the web servers over real sockets, the
example app, certificates from Let's Encrypt's test server, crashes during writes and short runs of the fuzzers. `build.sh` ends by checking that the compiler reproduces itself byte for byte.

- `tests/fuzz.py`: random programs, compared between backends and with and without the prover.
- `tests/fuzz_values.py`: random programs that copy, share and change nested lists and maps, compared with Python.
- `tests/fuzz_share.py`: random functions that hand lists around, compared with a compiler that copies whenever in doubt.
- `tests/fuzz_refs.py`: the same for objects that lead to each other while callers hold references to them, with cases by hand (`tests/ref_loops.txt`) for each thing that keeps this safe.
- `tests/fuzz_tidy.py`: programs whose loops change what lies outside of them; they must print the same whether loops give memory back never, now and then, or in every round while the rest is overwritten. The other tests pass in that mode, too.
- `tests/fuzz_alike.py`, `tests/fuzz_maps.py`, `tests/table_room.py`: branches that are looked up instead of jumped to; maps and sets that grow while something holds them; lists that grow beside a slice of them.
- `tests/wipe_test.py`: searches the memory of running programs for keys and passwords that should be gone. `tests/revoked_test.py`: revoked certificates, and thousands of damaged answers about them.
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

Eight times an AI model was asked to break the language: memory errors, data races, false proofs and silent wrong results came out, most of all in the first rounds. For 1.2 six of them took one part each,
with the security bugs of other languages as a guide, and found more, some of it there since the first version. Every mistake was reproduced and fixed, and almost all have a regression test; what stays as it is, is named there and below. For 1.3 three more examined all that was new before it was published. [What they found](docs/ATTACKS.md).

## Limits

- Young: nobody outside this project has run it in production for long, and nobody outside has examined its safety. Do not put payments, medical devices or anything of that kind on it yet.
- What stays the same in every 1.x, and which modules are still young and may change, is in the last chapter of [the guide](docs/LANGUAGE.md#what-you-can-rely-on).
- No phones. Packages are plain git repositories without a central index, and there are hardly any yet. What a C header writes out as macros with arguments or
  inline functions, `fang bind` cannot use. Windows have no native menus and only Fang's own file dialog, and screen readers see nothing of them.
- Encryption is Fang's own code: checked against published examples, OpenSSL, hundreds of changed messages and real servers, but not by
  outside experts yet. Whether a certificate was revoked it learns only from the server or from `upki`, unless the program calls
  `check_revocation`; and what a program itself keeps of a key or password in a `str` cannot be wiped ([Secrets in memory](docs/LANGUAGE.md#secrets-in-memory)). Examiners are welcome: [where to begin](docs/REVIEW.md), [how to report a hole](SECURITY.md).
- The web server speaks HTTP/1.1, not HTTP/2, and with `std/https` only TLS 1.3. Handlers run one after another; slow work goes into
  `req.work(...)`, which runs beside the server. A request that crashes gets a 500 and the server goes on. On Windows slow work
  that uses the network or starts programs still makes others wait.
- The store keeps all data in memory and belongs to one program at a time. SQLite works through its C library, PostgreSQL with `std/postgres`; there is
  no client for other databases yet.
- Copies are invisible in the source. A function that starts with `var out = page` and is called once per row copies the page every time,
  and until a loop or `scratch` gives that memory back it adds up: one test app used 8.7 GB this way before 0.4.3. The compiler warns about the
  common forms, and `fang copies FILE` lists all copies of lists and maps. `FANG_MEMORY` limits the damage.
- Loops give memory back only where that is certain to be safe. A loop that changes a variable that holds slices or functions does not, nor does any in a program that calls C, and recursion without a loop gives nothing back until it is over: an interpreter that walks over a tree and works out `fib(32)` that way takes 0.2 to 1.1 GB, depending on how it keeps its variables.
- After a power cut, a store can refuse to open because changes that were never synced reached the disk in part. It says where to cut the file; everything up to the last `db.sync()` is there.
- There are no interfaces or traits; a struct of functions does that job. Debuggers work on `-g` builds, which are not optimized.
- The dev backend runs `par for` on one thread.
- A crash names its line; the way there (which function called which) is shown on Linux (x64, and arm64 with `--release`), Windows and macOS, but not in programs for macOS that were built on another system, nor on FreeBSD, RISC-V and the web.
- Safety is designed, tested and fuzzed, not formally proven. Version 0.1 had several holes that only outside attack found; assume some remain.
- `hunt` finds bugs, it does not show their absence. It tries generic functions with whole numbers only,
  skips functions that take functions, and cannot meet very narrow `requires`.
- `--allow read=DIR`, `write=DIR` and `connect=HOST:PORT` need Linux 5.13 or later; on other systems only whole kinds of access can be allowed, and only the compiler checks them. `run` lets the started program do anything, and there is no lock in the kernel then.
- Not measured: Anthropic's Rattle, whose bootstrap needs 32 GB of memory and four to six hours. It proves programs down to their machine code, which Fang does not attempt.

## Licence

MIT, see `LICENSE`. The fonts in `site/fonts` have their own open licences next to them.
