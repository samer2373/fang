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

## Execution

1. `parse.fang` tokenizes case-insensitive identifiers, decimal numbers, strings with
   doubled apostrophes, operators and line comments. A precedence parser stores expressions
   by integer ID. Errors include a zero-based byte offset and lookahead. `eval.fang` binds
   names to slots and checks function arity and aggregate placement before scanning.
2. `query.fang` plans SELECT. For the first source it ranks indexable AND terms by
   unique equality, equality, BETWEEN, then one-sided range. The column must be on the
   left and the bounds literal. Residual filtering always runs. An equality between
   columns of different inputs uses a right-side hash table with duplicate chains.
   Other ON expressions use nested loops. LEFT JOIN adds NULLs for unmatched rows.
   EXPLAIN follows these same choices without reading row or index leaf data.
3. `values.fang` implements NULL, integer, real and text tags. Predicates use 1/0/NULL.
   Hash keys canonicalize integral reals. GROUP BY hashes tuples and retains group members
   for aggregate evaluation. Empty global groups still produce a row. DISTINCT aggregates
   skip NULL and keep separate sets. Projection, duplicate elimination, a sort with input
   position as final tie breaker, then OFFSET/LIMIT finish the query.
4. `write.fang` checks types, constraints and CSV. UPDATE evaluates all assignments against
   the old row. `storage.fang` bulk-loads two-level ordered indexes. A table header holds
   each leaf's maximum key. Binary search finds the starting leaf, then the engine reads
   consecutive leaves of up to 128 (value, row ID) entries, including duplicates crossing
   boundaries. Row IDs address separate store keys. It restores heap order before filtering.
   PRIMARY KEY and UNIQUE create implicit indexes. Multiple NULLs in UNIQUE are allowed.
5. `main.fang` gives each input line its own scratch arena. The live database and a separate
   memory store for staged records outlive that arena. Reads consult the overlay first.
   Empty bytes mark deletes. Each statement validates its entire replacement before staging.
   COMMIT writes the catalog, rows and index pages together in one checksummed
   `std/store` batch, then calls `sync()`. Autocommit does the same after each write.
   ROLLBACK drops staged entries. Failed batch commits keep explicit transactions open for
   retry. A sync failure after a successful batch reports uncertain durability.

Reusing the standard store gives the engine file locking, atomic batch replay, handling of
a torn final append, disk-space checks and compaction without a second recovery protocol.
Back up the file with the shell closed. A process kill can leave a complete commit whose
reply was never delivered. A power cut is a different fault model. The store can refuse
to open after partial unsynced writes. See the repository README for recovery limits.

## Dialect and limits

- CREATE/DROP TABLE, single-column CREATE INDEX, multi-row INSERT VALUES with optional
  column list, UPDATE, DELETE, BEGIN/COMMIT/ROLLBACK. Use inline column constraints.
  No ALTER, foreign keys, defaults, auto IDs, composite keys, savepoints or concurrent clients.
- SELECT supports expressions, aliases, qualified stars, INNER and LEFT joins, WHERE,
  GROUP BY, HAVING, ORDER BY with ordinals or aliases, DISTINCT, LIMIT/OFFSET,
  COUNT/SUM/AVG/MIN/MAX with optional DISTINCT, CASE, IN, BETWEEN, LIKE and IS [NOT] NULL.
  Uncorrelated scalar and IN subqueries execute once during parsing. Scalar uses the first row
  or NULL. IN scans its value list. No derived tables, CTEs, windows or set operations.
  Use aggregate expressions directly in HAVING. Bare grouped columns use the first member.
- Scalars include ABS, ROUND, SQRT, LENGTH, LOWER, UPPER, TRIM, SUBSTR, SUBSTRING, COALESCE,
  IFNULL and NULLIF. Byte lengths and byte substrings, ASCII folding, bytewise text order,
  no LIKE escape clause. Use positive one-based substring positions and nonnegative lengths.
  Identifiers are unquoted ASCII. Expression nesting and node depth are capped at 64 and 80.
- Types are stricter than SQLite affinities. INTEGER accepts exact integral reals, REAL
  accepts numbers, BOOLEAN takes 0/1 and TEXT takes strings. No numeric coercion of text
  in arithmetic (its numeric field is zero). Use numeric operands. Integer arithmetic wraps
  at 64 bits, division by zero yields NULL, and real calculations use binary64. No blobs.
- All data fits in RAM by design. Headers grow with the number of leaves. Writes rebuild
  the whole affected table and its indexes, so batch inserts are much cheaper than individual
  statements. Plans are rule based. Joins, groups, sorting and output materialize in memory
  and a single large request can exhaust it. Use trusted input and bound the process.
  This is an example engine without a migration or file repair tool.

## Reproduce

```sh
./fang check examples/sql/main.fang
./fang test examples/sql/main.fang
./fang hunt examples/sql/main.fang --runs 10000
python3 examples/sql/test.py ./fang
python3 examples/sql/crash.py ./fang
python3 examples/sql/bench.py ./fang
```

Each Python script builds a fresh release executable in a temporary directory. Measured
on Linux x86-64, Core i7-11800H, SQLite 3.46.1, with a 2 GiB systemd scope and swap disabled.

- Four Fang tests passed. Hunt passed 10,000 inputs each for `first_leaf` (boundary
  postconditions) and `wild` (including an independent small dynamic-programming oracle).
  Hunt initially exposed overflow when comparing arbitrary invalid tags. The comparator
  now branches instead of subtracting.
- `test.py` took 4.46 s. Seed 9173 generated 1,000 pairs of tables with shuffled columns,
  random extra columns, 18,084 inserted rows and 10,000 SELECTs across fixed query families.
  All matched SQLite, including after updates and deletes. Floating values use tolerance
  1e-10. Separate shell checks cover constraints, plans, cross-leaf matches, reopen,
  transaction rollback and CSV. 20,000 consecutive point queries passed with
  `FANG_MEMORY=32` (arena only, excludes store memory).
- `crash.py` took 3.80 s. 30 SIGKILLs, 20 triggered by observed file growth. All 65
  acknowledged transactions survived and 67 complete transactions were recovered. No
  partial transaction. Each reopen checks both ledgers and the latest 350,000-byte
  payload. Counts vary with scheduling. This tests process death, without simulating
  power loss or proving which system call was interrupted.
- `bench.py` took 3.84 s. Medians in milliseconds over seven interleaved rounds after
  one warmup. Fresh in-memory databases, 3,000 rows, integer primary key, alternating
  which engine goes first. Both use resident processes, a pipe round trip per request
  and JSON results. SQLite uses Python sqlite3 with statement caching disabled.
  Startup and schema creation are outside the timer. Bulk load includes a SELECT 1
  acknowledgment. Query results are compared outside the timer. No disk sync measured.

| Work per timed sample | Fang SQL (ms) | SQLite (ms) |
|---|---:|---:|
| One 3,000-row INSERT | 5.071 | 1.158 |
| 200 point lookups | 5.312 | 2.954 |
| 20 sums of 200-row ranges | 2.953 | 0.541 |
| Self-join on primary key and sum | 3.229 | 0.200 |
| Group into 50 buckets, count and sum | 1.559 | 0.506 |

SQLite won every workload. Fang decodes JSON records and builds intermediate rows even
for aggregate queries. The self-join builds a hash table where SQLite can probe row IDs.

## Fang feedback

Two small reproductions encountered while building this example. Neither required
changes outside the example.

```fang
fn main() {
    if true { print(1) }
    else { print(2) }
}
```

`fang check` reports “expected an expression, found else”. Keeping `} else {` on
one line works. A diagnostic pointing out the newline would help.

```fang
use "std/csv"
fn main() { print(parse_csv("\"unfinished")[0][0]) }
```

This prints `unfinished`. The permissive CSV API has no malformed-input result.
The importer checks quote boundaries itself before calling it.
