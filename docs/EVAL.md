# Can an AI use a language it has never seen?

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

