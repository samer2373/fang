# SQL in Fang

A single-process, persistent relational database and line-oriented shell. The engine and
shell are Fang code. SQLite is only used by the Python verification scripts. The file is a
Fang store and cannot be opened by SQLite.

From the repository root, with clang installed:

```sh
./build.sh
./fang build --release examples/sql/main.fang -o sql
./sql shop.db
```

Enter one command or a semicolon-separated batch per line. A line is submitted on Enter,
even without a trailing semicolon. There is no prompt, so pipes work the same way.

```sql
BEGIN;
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE orders (id INTEGER PRIMARY KEY, buyer INTEGER, price REAL, paid BOOLEAN);
CREATE INDEX by_buyer ON orders (buyer);
INSERT INTO customers VALUES (1,'Ada'),(2,'Bo'),(3,'Cam');
INSERT INTO orders VALUES (10,1,8.5,true),(11,1,2,false),(12,2,4,true);
COMMIT;
SELECT c.name, count(o.id) AS orders, sum(o.price) AS total FROM customers c LEFT JOIN orders o ON c.id=o.buyer GROUP BY c.name HAVING count(o.id)>0 ORDER BY total DESC;
EXPLAIN SELECT * FROM orders WHERE buyer=1 AND paid;
SELECT name FROM customers WHERE id IN (SELECT buyer FROM orders WHERE paid);
SELECT c.name, (SELECT count(*) FROM orders o WHERE o.buyer=c.id) AS orders FROM customers c ORDER BY c.id;
EXPLAIN SELECT id FROM orders WHERE id BETWEEN 10 AND 12 ORDER BY id DESC LIMIT 2;
```

The first query gives Ada with two orders totaling 10.5 and Bo with one totaling 4.
The plan for the second uses `by_buyer` and checks the whole predicate.

```sh
./sql shop.db "SELECT * FROM orders ORDER BY price DESC LIMIT 2"
./sql shop.db ".export orders" > orders.csv
./sql shop.db "CREATE TABLE copy (id INTEGER PRIMARY KEY, buyer INTEGER, price REAL, paid BOOLEAN)"
./sql shop.db ".import copy orders.csv"
```

- `.tables`, `.schema [table]`, `.json` (one array of arrays per SELECT), `.table` and `.quit`.
- CSV includes a header in schema order. Import appends atomically. Use a path without
  spaces. Boolean values are 0/1. The exact field `\N` is reserved for NULL even when
  quoted, so a text cell containing just those two characters cannot round trip.
- `:memory:` skips disk. In one-shot mode errors exit 1. In the shell an error goes
  to stderr and stops the rest of that line. Earlier successful statements stand.
  An explicit transaction remains open after a statement error. EOF discards open work.

## Pages and transactions

The SQL format is version 2. Export any tables created by the first version with
that version's binary and import the CSV into a new file.

- `tree.fang` implements a B+ tree with integer page links. Branch entries contain
  the inclusive high key and child ID. Leaves are linked in both directions.
  Each non-root page has 16 to 32 entries. Insert splits on return from descent.
  Delete borrows from a sibling or merges pages, repairs both leaf links, propagates
  fence changes and contracts a one-child root. Pages have stable IDs. Strings are
  length-prefixed byte views, signed integers use zigzag varints and reals use
  round-trippable decimal text.
- The table tree maps row ID to packed row. INTEGER PRIMARY KEY supplies the row ID.
  Other tables have a hidden sequence. Secondary keys are (column value, row ID).
  PRIMARY KEY and UNIQUE create implicit indexes. Multiple NULLs in UNIQUE are
  allowed. A secondary lookup follows the row ID into the table tree.
- A point change touches O(log n) pages per tree, including splits and merges.
  A statement uses a private cache of mutable pages. It stages only dirty pages,
  deleted page IDs and table metadata after validation. UPDATE evaluates all
  assignments on the original row. It removes old keys for the matching set before
  installing replacements. Non-indexed predicates must scan to find rows. CREATE
  INDEX visits existing rows and DROP TABLE walks the live pages. These bounds
  describe tree operations at fixed row size. The underlying store can occasionally
  resize its hash table or compact the whole log.
- `storage.fang` reads staged records before committed ones. Empty bytes are
  tombstones. The session's memory store holds uncommitted changes across input
  lines. COMMIT writes all changes in one checksummed `std/store` batch followed by
  `sync()`. Autocommit does the same after each write. ROLLBACK drops staged
  entries. Failed batch commits keep explicit transactions open for retry. A sync
  failure after a successful batch reports uncertain durability.

The standard store supplies file locking, atomic batch replay, torn-tail recovery,
disk-space checks and compaction. Back up the file with the shell closed. A kill can
leave a complete commit whose reply never reached the client. A power cut can leave
partial unsynced writes that make the store refuse to open. See the repository README
for recovery limits.

## Execution

1. `parse.fang` tokenizes case-insensitive identifiers, decimal numbers, strings with
   doubled apostrophes, operators and line comments. A precedence parser stores
   expressions by integer ID. Errors include a zero-based byte offset and lookahead.
   `eval.fang` resolves names to slots and checks arity and aggregate placement.
2. `program.fang` compiles arithmetic, comparisons, logical combinations, constants,
   columns and aggregate registers into postfix programs. Direct loads and simple
   two-column operations bypass the stack. Lazy CASE, subqueries and complex scalar
   operations use the bound expression evaluator.
3. `query.fang` ranks first-source AND terms by unique equality, equality, BETWEEN,
   then one-sided bounds. The column must be on the left and the bounds literal.
   Residual filtering always runs. A compatible single-column ORDER BY can read
   leaf links in either direction and stop at LIMIT. EXPLAIN shows the same choices
   without fetching data pages.
4. A reusable row frame streams through filtering, join probes and aggregation.
   Forward table scans read packed leaf images directly after the initial seek.
   Equijoins build one right-side hash table with chains for duplicate keys.
   Repeated joins to the same table and key reuse that build within a query.
   A self-join on the same required unique column uses the current row directly.
   Other ON predicates use nested loops. LEFT JOIN pads misses with NULL.
5. GROUP BY retains one representative row and running accumulators per group.
   DISTINCT aggregates have their own sets. Empty global aggregates still emit
   one row. Projection and duplicate elimination precede any remaining sort and
   OFFSET/LIMIT. The shell uses a scratch arena per input line. A transaction can
   span lines because the store owns the overlay.

`.profile` toggles nanosecond build, scan/probe and finish timers on stderr.
The host denied `perf record -e cpu-clock:u` (perf_event_paranoid 4). On a warm
100,000-row primary-key self-join, the internal timers showed about 30 ms to build
and 75 ms to probe before the unique-key optimization and direct leaf scan.
Afterward the build took under 0.002 ms and the scan about 7 ms. These are
diagnostic samples. The interleaved measurements below include protocol overhead.
Execution is serial. Shared mutable store handles and order-sensitive aggregate
updates make a parallel reduction a poor fit without another buffering stage.

## Dialect and limits

- CREATE/DROP TABLE, single-column CREATE INDEX, multi-row INSERT VALUES with optional
  column list, UPDATE, DELETE, BEGIN/COMMIT/ROLLBACK. Use inline column constraints.
  No ALTER, foreign-key enforcement, defaults, automatic primary keys, composite keys,
  savepoints or concurrent clients.
- SELECT supports aliases, qualified stars, INNER and LEFT joins, WHERE, GROUP BY,
  HAVING, ORDER BY with ordinals or aliases, DISTINCT, LIMIT/OFFSET, COUNT/SUM/AVG/MIN/MAX
  with optional DISTINCT, CASE, IN, BETWEEN, LIKE and IS [NOT] NULL. Scalar, IN and
  EXISTS subqueries accept qualified references to the immediately enclosing SELECT.
  Uncorrelated subqueries run once. Correlated ones replan per outer row with bound
  parameters, so use selective predicates and small inputs. Scalar SELECT takes the
  first row or NULL. No derived tables, CTEs, windows or set operations. Use aggregate
  expressions directly in HAVING. Bare grouped columns use the first member.
- Scalars include ABS, ROUND, SQRT, LENGTH, LOWER, UPPER, TRIM, SUBSTR, SUBSTRING,
  COALESCE, IFNULL and NULLIF. Byte lengths and byte substrings, ASCII folding,
  bytewise text order, no LIKE escape clause. Use positive one-based substring
  positions and nonnegative lengths. Identifiers are unquoted ASCII. Expression
  nesting and node depth are capped at 64 and 80.
- Predicates use 1/0/NULL. INTEGER accepts exact integral reals, REAL accepts numbers,
  BOOLEAN takes 0/1 and TEXT takes strings. Text used in arithmetic contributes zero.
  Use numeric operands. Integer arithmetic wraps at 64 bits, division by zero yields
  NULL and reals use binary64. No blobs.
- The database fits in RAM by design. Hash builds, sort inputs, final results, modified
  pages and allocations for a single line can be large. Use trusted input and a memory
  limit. No migration or file repair tool. Persistent files are for this example only.

## Reproduce

```sh
./fang check examples/sql/main.fang
./fang test examples/sql/main.fang
./fang hunt examples/sql/main.fang --runs 10000
python3 examples/sql/test.py ./fang
python3 examples/sql/crash.py ./fang
python3 examples/sql/bench.py ./fang
```

The scripts build fresh release binaries. Crash and benchmark runs create temporary
directories on the working filesystem, so run them on persistent storage. Measured
on Linux x86-64, Core i7-11800H, ext4, SQLite 3.46.1, a 2 GiB systemd scope with swap
disabled, and Fang built from the original compiler base `a11668f`.

- Five Fang tests passed. One compares 30,000 pseudo-random inserts, deletes and
  lookups with a sorted list and drains it. It audits occupancy, high keys, uniform
  height and traversal in both directions. Hunt passed 10,000 inputs each for
  lower bound, insert, delete, lookup and LIKE. The tree contracts construct valid
  pages from generated integer sequences and compare against membership. LIKE
  checks small inputs against a dynamic-programming oracle.
- `test.py` took 4.67 s. Seed 9173 generated 1,000 table pairs with shuffled columns,
  random extra columns, 18,084 inserted rows and 15,000 SELECTs across fixed query
  families. All matched SQLite, including updates and deletes with 500 commits and
  500 rollbacks. Floating values use tolerance 1e-10. Another 60 comparisons across
  12 disk opens cover shuffled keys, edits, joins and backward traversal. Shell
  checks cover constraints, plans, DDL rollback and CSV. 20,000 consecutive point
  queries passed under `FANG_MEMORY=32` (arena only, excludes store memory).
- `crash.py` took 7.38 s. 100 SIGKILLs, 66 triggered by observed file growth. All
  200 acknowledged transactions survived and 226 complete transactions were
  recovered. No partial transaction. Each reopen checked both ledgers and the latest
  350,000-byte payload. Counts vary with scheduling. This tests process death. It
  cannot prove which system call was interrupted or simulate power loss.

### Benchmarks

`bench.py` took 15.60 s. Median milliseconds over seven interleaved rounds after one
warmup, alternating which engine runs first. Each round uses fresh databases and
resident processes. Both pay for a pipe round trip per request and JSON output.
SQLite runs through Python sqlite3 with statement caching disabled. Schema creation,
startup and result checking are outside the timer. The first seven workloads are
in memory. Bulk is a single multi-row statement with a SELECT 1 acknowledgment.
The self-join uses the primary key. The second join matches a nonunique grouping
column against the primary key and exercises Fang's hash join.

| Workload | Fang 3k | SQLite 3k | Fang 100k | SQLite 100k |
|---|---:|---:|---:|---:|
| Bulk INSERT | 2.819 | 1.171 | 69.829 | 37.773 |
| 200 point reads | 2.384 | 3.584 | 2.393 | 3.778 |
| 20 sums over 200 rows each | 1.148 | 0.607 | 1.115 | 0.576 |
| 20 descending ranges, LIMIT 10 | 0.306 | 0.512 | 0.306 | 0.509 |
| Self-join on primary key | 0.266 | 0.239 | 7.020 | 6.872 |
| Join on group ID | 0.789 | 0.270 | 26.812 | 7.139 |
| GROUP BY, 50 groups | 0.416 | 0.527 | 10.884 | 19.317 |
| 20 separate synced INSERTs | 181.354 | 184.344 | 182.578 | 186.089 |

The last row uses disk databases preloaded with the indicated row count. Each
single-row INSERT is an independent autocommit followed by SELECT 1. Fang appends
a checksummed batch and calls fsync via Store.sync. SQLite uses WAL with
synchronous=FULL and isolation_level=None. Both wait for storage before returning.
Their small timing difference is within plausible filesystem noise. Fang was faster
on point reads, ordered limits and grouping in this setup. SQLite was faster on
bulk loads, range sums and both joins. These are end-to-end timings for this
protocol, including Python overhead on the SQLite side.

## Fang feedback

Named integer constants in match patterns produced “expected a constant or else”
on the measured compiler. Using literal tags in the opcode dispatcher works.

```fang
const LOAD = 1
fn main() {
    match 1 { LOAD => print(1), else => print(0) }
}
```

The CSV API accepts incomplete quotes. This prints `unfinished`. The importer
checks quoting before calling it.

```fang
use "std/csv"
fn main() { print(parse_csv("\"unfinished")[0][0]) }
```

On the measured compiler the following gives “expected an expression, found else”.
Keeping the closing brace and else on one line works. The newer apps branch has a
diagnostic change in this area.

```fang
fn main() {
    if true { print(1) }
    else { print(2) }
}
```
