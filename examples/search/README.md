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
| --color | Force ANSI highlighting. Off by default and in JSON |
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

The VM evaluates suffixes in reverse, memoizing the preferred end at each
instruction in two alternating rows. A nullable loop body can depend on an
unresolved continuation. Its cell records either a constant or that
continuation with a fallback. A second sweep substitutes loop results from
outside in. Each instruction is visited a constant number of times per code
point, including on failure. For expanded program size P including class
ranges and line length N the bound is O(PN) time and O(P) working space for
selection. Preview adds O(N) end offsets and spans, plus output. Finding
all matches never restarts the VM at each candidate. This uses dynamic
programming in place of a DFA cache.

An unconditional literal run can skip whole stretches of a file before
line splitting. Pure literals bypass the VM. Short needles use Horspool
with at most 32 comparisons per alignment. Longer ones use KMP, retaining
failure links even after a rejected whole-word boundary.

## Walking and memory

Each directory inherits ordered .gitignore rules. Patterns without interior
slashes match basenames, leading slashes anchor, trailing slashes require
directories, and `**/` can consume zero or more components. A pruned directory
cannot be re-included from inside it. Globs operate on bytes and support
`*`, `?`, bracket ranges and simple escapes. No global excludes, parent rules
above the search root, Git index, POSIX named classes or full Git escape
grammar. Hidden entries stay hidden unless requested.

File reads are serial. Up to 48 files are accumulated while below 4 MiB
before the next read. A parallel loop searches the batch, then the main
thread writes in order. FANG_THREADS limits workers. Each batch and child
walk has a scratch region that releases worker allocations too. Live memory
depends on listings and rules on the current directory stack, the batch,
largest file and rendered output. One file can exceed the batch threshold.
Stdin, files and directory listings are read whole. Large replacements,
huge single files and very wide directories can use substantial memory.

**Use on trusted source trees.** Fang follows symlinks, including links
outside the root. Linked subtrees can repeat. A depth guard reports an
error beyond 64 levels. Special files such as FIFOs can block.

## Reproduction

```sh
./fang check examples/search/main.fang
./fang test examples/search/main.fang
./fang hunt examples/search/main.fang --runs 10000
python3 examples/search/test.py ./fang
python3 examples/search/bench.py ./fang
```

Python is only for testing and measurement. Tests build in temporary
directories. Run on Linux x86-64, i7-11800H, Fang 0.2.0, Python 3.14.4,
Git 2.56.1, ripgrep 16.0.0 and GNU grep 3.12. Release runs used four Fang
workers in a 2 GiB systemd scope with swap disabled.

- Four native tests passed on both backends. Hunt passed 10,000 inputs
  each for literal search against std.find and glob invariants.
- 103,000 first spans including misses agreed with Python re. Seeds 82013
  and 41 cover 48,000 mixed ASCII/Unicode pairs and 55,000 nested cases.
- 187 paths agreed with git check-ignore. 27 whole-command comparisons
  with rg over src, std and examples agreed after sorting records.
- On 250k, 500k and 1M failing a bytes, `(a*)*b` took 0.5, 1.4 and 1.8 ms.
  The equivalent `(a*)*[b]` bypassed the filter and took 8.0, 18.1 and
  28.3 ms including process startup and stdin.
- With FANG_MEMORY=64 and four copies of /usr/include as arguments to
  `search -c namespace`, /usr/bin/time reported 12,340 KiB peak RSS over
  27,976 file visits and 448,741,916 bytes.

### Warm-cache wall times

The benchmark uses /usr/include, 6,994 files including symlink targets,
112,185,479 bytes. Each tool gets one warm-up then five timed runs per
case with rotating order. Medians in milliseconds include process startup,
walking and reading count output through a pipe. LC_ALL=C, all files as
text, hidden included, ignores off, symlinks followed, rg -j4 with Unicode
off, grep -R with ERE for the regex. Each run's selected line total is
checked. GNU grep also prints zero counts.

| Pattern | Lines | search | grep | rg |
|---|---:|---:|---:|---:|
| `namespace` literal | 16,032 | 90.2 | 77.6 | 18.2 |
| `NameSpace` folded | 17,964 | 97.4 | 87.9 | 21.2 |
| `struct [A-Za-z_][A-Za-z_0-9]*` | 33,120 | 121.6 | 96.8 | 19.4 |
| literal space | 2,196,236 | 122.6 | 85.1 | 35.1 |
| absent literal | 0 | 76.9 | 46.1 | 15.5 |

Both tools beat search in every case. Even the absent needle pays for
serial metadata, reads and scalar scanning. The regex here has a useful
required string. Unfiltered expressions visit every state on every code
point and can be considerably slower.

### Fang limitations encountered

These are language or library gaps and deliberate restrictions. No confirmed
compiler miscompilation. Each snippet is a separate input to `fang check`.

Parallel reads produce `par-io`. The suggested fix mentions collecting
results and printing afterwards even when the offending operation is a read.
The walker preloads the input batch.

```
fn main() {
    let out = [""; 8]
    par for i in 0..8 { out[i] = read_file("README.md") ?? "" }
    print(out[0].len)
}
```

The filesystem exposes size, modified time and is_dir only. This gives
`unknown-field`. There is no lstat or regular-file check.

```
use "std/fs"
fn main() { print(file_info(".")!.is_symlink) }
```

No file handle API for incremental input. This gives `unknown-function`.

```
use "std/fs"
fn main() { print(open_file("README.md")) }
```

No terminal detection API. This gives `unknown-function`, so color is opt-in.

```
fn main() { print(isatty(1)) }
```

An outer growable buffer cannot be extended inside per-line scratch
(`scratch-escape`). Selection can return a boolean from scratch. Rendered
text and preview intermediates live until the end of the batch.

```
fn main() {
    var b = List<u8>{}
    scratch { b.add("hi") }
    print(b.str())
}
```
