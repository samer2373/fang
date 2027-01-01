# The programs, decided before any of them was written or measured (1 January 2027)

16 programs. All make their own input from the same small generator (`s = (s * 1103515245 + 12345) mod 2^31`, a draw is `(s >> 8) % n`),
so there are no input files. The output of all languages must be the same bytes. Sizes are chosen with the C version alone (0.2 to 1 s).

| name | field | what it does |
|---|---|---|
| json | parsing | writes a JSON document of records, reads it into a tree with a hand-written reader, adds up fields, writes the tree again |
| vm | small language, interpreter | reads a small language (let, while, if, expressions) into a syntax tree, turns it into code for a stack machine, runs that in a loop over an enum of instructions |
| bignum | arithmetic | fib(n) by fast doubling and a factorial with 32-bit limbs, schoolbook product, decimal output by repeated division |
| text | strings | fills a template many times by replacing names, changes case of words, joins lines |
| grid | priority queue | Dijkstra from corner to corner on a grid of weights, binary heap |
| btree | data structure | ordered map as a B-tree in one array of nodes: insert, look up, walk a range |
| lz | compression | LZ77 with a hash table of positions, bytes out, unpacking again, comparison |
| sha256 | integer kernel | SHA-256 of a buffer, written by hand |
| blur | pixels | separable blur with integer weights over an RGB image of u8, several rounds |
| fft | f64 | radix-2 transform in place, forward and back, with a table of sines |
| herd | many small objects | animals with a small list of genes each: move, eat, breed (copy and change the genes), die |
| nn | small neural net | dense network of f32, one hidden layer, ReLU, trained by gradient descent |
| search | text search | Aho-Corasick with some hundred words over a long text, hits per word and per line |
| strsort | sorting strings | sorts texts with the sort of the library, drops doubles, joins |
| lu | matrix | LU with partial pivoting, solves, checks the residue |
| uneven | parallel map | knapsack problems of very different size on all cores, one result each |

Rules for writing:
- Same algorithm and same data layout where the language has it; containers, sort, heap and replace of the library where it has them, by hand in C.
- No unsafe blocks in Rust, no SIMD by hand, no switched-off checks in Fang or Blood, no private functions of the library. C as usual (malloc, free).
- Each program is written once, in the way the guide of the language recommends. It is changed after measuring only if it is wrong; variants for finding
  a reason go to `why/` and do not count.
- Everything is reported, also where Fang wins.
- Flags as in bench/run.py, but C with `-ffp-contract=off`, since outputs must be the same.

Sizes set after timing the C versions only: bignum fib(600000), grid 2000 x 2000, blur 16 rounds, nn 90 epochs, lu 1400, uneven 1000 problems (the others stayed as first written).
Blood: sha256, lu, grid, bignum, btree, lz, blur, nn, fft, search, uneven (a language we know less well: its versions follow `blood guide`).

Changed after the first measurement: nn. Its first layer worked out a result that nobody used; C and Rust left that loop out, Fang and Blood did not, so they did not do the same work.
Now no language works it out. (Before: Fang 2.58 s, Blood 2.52, Rust 0.31, C 0.25.)
