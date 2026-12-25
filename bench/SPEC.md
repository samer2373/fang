# Benchmarks: same algorithm, same output, in every language

Each program takes no input, uses the constants below, and prints exactly the listed lines.
Floats print with 9 decimals. `f64` and `i64`/`u64` unless noted. No SIMD intrinsics, no FFI, no
`unsafe` (Odin's `#no_bounds_check` counts as unsafe). Standard library allowed.
Integer arithmetic marked "wrapping" is mod 2^64.

| name | work | output |
|---|---|---|
| fib | naive recursive fib(42), i64, base case n < 2 | fib(42) |
| nbody | the classic Benchmarks Game n-body (sun + 4 planets, dt 0.01), 20,000,000 steps | energy before, energy after |
| spectral | Benchmarks Game spectral-norm, n = 3000, 10 power iterations | the norm |
| mandel | 2000 x 2000 over x in [-1.5, 0.5), y in [-1, 1): cx = 2*x/w - 1.5, cy = 2*y/h - 1; at most 200 iterations; stop when zr^2+zi^2 > 4 | sum over pixels of iterations completed |
| matmul | 1000 x 1000 f64, a[i][j] = (i*j % 7) + 1, b[i][j] = ((i+j) % 5) - 2, flat row-major arrays, i-k-j loops, c = a*b | sum of c, then c[123][456] on a second line (0 decimals) |
| sieve | byte-per-number sieve of Eratosthenes up to 100,000,000 | number of primes |
| trees | build and count 200 perfect binary trees of depth 18 (node = two nullable child links); memory for each tree is released before the next | total nodes |
| hashmap | 5,000,000 inserts/updates, key = splitmix64 stream (seed 1, wrapping) % 1,000,000, value += 1; then sum v*v | number of keys, sum |
| sort | sort 10,000,000 u64 from splitmix64 (seed 42); check it is sorted | sum over i of (a[i] ^ i), wrapping |
| dot | two arrays of 10,000,000 f64: a = i*0.5, b = 1/(i+1); 50 passes of sum += a[i]*b[i] | sum |

splitmix64: state += 0x9E3779B97F4A7C15; z = state; z = (z ^ (z>>30)) * 0xBF58476D1CE4E5B9;
z = (z ^ (z>>27)) * 0x94D049BB133111EB; return z ^ (z>>31).

Parallel variants (suffix `_par`) of spectral, mandel, matmul and dot may use all cores in whatever way
is natural for the language. They must print the same result (last digits of float sums may differ).
