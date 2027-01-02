# The same sixteen programs with Fang 1.3.0

Measured on 2 January 2027 on the machine of REPORT-1.1.0.md, best of 7 rounds, with little else running. The programs are unchanged; the compiler and the library were changed with them in view, so this is not a neutral comparison.

| geometric mean, time of Fang / time of | 1.1.0 | 1.2.0 | 1.3.0 | 1.3.0 without huge pages |
|---|---:|---:|---:|---:|
| C (16) | 1.76 | 1.00 | 0.91 | 0.95 |
| Rust (16) | 1.69 | 0.96 | 0.87 | 0.92 |
| Blood (11) | 1.45 | 0.81 | 0.74 | 0.78 |

Peak memory: 1.04 times C, 1.03 times Rust, 0.83 times Blood.

What changed: `herd` (a `match` that cannot be guessed looks up what differs between its arms), `nn` (short functions with loops over a parameter are written into their callers), `sha256` (clang kept half of the turning state in a vector, in C too),
`blur` (one instruction for the overflow check of a sum with a small side), `vm` (only the arms that allocate ask whether memory is to be given back).

What is still slower than the best by more than a tenth:

- `nn`, 1.4 times C and 1.2 times Rust. Supposed: the small arrays of C are on the stack, where clang keeps them in registers.
- `lz`, 1.2 times Rust: the question in every round whether memory is to be given back.
- `vm`, 1.1 times C: overflow checks.
- `grid`, 1.1 times Blood.

| wall time, s | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 0.466 | 0.533 | 0.484 | 0.565 |  |
| vm | 0.824 | 0.829 | 0.775 | 0.723 |  |
| bignum | 0.355 | 0.355 | 0.354 | 0.355 | 0.386 |
| text | 0.704 | 0.703 | 0.968 | 0.681 |  |
| grid | 0.179 | 0.190 | 0.182 | 0.223 | 0.157 |
| btree | 0.218 | 0.256 | 0.248 | 0.253 | 0.300 |
| lz | 0.251 | 0.267 | 0.217 | 0.223 | 0.234 |
| sha256 | 0.238 | 0.248 | 0.243 | 0.337 | 0.246 |
| blur | 0.187 | 0.192 | 0.416 | 0.197 | 1.021 |
| fft | 0.187 | 0.185 | 0.184 | 0.177 | 0.191 |
| herd | 0.251 | 0.253 | 0.250 | 0.325 |  |
| nn | 0.372 | 0.372 | 0.307 | 0.272 | 0.790 |
| search | 0.294 | 0.342 | 0.339 | 0.345 | 0.351 |
| strsort | 0.175 | 0.201 | 0.360 | 0.382 |  |
| lu | 0.235 | 0.244 | 0.246 | 0.254 | 0.249 |
| uneven | 0.193 | 0.198 | 0.284 | 0.190 | 0.282 |

| user+system time, s | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 0.466 | 0.533 | 0.484 | 0.565 |  |
| vm | 0.824 | 0.828 | 0.775 | 0.723 |  |
| bignum | 0.355 | 0.355 | 0.354 | 0.355 | 0.386 |
| text | 0.704 | 0.703 | 0.967 | 0.681 |  |
| grid | 0.178 | 0.190 | 0.181 | 0.223 | 0.157 |
| btree | 0.218 | 0.256 | 0.248 | 0.253 | 0.299 |
| lz | 0.251 | 0.266 | 0.217 | 0.223 | 0.233 |
| sha256 | 0.238 | 0.248 | 0.242 | 0.337 | 0.246 |
| blur | 0.186 | 0.192 | 0.415 | 0.197 | 1.021 |
| fft | 0.187 | 0.185 | 0.184 | 0.177 | 0.191 |
| herd | 0.251 | 0.252 | 0.250 | 0.324 |  |
| nn | 0.372 | 0.372 | 0.307 | 0.272 | 0.790 |
| search | 0.293 | 0.342 | 0.339 | 0.345 | 0.351 |
| strsort | 0.175 | 0.201 | 0.360 | 0.382 |  |
| lu | 0.235 | 0.244 | 0.246 | 0.254 | 0.249 |
| uneven | 2.918 | 3.023 | 4.455 | 2.967 | 4.400 |

| peak memory, MB | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 413.2 | 412.8 | 341.4 | 340.8 |  |
| vm | 24.0 | 22.9 | 25.0 | 25.0 |  |
| bignum | 1.4 | 1.4 | 2.2 | 2.4 | 2.2 |
| text | 5.0 | 5.0 | 2.3 | 2.2 |  |
| grid | 32.0 | 30.5 | 32.5 | 32.6 | 32.5 |
| btree | 30.0 | 26.6 | 28.6 | 28.7 | 48.4 |
| lz | 70.0 | 60.6 | 62.7 | 62.6 | 62.4 |
| sha256 | 50.0 | 49.2 | 49.5 | 49.8 | 49.4 |
| blur | 24.0 | 22.5 | 23.9 | 24.0 | 23.8 |
| fft | 44.0 | 40.0 | 42.5 | 42.4 | 41.8 |
| herd | 14.0 | 12.1 | 9.2 | 8.9 |  |
| nn | 1.4 | 1.4 | 3.0 | 3.2 | 2.9 |
| search | 65.8 | 61.9 | 61.9 | 61.1 | 92.2 |
| strsort | 108.0 | 106.1 | 87.6 | 67.0 |  |
| lu | 32.0 | 30.1 | 31.9 | 32.1 | 31.8 |
| uneven | 13.4 | 13.4 | 15.6 | 15.5 | 15.7 |

| optimized build, s | fang | rust | c | blood |
|---|---:|---:|---:|---:|
| json | 0.82 | 1.99 | 0.13 |  |
| vm | 0.95 | 1.91 | 0.12 |  |
| bignum | 0.55 | 1.78 | 0.12 | 0.77 |
| text | 0.57 | 1.86 | 0.08 |  |
| grid | 0.36 | 1.75 | 0.07 | 0.76 |
| btree | 0.45 | 1.75 | 0.08 | 0.76 |
| lz | 0.57 | 1.77 | 0.10 | 0.78 |
| sha256 | 0.47 | 1.75 | 0.07 | 0.77 |
| blur | 0.48 | 1.75 | 0.10 | 0.76 |
| fft | 0.54 | 1.89 | 0.08 | 0.78 |
| herd | 0.52 | 1.75 | 0.08 |  |
| nn | 0.49 | 1.94 | 0.10 | 0.77 |
| search | 0.68 | 1.89 | 0.08 | 0.92 |
| strsort | 1.13 | 1.83 | 0.07 |  |
| lu | 0.55 | 1.91 | 0.10 | 0.77 |
| uneven | 0.39 | 2.02 | 0.07 | 0.99 |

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
