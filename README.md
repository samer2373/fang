<img src="brand/social.png" alt="Fang. Code review, compiled." width="640">

# Fang

A small, memory-safe, self-hosted programming language for code that is written by AI and has to be
trusted by people, with what a web app needs built in. Version 0.2. Linux, macOS, Windows and WebAssembly.

```
./build.sh                                  # about 20 s; needs clang (Windows: ./build.ps1 and zig)
./fang run examples/wordcount.fang < README.md  # native code in milliseconds, no LLVM, no linker
./fang hunt examples/hunt.fang --grade      # let the compiler attack the contracts
./fang guide                                # the whole language in one page: give it to your agent
./fang new myapp                            # a web app with accounts, JSON API and storage to start from
```

## Building apps

`fang new myapp` copies `examples/tasks`: accounts, sessions, a JSON API, a page and storage in one 200-line file, with
tests that start it and talk to it. `fang build` turns an app into one static file of about 100 KB.

The compiler carries these modules, so there is nothing to download: `std/http` (server), `std/store` (storage that
survives crashes), `std/json`, `std/fetch` (calls to other servers, through `curl`), `std/crypto`, `std/random`, `std/time`,
`std/fs`, `std/csv`, `std/window` and `std/draw` (desktop windows, text and drawing). `fang fmt` tidies code, `editors/` has VS Code support, and `docs/LANGUAGE.md` describes all of it.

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
| [sheet](examples/sheet) | a desktop spreadsheet with 44 functions, charts and undo. Computes 200,000 formulas in 40 ms |
| [voxel](examples/voxel) | a 3D engine that follows light with the processor, and a world to dig and build in |
| [sql](examples/sql) | an SQL database: B+ trees, joins, subqueries, transactions. 15,000 random queries give the answers of SQLite |
| [search](examples/search) | a code search tool with its own regular expressions. Faster than GNU grep (which uses one thread) in all five cases measured, slower than ripgrep in four of them |

`sheet` and `voxel` open their own windows on Linux, Windows, macOS and in a browser, from the same source and without any library.
Their pages say how they were measured and where they lose.

![The voxel world](docs/images/voxel.jpg)

## The idea

An agent writes code faster than anyone can review it. So Fang moves the review into the compiler:

1. **`fang hunt`** reads the types and contracts of your functions, writes the generators itself, runs
   thousands of inputs in a locked child process, and returns the *smallest* failing input as a test.
2. **`fang hunt --grade`** judges the contracts. It plants small bugs in your code and lists the ones your
   contracts did not notice. 25 altered programs are compiled and attacked in about 0.3 s, which is
   practical because a compile takes about 2 ms.
3. **`fang audit` / `--allow`** list what a program can touch, with the call chain, refuse the rest at
   compile time, and lock the process in the kernel as well.
4. **`fang prove`** removes run-time checks it can prove. `prove x` makes that mandatory.

Property testing, mutation testing, contracts and sandboxes all existed before. What is unusual is having
them in one 2 ms compiler with nothing to install, configure or write.

No garbage collector, no lifetimes, no `unsafe`: memory lives in arenas, `scratch { }` gives it back, and the
compiler rejects anything that would escape. `par for` rejects data races at compile time and gives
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

One run per cell with one model, and round 2 is at the ceiling for both, so this shows parity on small
programs, not superiority. Round 1 also exposed a memory-corruption bug in the dev backend (an ignored
struct or optional result was written through a wrong pointer). It is fixed, tested and now fuzzed.

## Speed

i7-11800H, all compilers at their optimizing settings, best of 10 interleaved rounds, seconds. Fang asks
Linux for huge pages, which the others do not; "4k" is Fang without that.

| | Fang | Fang 4k | Rust 1.99.1 | Odin 2026-12 | Blood 0.0.23 | C (clang 21) |
|---|---:|---:|---:|---:|---:|---:|
| fib | 0.550 | 0.550 | **0.512** | 0.553 | 0.873 | 0.550 |
| nbody | 0.603 | 0.601 | 0.709 | 0.608 | 0.649 | **0.555** |
| spectral | 0.159 | **0.158** | 0.162 | 0.162 | 0.369 | 0.159 |
| mandel | 0.741 | **0.740** | 0.940 | 0.941 | 0.941 | 0.943 |
| matmul | **0.147** | 0.155 | 0.172 | 0.174 | 0.176 | 0.170 |
| sieve | 0.117 | 0.138 | 0.098 | 0.138 | 0.141 | **0.080** |
| trees | **0.281** | 0.285 | 0.366 | 0.386 | 0.414 | 0.374 |
| hashmap | **0.053** | 0.068 | 0.079 | 0.070 | 0.069 | 0.065 |
| sort | **0.142** | 0.171 | 0.181 | 0.255 | 0.204 | 0.208 |
| dot | **0.325** | 0.357 | 0.370 | 0.369 | 0.347 | 0.335 |
| spectral_par | 0.023 | **0.023** | 0.028 | 0.031 | 0.059 | 0.029 |
| mandel_par | 0.057 | **0.057** | 0.071 | 0.071 | 0.071 | 0.071 |
| matmul_par | **0.022** | 0.026 | 0.032 | 0.029 | 0.033 | 0.026 |
| dot_par | 0.197 | 0.182 | **0.178** | 0.179 | 0.184 | 0.179 |

Compared by geometric mean, Fang takes the same time as C within a few percent once huge pages are off:
Rust takes 9% longer, C 4%, Odin 14%, Blood 30%. With huge pages: 16%, 10%, 21%, 39%.
**Fang loses** `sieve` (clearly, to C and Rust), `nbody` to C, `fib` to Rust, and `dot_par` narrowly to
most. Without huge pages it also trails C in `hashmap` and `dot`. Its lead in
`mandel` comes from fusing `a*b+c` by default. Fang, Rust, Odin, Blood and C all use LLVM for this, so large
differences should not be expected. See `bench/NOTES.md`.

The table was measured with version 0.1. Ten of these programs, timed again next to each other on a busier machine, took
between 0.93 and 1.06 times as long with version 0.2, with no trend either way.

Debug build of one small program (median of 14): **Fang 1.9 ms**, C 48 ms, Rust 59 ms, Odin 293 ms,
Blood 577 ms. Most of that is start-up, linking and standard-library work that Fang does not have. The compiler
compiles its own 13,500 lines in about 30 ms.

## Platforms

| | how it was tested |
|---|---|
| Linux x86-64 | everything, on this machine |
| Linux arm64 | the language, library and trap tests, the tools and the example web app, on GitHub's ARM machines |
| macOS arm64 | the same, there and on a real M5 Mac, where windows, the spreadsheet and the voxel world were tried too |
| macOS x64 | the same on GitHub's Intel Macs; no window opened there yet |
| Windows x64 | the same on GitHub's Windows machines; windows only in Wine |
| WebAssembly | the language, library and trap tests in Node, and a page with files, storage and input in Chrome |
| Linux riscv64 | those tests in an emulator |
| Windows arm64, FreeBSD x64 | they build; nobody has run them yet |

`fang build --target NAME` builds for any of them from any of them. `tests/platform_test.py` runs the tests elsewhere, and
`.github/workflows/test.yml` does it on real machines. On Windows `build.ps1` builds the compiler. What differs between systems is in
`docs/LANGUAGE.md`, *Other systems*.

## Tests

`python3 tests/run.py ./fang` runs 401 checks on both backends in about 30 s, including the web server over real sockets, the
example app, crashes during writes and short runs of the fuzzers. `build.sh` ends by checking that the compiler reproduces itself byte for byte.

- `tests/fuzz.py`: random programs, compared between backends and with and without the prover.
- `tests/fuzz_values.py`: random programs that copy, share and change nested lists and maps, compared with Python.
- `tests/fuzz_math.py`: `exp ln pow` and others against exact arithmetic.
- `tests/store_full_test.py`: the store on a real 3 MB disk that is full, killed at random. `tests/store_power_test.py`: the same file as a
  power cut could leave it, rebuilt from the recorded disk operations with unsynced writes missing.
- `tests/fuzz_syntax.py`: damaged programs; the compiler must answer, not crash.

Two other AI models, GPT-6 Astra and Claude Fable 5.2, were asked to break Fang after version 0.1. Together with what turned up here
while fixing, they found memory errors, data races, false proofs, wrong results and crashes. Every one of them was reproduced and fixed, and
almost all have a regression test.

A second, deeper round found more: seven ways to get a wrong proof or a different result in one of the two backends, a web server that
could be made to use gigabytes by a slow chunked upload, a store that lost data after a crash in its very first write, and inaccurate
`pow`. These are fixed too. It also showed a trap in the language itself, below under *Limits* (copies in loops).

## Limits

- No package manager, phones, or way to call C libraries. Windows are pixels, events and a clipboard: buttons and menus you draw yourself.
- The web server speaks plain HTTP (put Caddy or nginx in front for HTTPS), handles one request at a time, and stops if a
  handler traps, so it needs something like systemd to restart it. Hashing a password takes about half a second, during which others wait.
- The store keeps all data in memory and belongs to one program at a time. There are no clients for SQL databases, and no WebSockets.
- Copies are invisible in the source. A function that starts with `var out = page` and is called once per row copies the page every time,
  and that memory comes back only when the `scratch` block ends: one test app used 8.7 GB this way. The compiler warns about two
  common forms, not about every one. `FANG_MEMORY` limits the damage.
- After a power cut, a store can refuse to open because changes that were never synced reached the disk in part. It says where to cut the file; everything up to the last `db.sync()` is there.
- Lambdas do not capture variables. There are no interfaces or traits, and no debugger support.
- `--release` wraps on integer overflow; `--dev` traps. The dev backend runs `par for` on one thread.
- Unlimited recursion ends in a segmentation fault (a guard page stops it), not a neat message.
- Safety is designed, tested and fuzzed, not formally proven. Version 0.1 had several holes that only outside attack found; assume some remain.
- `hunt` finds bugs, it does not show their absence. It skips generic functions, maps and function
  parameters, and cannot meet very narrow `requires`.
- `--allow` covers whole kinds of access, not single paths. `run` lets the started program do anything.
- Not measured: Anthropic's Rattle, whose bootstrap takes hours.

## Licence

MIT, see `LICENSE`. The fonts in `site/fonts` have their own open licences next to them.
