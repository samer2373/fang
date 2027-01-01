# Sixteen programs Fang was not tuned on

Measured with the compiler of Fang 1.1.0 at commit d384ded. Places in the source of Fang are those of commit 8d78373. The compiler that lay in the repository on 1 January at 13:46 (sha256 da3204bc…) gives the same outputs and nearly the same peak memory for all 16; time was not repeated with it.

**Result: in 15 of 16 programs at least one of the others is faster than Fang.** Geometric mean of user+system time, Fang divided by the other (better of default and `FANG_HUGE=0`):
1.69 against Rust, 1.76 against C, 1.45 against Blood (11 programs). Peak memory: 1.53, 1.57, 1.26. Only `btree` is won against all in time; `text` is won against Rust, and `uneven` is level with Blood.
Four programs (`blur`, `lu`, `herd`, `nn`) are 3 to 14 times slower than the best, and each is ordinary code. In memory Fang is equal or better in 10 programs, and 8 to 15 times worse in `grid`, `herd` and `uneven`.
Against C part of this is the price of checks that C does not have; `blur_unrolled`, `lu_rows` and `herd_inplace` below show that in the worst cases it is mostly not the checks.

## How it was done

- The programs, sizes and rules were written down in `PLAN.md` before the first was written. All are reported. Sizes were set with the C versions only.
- One program was changed after it had been measured: `nn` computed a result that it did not use, and Rust and C left the work out. It now uses it, in all languages. Before: Fang 2.58 s, Rust 0.31 s.
- Best of 7 rounds, languages interleaved, two full passes, best of both. The second ran at a load of 20 to 55 on 16 processors and was 1.9 times slower in the middle (0.96 to 3.2), so the numbers are in effect those of the first.
  Both are kept: `results-first.json`, `results-second.json`; `results.json` has the best of both.
  The second shows the same wins and losses against the fastest, with one exception: `strsort`, where Fang and Rust were level (0.889 and 0.905 s). Count that one as a small loss at most.
  `herd` against Rust is 4.2 in the first pass and 2.9 in the second; the other large losses stay alike (`blur` 6.7, `lu` 4.9, `nn` 3.2 against Rust).
- Other agents used the machine all the time. Variants (`why/`) were timed side by side in one group; compare numbers only within a group. Build times are noisy.
- All outputs are equal in all languages and runs. The C versions are clean under the address and undefined-behaviour sanitizers, apart from 8.5 KB that `vm.c` never frees (on purpose, see README).
- Blood builds for x86-64-v3, its default; the others for this machine.

Words: MEASURED = timed or counted here; READ = seen in the source or in the C that Fang makes (`why/generated.md`); SUPPOSED = not checked.

## Results

| wall time, s | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 0.714 | 0.694 | 0.519 | 0.599 |  |
| vm | 0.912 | 0.918 | 0.784 | 0.729 |  |
| bignum | 0.488 | 0.487 | 0.354 | 0.355 | 0.386 |
| text | 0.911 | 0.912 | 0.975 | 0.680 |  |
| grid | 0.323 | 0.311 | 0.191 | 0.233 | 0.175 |
| btree | 0.345 | 0.372 | 0.375 | 0.377 | 0.442 |
| lz | 0.339 | 0.333 | 0.226 | 0.231 | 0.242 |
| sha256 | 0.377 | 0.372 | 0.246 | 0.344 | 0.253 |
| blur | 2.839 | 2.723 | 0.428 | 0.201 | 1.052 |
| fft | 0.248 | 0.247 | 0.204 | 0.196 | 0.210 |
| herd | 1.124 | 1.215 | 0.266 | 0.346 |  |
| nn | 0.834 | 0.834 | 0.310 | 0.277 | 0.797 |
| search | 0.433 | 0.421 | 0.344 | 0.346 | 0.357 |
| strsort | 0.495 | 0.480 | 0.414 | 0.437 |  |
| lu | 1.280 | 1.230 | 0.255 | 0.261 | 0.271 |
| uneven | 0.392 | 0.369 | 0.308 | 0.233 | 0.377 |

| user+system time, s | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 0.713 | 0.694 | 0.519 | 0.599 |  |
| vm | 0.912 | 0.918 | 0.783 | 0.729 |  |
| bignum | 0.487 | 0.487 | 0.354 | 0.355 | 0.386 |
| text | 0.911 | 0.912 | 0.975 | 0.680 |  |
| grid | 0.323 | 0.311 | 0.191 | 0.233 | 0.175 |
| btree | 0.345 | 0.372 | 0.375 | 0.377 | 0.442 |
| lz | 0.339 | 0.333 | 0.226 | 0.231 | 0.242 |
| sha256 | 0.377 | 0.372 | 0.246 | 0.343 | 0.253 |
| blur | 2.838 | 2.722 | 0.428 | 0.201 | 1.052 |
| fft | 0.247 | 0.247 | 0.204 | 0.196 | 0.210 |
| herd | 1.123 | 1.215 | 0.266 | 0.346 |  |
| nn | 0.834 | 0.834 | 0.309 | 0.277 | 0.797 |
| search | 0.433 | 0.421 | 0.344 | 0.346 | 0.357 |
| strsort | 0.495 | 0.480 | 0.414 | 0.437 |  |
| lu | 1.280 | 1.229 | 0.255 | 0.261 | 0.270 |
| uneven | 5.335 | 5.109 | 4.499 | 3.219 | 5.247 |

| peak memory, MB | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 563.5 | 563.5 | 341.4 | 340.6 |  |
| vm | 22.9 | 22.8 | 24.9 | 25.1 |  |
| bignum | 1.4 | 1.4 | 2.5 | 2.3 | 2.2 |
| text | 5.0 | 4.9 | 2.3 | 2.2 |  |
| grid | 274.6 | 274.6 | 32.5 | 32.6 | 32.4 |
| btree | 26.6 | 26.6 | 28.6 | 28.7 | 48.3 |
| lz | 60.6 | 60.5 | 62.6 | 62.5 | 62.4 |
| sha256 | 49.3 | 49.4 | 49.6 | 49.7 | 49.4 |
| blur | 22.3 | 22.2 | 23.9 | 23.9 | 23.8 |
| fft | 41.9 | 40.0 | 42.4 | 42.2 | 41.8 |
| herd | 101.3 | 101.3 | 9.4 | 8.8 |  |
| nn | 1.4 | 1.3 | 3.0 | 3.2 | 2.9 |
| search | 61.8 | 61.8 | 62.0 | 61.0 | 92.1 |
| strsort | 88.2 | 88.5 | 87.6 | 67.0 |  |
| lu | 30.0 | 30.0 | 31.9 | 32.1 | 31.8 |
| uneven | 234.1 | 234.1 | 16.0 | 15.8 | 15.9 |

| optimized build, s | fang | rust | c | blood |
|---|---:|---:|---:|---:|
| json | 1.78 | 4.42 | 0.29 |  |
| vm | 1.88 | 3.04 | 0.19 |  |
| bignum | 0.67 | 2.26 | 0.14 | 1.43 |
| text | 0.70 | 2.48 | 0.11 |  |
| grid | 0.44 | 2.28 | 0.08 | 1.29 |
| btree | 0.57 | 2.26 | 0.09 | 1.36 |
| lz | 0.73 | 2.46 | 0.13 | 1.68 |
| sha256 | 0.62 | 2.43 | 0.09 | 1.62 |
| blur | 1.34 | 4.24 | 0.23 | 2.53 |
| fft | 0.83 | 3.74 | 0.16 | 1.79 |
| herd | 0.89 | 2.97 | 0.14 |  |
| nn | 0.76 | 3.27 | 0.17 | 1.90 |
| search | 1.65 | 4.59 | 0.19 | 3.28 |
| strsort | 1.38 | 4.37 | 0.15 |  |
| lu | 1.23 | 4.27 | 0.21 | 2.02 |
| uneven | 0.98 | 5.11 | 0.17 | 3.77 |

| lines without blank ones and comments | fang | rust | c | blood |
|---|---:|---:|---:|---:|
| json | 214 | 232 | 298 |  |
| vm | 295 | 284 | 272 |  |
| bignum | 98 | 94 | 122 | 117 |
| text | 52 | 53 | 97 |  |
| grid | 39 | 34 | 72 | 48 |
| btree | 125 | 124 | 114 | 132 |
| lz | 94 | 92 | 106 | 97 |
| sha256 | 70 | 58 | 68 | 64 |
| blur | 53 | 47 | 64 | 55 |
| fft | 71 | 69 | 68 | 78 |
| herd | 60 | 66 | 95 |  |
| nn | 84 | 79 | 89 | 90 |
| search | 89 | 95 | 117 | 96 |
| strsort | 24 | 25 | 54 |  |
| lu | 67 | 66 | 76 | 71 |
| uneven | 30 | 40 | 50 | 39 |

## Why Fang loses

Every program that loses more than 5 % in time or 20 % in memory. "x → y s" are two Fang variants in the same group.

| program | loss | reason | evidence | what would have to change |
|---|---|---|---|---|
| blur | 13.6x C, 6.4x Rust | `for k in 0..9` in the hot loop is not unrolled; `WEIGHTS` is built anew for each use; four tests per step | MEASURED `why/blur_unrolled.fang`, the nine steps written out: 6.48 → 1.10 s, Rust 1.02, C 0.41 | unroll loops with a small constant count in the compiler, before tests are deferred; constant arrays as static data |
| lu | 4.8x | `a[i * n + j]` tests the index for each element, twice | MEASURED `why/lu_rows.fang`, slices of the rows: 1.218 → 0.247 s, C 0.268, Rust 0.267. Blood is fast with the original (0.270) | test `i*n + lo` and `i*n + hi` once before the loop, if nothing in them changes |
| nn | 3.0x C, 2.7x Rust | two index tests per element against slices that do not change | MEASURED `why/nn_len.fang`, loop to the shorter length: 1.068 → 0.675 s, C 0.353. What remains is not explained. Blood is as slow (0.797) | the same as for `lu` |
| herd | 4.2x Rust, 11.5x memory | `herd = herd.filter(..)` copies the inner list of every animal that stays (`std/core.fang:2136`, `__dup`) | MEASURED `why/herd_inplace.fang`: 1.115 → 0.459 s, 101 → 12.4 MB, C 0.357 | move instead of copy if the source is overwritten; `retain` |
| grid | 1.8x, 8.5x memory | `[(1, 0), ..]` in the loop is a heap list in each round, and the loop gives nothing back because the heap holds a function | MEASURED `why/grid_hoisted.fang`: 0.293 → 0.203 s, 274.6 → 32.0 MB, C 0.231. As a `const` it is no better. `awkward/const_list.fang`: 305 MB against 1.4 MB with and without a function in the variable | lists of constants that are only read: static data |
| uneven | 1.6x C, 1.14x Rust, 14.8x memory | the body of `par for` gives nothing back between rounds | MEASURED `why/uneven_scratch.fang`: 234 → 13.2 MB, 5.457 → 4.401 s of processor time; `if` for `max` 4.105; C 2.966 | `scratch` by itself when nothing leaves the round |
| json | 1.34x, 1.65x memory | `let .Arr(rows) = root else {..}` copies the whole tree; `if let` does not. Then growing lists leave their old blocks | MEASURED `why/json_iflet.fang`: 0.828 → 0.693 s, 563.6 → 412.5 MB. The rest is SUPPOSED to be list growth | no copy in `let .. else` where `if let` makes none |
| sha256 | 1.5x Rust, 1.1x C | SUPPOSED: clang's 512-bit code for the message schedule. C shows it too | MEASURED: with x86-64-v3 Fang 0.460 → 0.385 s, C 0.443 → 0.320. A fixed `[64]u32` for the list: 0.424 | try `-mprefer-vector-width=256` on all benchmarks; constant-size `[x; N]` on the stack |
| lz | 1.48x | not found. All phases are slower (make 78/58 ms, pack 154/104, unpack 98/72, hash 74/62) | MEASURED: not `read4`, not reserving room, not giving memory back; the copy's tail is 4 %, `push` for `append` 5 % | unknown |
| bignum | 1.38x | tests in the carry loop that can never fail: u32 * u32 + u32 + u32 fits in u64 | MEASURED: wrapping 0.685 → 0.549 s, with row slices 0.511, C 0.499 | ranges of widened values |
| text | 1.34x C, 2.3x memory | `find_from` takes 26 %, 8 bytes at a time (`std/core.fang:435`), against `memmem` of glibc | MEASURED profile; faster than Rust (0.975). Memory (5 MB) SUPPOSED to be the 1 MB threshold for giving back | 32 bytes at a time |
| fft | 1.26x C, 1.21x Rust | index tests in the butterfly | MEASURED `why/fft_halves.fang`: 0.353 → 0.314 s, C 0.286 | the same as for `lu` |
| vm | 1.25x C, 1.16x Rust | the price of tests: Rust with overflow checks 0.881 s, Fang 0.964, C 0.742. `var stack = [0; 256]` on the heap costs 7 % | MEASURED `why/vm_fixed.fang` 0.896. `__full` is 7.4 % in the profile | constant-size `[x; N]` on the stack |
| search | 1.22x | `memcpy` ends byte by byte (`src/prelude.c:129`), and short words are all end | MEASURED with a tail that overlaps: 0.493 → 0.381 s, Rust 0.405 | overlapping tail |
| strsort | 1.16x Rust; 1.32x memory of C | `__str_less` compares byte by byte (`std/core.fang:1807`), 54 % of the time | MEASURED, 8 bytes at a time: 0.617 → 0.529 s, Rust 0.565. Memory as in Rust: a text takes 16 bytes, a pointer 8 | 8 bytes at a time |

`btree` is the one won in time: 0.345 s against 0.375 (Rust), 0.377 (C), 0.442 (Blood), with the least memory.

## Awkward, refused or misleading

MEASURED with the small programs in `awkward/`.

1. A chain over several lines, each beginning with `.`, is refused, and the message leads astray: "cannot tell which enum `.replace` belongs to … write `Type.replace`" (`chain.fang`).
2. `[0; 64]` is a heap list although its size is constant; only a written type makes it an array. Nothing says so (`array_or_list.fang`).
3. `let .Arr(x) = v else {..}` copies and `if let .Arr(x) = v` does not, though they look alike (`let_else_copies.fang`).
4. `fang copies` lists the copies of `let .. else` but not those of `filter`, which cost `herd` most of its time.
5. Copying a slice into another needs a loop: `copy(dst, src)` is refused, and there is no `fill`, `rotate` or `copy_within` (`copy_into.fang`).
6. There is no `retain`; removing in place means `swap` and `truncate` by hand.
7. `m.keys.to_list()`: "`List<str>` has no method `to_list`", without saying that it is a list already (`to_list.fang`).
8. `~x` does not exist. The message is good, but the `x ^ -1` it suggests does not work for `u32`.

Good: the message for a missing `mut` at a call names the fix; 32-bit numbers work as indices; `panic` and endless loops need no return after them (`after_panic.fang`).

In Blood: `impl std.Ord` wants a function `unordered` that I found only through error messages, there was no way I could find to print a number with six decimals, and the library's heap gives only the largest first.

## Limits

- One machine (i7-11800H), always under load from others. No difference under 5 % is used.
- I wrote all versions; someone who knows Rust, C or Blood better may make them faster. Blood has 11 of the 16, so its mean is over other programs than those of Rust and C.
- The changes proposed for the compiler were not made. The gains are those of the same change made by hand in the program, or in `prelude.c` and `core.fang` for `search` and `strsort`.
