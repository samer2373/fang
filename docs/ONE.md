# What 1.0 has to be

1.0 is a promise, not a number: what compiles with 1.0 goes on compiling and doing the same with every 1.x. It is published when each line here is done; how each was checked stands beside it.

| | what | how it is checked | state |
|---|---|---|---|
| 1 | No known bug that gives a wrong result, breaks memory, or crashes the compiler | all suites and fuzzers, both backends | open |
| 2 | Whatever an older release accepted still compiles and passes its tests | `tests/compat.py NEW OLD TAG`, in CI for each change after 1.0 | open |
| 3 | Nothing in the language or the standard library that we would want to rename or remove later | a review of every public name by people or models who did not write it; each finding is decided and written down | open |
| 4 | Linux, macOS (Intel, Apple), Windows and WebAssembly pass the same tests | CI | open |
| 5 | Attackers find nothing in a last round: compiler, http, json, regex, zip, image, tls, store | separate agents with the task to break it, on the version that is to be 1.0 | open |
| 6 | The guide is right: each program in it compiles | `tests/guide.py` | open |
| 7 | Programs run for hours without growing or stopping | a server under load, and a program that allocates all the time | open |
| 8 | What is not promised is said: no outside security audit, no large user base yet, what is slower than elsewhere | README, guide | open |

## Decided in the review of names and rules (for 3)

Two reviewers who had not written the language read all public names and the guide, with the question what would be regretted after 1.0. What they found and we changed is in
[CHANGES.md](../CHANGES.md) under 0.5.0. What stays as it is, and why:

- `Result<T, str>` in the library, not an error type with kinds: a text says what happened to the one who reads it, and functions that give a kind can be added beside it.
- `keys("")` of a store lists the counters of `next_id`: hiding them would change the files that people have. The guide says so.
- `wait(ms)` of connections, servers and windows has its unit in the guide, not in its name: it is the same everywhere.
- `Store.load` stops the program for a value of another shape: a store that holds something else than the program thinks is a mistake, and `read_json(db.get(k)!)` is there for the other case.
- Headers and cookies with more parts, time zones on Windows, more shapes of CSV, own types for keys: can be added without changing what is there.
