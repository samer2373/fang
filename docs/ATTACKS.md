# Who tried to break Fang, and what they found

All of them were AI models asked to do it; nobody outside the project has examined it yet.

Two other AI models, GPT-6 Astra and Claude Fable 5.2, were asked to break Fang after version 0.1. Together with what turned up here
while fixing, they found memory errors, data races, false proofs, wrong results and crashes. Every one of them was reproduced and fixed, and
almost all have a regression test.

A second, deeper round found more: seven ways to get a wrong proof or a different result in one of the two backends, a web server that
could be made to use gigabytes by a slow chunked upload, a store that lost data after a crash in its very first write, and inaccurate
`pow`. These are fixed too. It also showed a trap in the language itself, see *Limits* in the README (copies in loops).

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
the variable got a new value left two lists sharing memory. All are fixed; `tests/fuzz_share.py` and `tests/fuzz_sums.py` would find them again.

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


## The security round of version 1.2

Six agents (Claude Opus 5.6 and Claude Fable 5.2) took one part each: the compiler, the web server with WebSocket and `fetch`, the encryption, permissions with files and processes, packages and tools, and
everything that reads what strangers send. They first looked up what went wrong in other languages in the last years, and tried the same here. What they found was fixed and has a test wherever one is possible.

What other languages had, and how it stood here:

| Elsewhere | Here |
|---|---|
| Arguments for `.bat` files start other programs ([Rust, CVE-2024-43402](https://blog.rust-lang.org/2024/09/04/cve-2024-43402/)) | the same mistake, since the first version for Windows. The first repair worked under Wine and failed on a real Windows; the tests on GitHub now run it there |
| Git dependencies that run code while they are fetched ([pnpm, CVE-2025-69264](https://github.com/advisories/GHSA-379q-355j-w6rj)) | the same kind: settings inside `vendor/NAME/.git` started programs |
| A length of 32 bits that wraps, so that data is read as commands (PostgreSQL drivers, CVE-2024-27304) | possible by reading the code with more than 4 GB; now limited to 1 GB |
| A server and the proxy before it read a request differently ([Crystal](https://crystal-lang.org/2026/05/26/http-request-smuggling-vulnerability-in-http-server/)) | the case itself was refused, but control characters in lengths and chunks were not |
| A check for a link, which is then followed ([Rust, CVE-2022-21658](https://blog.rust-lang.org/2022/01/20/cve-2022-21658/)) | `replace_file` and the store followed links under names that could be guessed |
| Line breaks in outgoing addresses and headers ([Nim](https://consensys.io/diligence/vulnerabilities/nim-httpclient-header-crlf-injection/), [Swift](https://nvd.nist.gov/vuln/detail/CVE-2026-64785)) | refused before |
| Searches and keys that take quadratic time | `find`, `rfind`, and not-a-number as a key |

The worst of what was there in 1.0 and 1.1:

- A type of more than 4 GB had a size that wrapped around, and safe code could reach memory that was not its own.
- A slice could show memory that was given back, after a call in whose loops new values went into the list and came out again. It takes some million rounds. `tests/fuzz_callee.py` makes such programs.
- After a `scratch` block with a `par for` in it, a text made in another thread could be changed later by joining onto a slice of its beginning.
- A store file made to do harm led to memory errors when it was opened.
- A project or package from a stranger could start programs, or write outside its folder, when `fang add` or `fang check --locked` looked at it; and changed code could pass `--locked`.
- While this version was made, its new speed work was attacked on its own and together (`tests/fuzz_mixed.py`, `tests/fuzz_index.py`). One missing index check turned up, in a loop where the list was also handed to a call
  as `mut`. It was repaired before any release.
- RSA signing took steps that depended on the private key, because clang made a branch out of a mask. `tests/steady_test.py` now watches every step of the optimized code. Until 1.3 a secret number that began with a zero byte still saved one step.

What was left open at first, and is now settled:

- A name that leads to another address later (DNS rebinding) let a web page talk to a server on your own computer. `srv.only_hosts([...])` answers requests for any other name with 421; `localhost`, `*.localhost`, `127.x.x.x`
  and `[::1]` always count. `fang new` writes it, and the examples use it. A server without that line takes every name as before, because behind a proxy only you know the right ones.
- `find_all`, `replace` and `split` of std/regex took quadratic time with an expression like `x*y|x`, as in Go and Rust. Now all expressions take time in proportion to the text. A loop of your own around `find_from` is still many searches.
- `show(ys[0..6], grow(mut ys))` showed the old or the new values, depending on how much room the list had. Now the list always moves when it grows there, in both backends, so the slice shows what was written until then (`tests/table_room.py`).
  Two rare forms are left: the slice comes out of a function that got `mut rows[next()]`, a place that cannot be worked out twice, or out of things that refer to each other in a circle, more than one reference away.
- A `Map` written as its two lists with different lengths stops where it is made, and not at some later access.
- `fang bind` leaves out macros that double each other, and the C compiler that it asks gets a limit on time and memory.
- Keys and what is made of them are wiped once they are not needed any more; `tests/wipe_test.py` searches the memory of running programs for them. What stays is what a program holds in a `str`, such as a password from a form, and
  what the system copies: [Secrets in memory](LANGUAGE.md#secrets-in-memory).
- A revoked certificate is refused if the server sends word of it, or if the files of `upki` on the computer know it; `check_revocation(true)` fetches the lists of the authorities too.

Before 1.3 was published, three agents who had not written it examined what was new, and found eight mistakes. Six never reached a release: a loop could give memory back in one of its branches while a text of the same round was still
read, a map that grew while it was read searched its old slots, an overflow in a `match` of similar arms went unnoticed in release builds, builds of functions that call each other took minutes, a list of revoked certificates could take all
memory before its signature was looked at, and `only_hosts` accepted names with something behind them. Two were older: `a.union(b)` changed `a`, and 1.2.0 refused `pbkdf2` in `par for`. Each has a test, and `tests/fuzz_tidy.py`, `tests/fuzz_alike.py` and the new
`tests/fuzz_maps.py` now make such programs.

Left as it is, and worth knowing: with neither of these, a revoked certificate passes; without Landlock (Linux 5.13) a program can read the variables of the one that started it.
