# The same sixteen programs with Fang 1.2.0

Measured on 1 January 2027 on the machine of REPORT-1.1.0.md, best of 7 rounds, with little else running. The programs are unchanged since then; the compiler and the library are not, and
they were changed with these programs in view. Whoever wants a neutral comparison needs new programs.

| geometric mean, time of Fang / time of | 1.1.0 | 1.2.0 | 1.2.0 without huge pages |
|---|---:|---:|---:|
| C (16) | 1.76 | 1.00 | 1.05 |
| Rust (16) | 1.69 | 0.96 | 1.01 |
| Blood (11) | 1.45 | 0.81 | 0.85 |

Peak memory: 1.03 times C, 1.01 times Rust, 0.82 times Blood.

What is still slower than the best by more than a tenth:

- `nn`, 1.9 times C: in C the sizes of the layers are constants after inlining. Clang writes the loop of ten out and computes eight rows at once (its remarks say so). In Fang the size comes out of a struct that is changed through `mut`. Without the
  check whether two slices overlap it would gain 7 %.
- `herd`, 1.5 times Rust: not looked into again.
- `sha256`, 1.4 times Rust and Blood: C is as slow as Fang. Supposed: clang's 512-bit code for the message schedule.
- `vm`, 1.3 times C and 1.2 times Rust: overflow checks, and the question in every round whether memory is to be given back.
- `lz`, 1.2 times C and Rust: no reason found.
- `blur`, 1.2 times C, and `grid`, 1.1 times Blood.

| wall time, s | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 0.495 | 0.539 | 0.486 | 0.571 |  |
| vm | 0.931 | 0.936 | 0.776 | 0.724 |  |
| bignum | 0.355 | 0.355 | 0.354 | 0.355 | 0.386 |
| text | 0.703 | 0.703 | 0.967 | 0.682 |  |
| grid | 0.177 | 0.191 | 0.181 | 0.223 | 0.155 |
| btree | 0.219 | 0.257 | 0.248 | 0.255 | 0.294 |
| lz | 0.262 | 0.277 | 0.216 | 0.223 | 0.232 |
| sha256 | 0.330 | 0.340 | 0.242 | 0.336 | 0.245 |
| blur | 0.229 | 0.233 | 0.414 | 0.197 | 1.020 |
| fft | 0.185 | 0.185 | 0.184 | 0.175 | 0.188 |
| herd | 0.374 | 0.378 | 0.247 | 0.324 |  |
| nn | 0.509 | 0.504 | 0.309 | 0.275 | 0.789 |
| search | 0.326 | 0.374 | 0.339 | 0.343 | 0.351 |
| strsort | 0.175 | 0.203 | 0.359 | 0.381 |  |
| lu | 0.235 | 0.247 | 0.249 | 0.249 | 0.249 |
| uneven | 0.193 | 0.203 | 0.286 | 0.192 | 0.287 |

| user+system time, s | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 0.495 | 0.539 | 0.486 | 0.571 |  |
| vm | 0.930 | 0.936 | 0.776 | 0.724 |  |
| bignum | 0.355 | 0.355 | 0.354 | 0.355 | 0.386 |
| text | 0.703 | 0.703 | 0.967 | 0.681 |  |
| grid | 0.177 | 0.191 | 0.181 | 0.223 | 0.155 |
| btree | 0.219 | 0.257 | 0.248 | 0.255 | 0.294 |
| lz | 0.262 | 0.277 | 0.216 | 0.223 | 0.232 |
| sha256 | 0.330 | 0.340 | 0.242 | 0.335 | 0.245 |
| blur | 0.229 | 0.232 | 0.414 | 0.197 | 1.020 |
| fft | 0.185 | 0.184 | 0.183 | 0.175 | 0.188 |
| herd | 0.374 | 0.377 | 0.247 | 0.324 |  |
| nn | 0.509 | 0.504 | 0.309 | 0.275 | 0.789 |
| search | 0.326 | 0.374 | 0.339 | 0.342 | 0.351 |
| strsort | 0.175 | 0.203 | 0.359 | 0.381 |  |
| lu | 0.235 | 0.247 | 0.249 | 0.249 | 0.249 |
| uneven | 2.920 | 3.040 | 4.501 | 2.988 | 4.363 |

| peak memory, MB | fang | fang-4k | rust | c | blood |
|---|---:|---:|---:|---:|---:|
| json | 412.7 | 412.6 | 341.2 | 340.7 |  |
| vm | 24.0 | 22.9 | 25.0 | 25.0 |  |
| bignum | 1.4 | 1.3 | 2.5 | 2.3 | 2.2 |
| text | 5.0 | 5.0 | 2.3 | 2.2 |  |
| grid | 32.0 | 30.5 | 32.5 | 32.6 | 32.5 |
| btree | 28.0 | 26.6 | 28.6 | 28.8 | 48.4 |
| lz | 65.1 | 60.6 | 62.7 | 62.6 | 62.4 |
| sha256 | 50.0 | 49.2 | 49.6 | 49.7 | 49.4 |
| blur | 24.0 | 22.5 | 23.9 | 24.0 | 23.8 |
| fft | 44.0 | 40.0 | 42.5 | 42.4 | 41.8 |
| herd | 14.0 | 12.1 | 9.4 | 8.9 |  |
| nn | 1.4 | 1.4 | 3.0 | 3.2 | 3.0 |
| search | 65.7 | 61.9 | 62.0 | 61.1 | 92.2 |
| strsort | 110.2 | 106.1 | 87.6 | 67.0 |  |
| lu | 32.0 | 30.1 | 31.9 | 32.1 | 31.8 |
| uneven | 13.1 | 13.0 | 15.7 | 15.6 | 15.6 |

| optimized build, s | fang | rust | c | blood |
|---|---:|---:|---:|---:|
| json | 0.83 | 1.99 | 0.13 |  |
| vm | 0.91 | 1.91 | 0.12 |  |
| bignum | 0.51 | 1.79 | 0.12 | 0.77 |
| text | 0.55 | 1.86 | 0.08 |  |
| grid | 0.36 | 1.73 | 0.07 | 0.77 |
| btree | 0.44 | 1.74 | 0.08 | 0.76 |
| lz | 0.56 | 1.76 | 0.10 | 0.78 |
| sha256 | 0.47 | 1.74 | 0.07 | 0.76 |
| blur | 0.48 | 1.76 | 0.09 | 0.76 |
| fft | 0.51 | 1.88 | 0.08 | 0.77 |
| herd | 0.51 | 1.75 | 0.08 |  |
| nn | 0.59 | 1.94 | 0.10 | 0.77 |
| search | 0.69 | 1.90 | 0.08 | 0.90 |
| strsort | 1.12 | 1.81 | 0.07 |  |
| lu | 0.59 | 1.92 | 0.10 | 0.76 |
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
