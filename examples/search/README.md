# search

A line-oriented source searcher written in Fang. The release executable needs no
regex library, shell commands or installed runtime. Build from the Fang root.

```sh
./build.sh
./fang build --release examples/search/main.fang -o search
./search -ntfang 'fn \w+\(' src
./search -iwC2 'todo|fixme' .
./search -g '**/*.fang' -g '!test*' --json 'assert\b'
./search --replace 'new_name' -w old_name src
printf 'alpha\nbeta\n' | ./search -n '^a' -
```

Paths default to the current directory. Use a single dash for stdin and
two dashes to end option parsing. Short flags combine. See --help for types.

| Option | Behavior |
|---|---|
| -F, -i, -w | Literal, ASCII case folding, require nonword neighbors |
| -v, -n | Invert selection, show one-based line numbers |
| -c, -l | Count selected lines in matching files, or stop at the first hit per file and list paths |
| -A N, -B N, -C N | After, before, both. Overlapping ranges merge |
| -g GLOB | Ordered include or !exclude rules relative to each search root. Quote shell wildcards |
| -t TYPE | Include file extensions for any requested type, intersected with globs |
| --hidden, --no-ignore, -a or --text | Visit dot entries, disable .gitignore, search files containing NUL |
| -r TEXT or --replace TEXT | Preview literal replacements of every nonoverlapping match. Never writes files |
| --color, --color=never | Force or disable ANSI highlighting. Automatic on terminals, off in JSON |
| --json | JSON Lines with path, line, text and context. Counts use path and count, lists use path strings |
| --stats | File, byte, selection, error and elapsed totals on stderr. With -l only first hits count |

Exit 0 for any selection, 1 for none, 2 for argument, pattern or file errors.
Fang itself exits 1 on stdout failure. A single explicit file omits path
prefixes. Explicit files bypass traversal filters. Directory order is sorted
depth-first by component in argument order. LF separates lines, a trailing CR
is stripped, and a final newline does not invent another line.

## Matching

The recursive descent parser builds an ordered Thompson program. It supports
literals, dot, bracket classes and ranges, `^` and `$`, `\d \w \s \b`, escaped
punctuation, `\t \r \n`, grouping including `(?:...)`, alternation, `* + ? {m}`
`{m,} {m,n}` and lazy suffixes. There are no captures, backreferences, inline
flags or lookaround. Match priority is leftmost first, then branch order and
greediness as in Python re.ASCII. After an empty match preview advances one
code point, skipping any nonempty alternative at that same position.
Dot and classes consume UTF-8 code points. Invalid bytes decode individually
as U+FFFD in the VM. Literal filters compare bytes. Word, digit, space and
case operations are ASCII. Diagnostics count bytes. Expansion limits are
8192 pattern bytes, 64 nested groups, 1000 per count, 4096 instructions
and guards on compiler depth and expansion work. Use -F for long literals.

For line selection, programs of up to 63 instructions without position
assertions use a lazy byte DFA. Each state fits in one integer. At compile
time we close epsilon edges and build 256 byte masks. At run time a
256-slot cache maps the intersection of state and byte mask to the next
state. On a miss, at most 62 bit sets are combined. Eviction changes cost,
never the answer. Patterns that need Unicode decoding fall back on a
non-ASCII byte. Rendering, assertions and large programs use the ordered VM.

The VM evaluates suffixes in reverse, memoizing the preferred end at each
instruction in two alternating rows. A nullable loop body can depend on an
unresolved continuation. Its cell records either a constant or that
continuation with a fallback. A second sweep substitutes loop results from
outside in. Each instruction is visited a constant number of times per code
point, including on failure. For expanded program size P including class
ranges and line length N the bound is O(PN) time and O(P) working space for
selection. Preview adds O(N) end offsets and spans, plus output. Finding
all matches never restarts the VM at each candidate.

An unconditional literal run can skip whole stretches of a file before
line splitting. Pure literals bypass the VM. Short case-sensitive
needles use Fang's eight-byte find/index operations. Folded searches use
Horspool with a two-case shift table. Needles over 32 bytes use KMP, retaining
failure links even after a rejected whole-word boundary.

## Walking and memory

Each directory inherits ordered .gitignore rules. Patterns without interior
slashes match basenames, leading slashes anchor, trailing slashes require
directories, and `**/` can consume zero or more components. A pruned directory
cannot be re-included from inside it. Globs operate on bytes and support
`*`, `?`, bracket ranges and simple escapes. No global excludes, parent rules
above the search root, Git index, POSIX named classes or full Git escape
grammar. Hidden entries stay hidden unless requested.

The walker expands up to 128 folders in parallel per window and replaces
each directory with its sorted children. A frontier splits at 8192 jobs.
This keeps depth-first output order while sharing work across siblings.
The depth limit is 128. Directory listings and ignore rules on the active
stack stay live. A single very wide directory can still cost substantial RAM.

Each worker reads and searches a file in one operation. Batches contain up
to 2048 files. For rendered output we stop adding files at 16 MiB of input.
Large files get early slots in separate runtime chunks, then small files
fill the gaps. The main thread restores output order. Count and list modes
release file data in per-worker scratch immediately. Other output survives
until the batch ends. Stdin and individual files are read whole. A single
large file, long line or large replacement can exceed the batch threshold.

Links are skipped, including .gitignore links. The filesystem API has no
regular-file predicate. We skip zero-length entries, including common Unix
FIFOs, devices, sockets and empty files. Empty files therefore do not count
towards --stats. Use ordinary source trees. A special file with positive
reported size, a link in an explicit path's ancestors or a concurrent file
swap cannot be ruled out. The byte statistic uses sizes at discovery.

## Reproduction

```sh
./fang check examples/search/main.fang
./fang test examples/search/main.fang
./fang hunt examples/search/main.fang --runs 10000
python3 examples/search/test.py ./fang
python3 examples/search/bench.py ./fang /usr/include 9
```

Python is only for testing and measurement. Tests build in temporary
directories. Run on Linux x86-64, i7-11800H, Fang 0.2.0, Python 3.14.4,
Git 2.56.1, ripgrep 16.0.0 and GNU grep 3.12. Release tests used four Fang
workers in a 2 GiB systemd scope with swap disabled. Benchmark workers are
listed below.

- Four native tests passed on both backends. Hunt passed 10,000 inputs
  each for literal search against std.find and glob invariants.
- 103,000 first spans including misses agreed with Python re. Seeds 82013
  and 41 cover 48,000 mixed ASCII/Unicode pairs and 55,000 nested cases.
  The probe also checks DFA selection against the ordered VM where applicable.
- 187 paths agreed with git check-ignore. 27 whole-command comparisons
  with rg over src, std and examples agreed after sorting records.
- Additional tests covered 450 files across 150 directories, mixed sizes,
  link cycles, broken links, FIFOs, a Unix socket and a pseudo-terminal.
- On 250k, 500k and 1M failing a bytes, `(a*)*b` took 0.6, 0.7 and 1.1 ms.
  The equivalent `(a*)*[b]` bypassed the filter and took 1.9, 2.4 and
  4.4 ms including process startup and stdin. The full test script took 2.81 s.
- With FANG_MEMORY=64, FANG_THREADS=12 and four copies of /usr/include
  as arguments to `search -c namespace`, /usr/bin/time reported 56,444 KiB
  peak RSS over 25,512 file visits and 321,668,232 bytes.

### Warm-cache wall times

/usr/include contained 6,378 nonempty regular files totalling 80,417,058
bytes. Each tool got one warm-up then nine timed runs per case rotating
the order. Medians in milliseconds include process startup, walking and
reading count output through a pipe. LC_ALL=C, all files as text, hidden
included, ignores off, no following symlinks. Fang used 12 threads. rg
chose its default 12 (checked with --debug), Unicode off for ASCII
semantics. GNU grep ran single-threaded with -r and ERE for the regex.
The script checks every file's nonzero count across all runs. GNU grep
also prints zero counts. The script took 8.63 s.

| Pattern | Lines | search | grep | rg |
|---|---:|---:|---:|---:|
| `namespace` literal | 15,772 | 12.8 | 62.1 | 11.3 |
| `NameSpace` folded | 17,597 | 20.5 | 77.9 | 17.4 |
| `struct [A-Za-z_][A-Za-z_0-9]*` | 32,057 | 21.4 | 88.8 | 18.3 |
| literal space | 1,654,929 | 27.5 | 107.8 | 42.6 |
| absent literal | 0 | 17.8 | 48.1 | 11.6 |

Fang beat grep in all five cases and lost to rg in four, with the largest
relative gap on misses. These are count workloads. Printing, preview and
regexes without a required literal can be more expensive. The machine was
shared and timings varied considerably. A busier nine-run measurement of
the same build gave 44.0/54.8/52.0/42.0/47.7 ms for Fang, respectively,
122.3/125.7/139.1/141.0/68.7 for grep and 59.1/57.7/62.4/111.4/28.7
for rg. The previous implementation followed links and read 112 MB here,
so comparing its old table directly would overstate the improvement.

### Profiling and Fang limitations

Hardware counters were unavailable and the kernel refused perf sampling.
A pre-change strace -f -c of a literal search showed 13,988 reads, 7,522
stats and 1,998 futex calls. Small per-directory batches left workers idle.
The current runtime permits reads inside parallel loops and provides
is_terminal and is_link. No external programs are used by search.

One remaining cost is looking up metadata twice per entry. FileInfo only
has size, modified time and is_dir. This example gives unknown-field.

```
use "std/fs"
fn main() { print(file_info(".")!.is_regular) }
```

A development build with the search batch stubbed out measured 4.88 ms
of traversal alone (seven-run median, 12 threads, warm cache, release
backend). Adding four extra is_link calls after the normal link filter
increased a literal search from 14.42 to 17.46 ms in the same experiment.
That suggests roughly 0.76 ms for one extra lookup per entry. A no-follow
metadata operation returning file kind would also remove the size heuristic.

The compiler rejects returning a struct containing a string from scratch,
even when the string is default empty. This gives scratch-escape.

```
struct Answer { count: i64, text: str }
fn example() -> Answer {
    scratch { return Answer{count: -1} }
    return Answer{}
}
fn main() { print(example()) }
```

The count worker copies plain scalars out and constructs output afterward.
This restriction required a small code change with no known timing penalty.
There is still no streaming file handle API. For example, after importing
std/fs, `fn main() { print(open_file("README.md")) }` gives unknown-function.
Peak memory includes the largest simultaneous reads. No compiler
miscompilation was observed.
