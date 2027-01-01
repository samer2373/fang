# For someone who examines Fang

This page is meant to save a reviewer the first days: what is promised, which code each promise rests on, what was tried already, and where we would look first. Nothing here replaces looking for yourself.

## Set up

`./build.sh` needs clang and takes one to two minutes. `python3 tests/run.py ./fang` is the whole suite (about three minutes, 8 GB); `tests/fuzz*.py` and `tests/table_*.py` say in their first lines how they are called.
`fang emit-c FILE` shows the C that a release build gives to clang. `FANG_TIDY=1` makes every loop give memory back in every round and overwrites it: most memory errors show at once then.
`bootstrap/check.sh` shows that the compiler in the repository comes from its source: it builds 1.0.0 and goes from there.

## What is promised, and what it rests on

| promise | rests on | lines |
|---|---|---:|
| Code without C functions does not read or write memory that is not its own, and has no data races | `src/check.fang` (types, `mut`, sharing between threads), `src/views.fang` (slices do not outlive their list), `src/tidy.fang` and the end of `std/core.fang` (when memory is given back), `src/lend.fang` (structs by address), `src/prelude.c` (the arena) | 14,400 |
| An index or overflow check is only left out where it cannot fail | `src/prove.fang`, `src/ends.fang`, `src/widths.fang`, `src/quick.fang`, `src/carry.fang` | 3,000 |
| Development and release builds do the same | `src/emit_x86.fang`, `src/emit_c.fang`; then clang | 5,100 |
| `--allow` and `--env` hold | the check of permissions in `src/check.fang`; on Linux also a filter for system calls (seccomp) and, for folders, files and ports, Landlock, both set up at the end of `std/hunt.fang`. Other systems have the compiler's part only | 300 |
| Adding, checking and compiling a package starts nothing and writes only where it should | `src/pkg.fang`, `src/touch.fang`, `src/main.fang` | 1,700 |
| The TLS client talks to whom it says, and nobody else reads along | `std/tls.fang`, `std/crypto.fang` | 2,600 |
| A request cannot stop a server or be read in two ways | `std/http.fang`, `std/https.fang`, `std/live.fang` | 2,200 |
| Data from strangers is refused or read, in time in proportion to its length | `std/json.fang`, `std/regex.fang`, `std/zip.fang`, `std/image.fang`, `std/csv.fang`, `std/store.fang` | 4,900 |

Not promised: anything once a program calls C; secrecy against somebody who can read the memory of the process or measure the machine closely (operations on secrets avoid branches and table look-ups, `tests/steady_test.py` watches that, but nobody has
measured it on hardware); protection from a program you run with every permission.

## Where we would look first

1. **Giving memory back.** The compiler decides which loops may overwrite what a round left behind. A place that it overlooks is a use after free in safe code. This had the most and the worst mistakes, and the last of them was found in version 1.2.
2. **Checks that are left out.** A wrong range is a read outside of a list. `tests/fuzz_index.py` and `tests/fuzz_mixed.py` look for it with random programs; a clever person finds what random programs do not.
3. **Big-number arithmetic and curves in `std/tls.fang`.** Compared with other libraries on many random values. Rare carries are exactly what such tests miss.
4. **Certificates.** Paths, name limits, rules of the authorities. About 500,000 altered ones were compared with OpenSSL.
5. **What two parsers see differently**: HTTP behind a proxy, ZIP files, JSON with the same key twice.

## What has been tried

[ATTACKS.md](ATTACKS.md) has all rounds with what they found. All attackers were AI models, several of them of the same family as the one that wrote the code, so they may share its blind spots. That is the best reason for a person to look.

## What we would like to know

Not a seal. A list of what is wrong, and an opinion on which of these promises should be made more narrowly.
