# What 1.0 has to be

1.0 is a promise, not a number: what compiles with 1.0 goes on compiling and doing the same with every 1.x. It is published when each line here is done; how each was checked stands beside it.

| | what | how it is checked | state |
|---|---|---|---|
| 1 | No known bug that gives a wrong result, breaks memory, or crashes the compiler | all suites and fuzzers, both backends | done: two reviewers who had not written the language tested what the guide says with well over a hundred programs; what they found is fixed and has tests, or is decided and written into the guide, and everything passes. That none is known does not mean that there is none |
| 2 | Whatever an older release accepted still compiles and passes its tests | `tests/compat.py NEW OLD TAG`, in CI for each change after 1.0 | done for the changes that are meant: of 120 programs of 0.4.7, 18 are refused by 1.0.0, each for a rule that CHANGES.md lists. From 1.0 on that number has to be 0 |
| 3 | Nothing in the language or the standard library that we would want to rename or remove later | a review of every public name by people or models who did not write it; each finding is decided and written down | done, see below |
| 4 | Linux, macOS (Intel, Apple), Windows and WebAssembly pass the same tests | CI | done, seven jobs |
| 5 | Attackers find nothing in a last round: compiler, http, json, regex, zip, image, tls, store | separate agents with the task to break it, on the version that is to be 1.0 | **in part**: three rounds found and closed many holes. The last one ended early, because the safety filter of the model that did it stopped the task; what it had found by then is fixed. Two reviews for correctness came after it, which do not look for attacks, and 14 million damaged files and texts were given to every reader of the library (`tests/storm.py`) without stopping one or changing a value. Nobody outside of the project has attacked it |
| 6 | The guide is right: each program in it compiles | `tests/guide.py` | done: 42 programs |
| 7 | Programs run for hours without growing or stopping | a server under load, and a program that allocates all the time | done: `tests/long_test.py` ran for 4 hours with a build of a few hours earlier and for 2 hours with one that differs from 1.0.0 only in the version and one hint of the compiler: 7.2 million rounds of requests, none wrong, and the memory at the end was that of the beginning |
| 8 | What is not promised is said: no outside security audit, no large user base yet, what is slower than elsewhere | README, guide | done |

## First things for what comes next

Done in 1.1.0: loops that read what the round before has written (`d[j] = min(d[j - 1], ...)`) keep it in a register. Done in 1.2.0: what made sixteen longer programs slower than C and Rust (`bench/work`), but for a few; and a round of attacks with the security bugs of other languages as a guide. Done in 1.3.0: most of what was still slow among the sixteen, and what that round had left open. Still open:

- With `--release`, the list of calls behind a crash can name the line after the call. The line of the crash itself is right.
- Memory: a list that grows leaves its old, smaller block behind until a loop gives it back, where Rust uses it again at once. Measured in `bench/memory`: 15 MB of the peak of `sortrec`, 10 of `index`, 10 of `logs`, 6 of `longlive` and 4 of `lru`. Using such a
  block again is safe only where nothing can still point into it, and a slice, a lent copy or a reference may. The old slots of a map are the exception, since nothing outside the map ever sees them: they become its next keys or values, if those are whole numbers
  or floats. (More room to grow in place for lists from 1 MB on was tried: 12 MB less for `sortrec`, but up to five times as much for a loop that gives back often.) What `lru` needs beyond that is the copy that moves what is still needed. (How long loops wait before they give back hardly matters for most: waiting a third as long changed seven of the eight programs by nothing.)
- An attack by people who do that for a living.
- Optimized builds of large programs in several pieces at once: the compiler itself takes 38 s in one piece.
- The checks of slices and shared memory, and the proofs, take about two thirds of the time that the compiler needs for large programs.

## Decided in the review of names and rules (for 3)

Two reviewers who had not written the language read all public names and the guide, with the question what would be regretted after 1.0. What they found and we changed is in
[CHANGES.md](../CHANGES.md) under 1.0.0. What stays as it is, and why:

- `Result<T, str>` in the library, not an error type with kinds: a text says what happened to the one who reads it, and functions that give a kind can be added beside it.
- `keys("")` of a store lists the counters of `next_id`: hiding them would change the files that people have. The guide says so.
- `wait(ms)` of connections, servers and windows has its unit in the guide, not in its name: it is the same everywhere.
- `Store.load` stops the program for a value of another shape: a store that holds something else than the program thinks is a mistake, and `read_json(db.get(k)!)` is there for the other case.
- Headers and cookies with more parts, time zones on Windows, more shapes of CSV, own types for keys: can be added without changing what is there.
