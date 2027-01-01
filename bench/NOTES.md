# Reference benchmarks

## Reproduce the builds

Run in the benchmark directory with Bash. The toolchain root below is specific to this machine. Rust was 1.99.1, Odin was nightly 2026-12-24 (0cb00f8), Blood was 0.0.23 (304e45c1), and Clang was 21.1.8.

```bash
set -e
R=/path/to/the/other/compilers
D="$R/out"
O="$R/od/odin-linux-amd64-nightly+2026-12-24"
mkdir -p "$D"
for name in fib nbody spectral spectral_par mandel mandel_par matmul matmul_par sieve trees hashmap sort dot dot_par; do
    rustc --edition 2024 -C opt-level=3 -C target-cpu=native -C lto=fat \
        -C codegen-units=1 -C panic=abort "rust/$name.rs" -o "$D/rust-$name"
    "$O/odin" build "odin/$name.odin" -file -o:speed -microarch:native -out:"$D/odin-$name"
    clang -O3 -march=native -ffp-contract=on "c/$name.c" -lpthread -lm -o "$D/c-$name"
    mkdir -p "$D/blood-$name-src"
    cp "blood/$name.blood" "$D/blood-$name-src/"
    (
        cd "$D/blood-$name-src"
        echo 'Package { name: "bench" }' >package.blood
        BLOOD_CC=clang "$R/bl/blood" build main --release -o "$D/blood-$name"
    )
done
```

Blood's `build` command takes an entry symbol and requires a package. Each standalone source gets a separate scratch package to isolate its `main` and compiler store.

## First measurement (superseded by results-run.json; before the Fang column existed)

Intel Core i7-11800H with 16 logical CPUs. Each measurement used Python's `time.perf_counter()` around a single `subprocess.run` with both streams captured. Times include process startup, allocation, initialization, computation, checks, and output. No benchmark processes overlapped. Other machine activity and CPU frequency changes can affect these short runs.

All three runs of all four languages produced byte-identical stdout within each row. A comma in the output column represents a newline.

| Benchmark | Rust | Odin | Blood | C | Output |
|---|---:|---:|---:|---:|---|
| fib | 0.5208 | 0.5679 | 0.8888 | 0.5539 | 267914296 |
| nbody | 0.7149 | 0.6142 | 0.6492 | 0.6934 | -0.169075164,-0.169031665 |
| spectral | 0.1693 | 0.1683 | 0.4030 | 0.1664 | 1.274224153 |
| spectral_par | 0.0293 | 0.0349 | 0.0667 | 0.0307 | 1.274224153 |
| mandel | 0.9488 | 0.9548 | 0.9482 | 0.9500 | 329048730 |
| mandel_par | 0.0712 | 0.0723 | 0.0715 | 0.0735 | 329048730 |
| matmul | 0.1738 | 0.1775 | 0.1782 | 0.1744 | 0,7 |
| matmul_par | 0.0299 | 0.0305 | 0.0320 | 0.0265 | 0,7 |
| sieve | 0.0954 | 0.1378 | 0.1414 | 0.0796 | 5761455 |
| trees | 0.3611 | 0.3912 | 0.4141 | 0.3841 | 104857400 |
| hashmap | 0.0958 | 0.0861 | 0.0868 | 0.0805 | 993346,30000340 |
| sort | 0.1832 | 0.2928 | 0.2184 | 0.2326 | 16494447298873622843 |
| dot | 0.4243 | 0.4599 | 0.4634 | 0.5812 | 249999582.614309967 |
| dot_par | 0.1812 | 0.1733 | 0.1843 | 0.1714 | 249999582.617215663 |

## Interpretation

- The four dot implementations keep eight independent sums over all 50 passes. Parallel dot uses 16 disjoint ranges of 625,000 elements and combines the partial sums in range order. The two reduction orders differ by about 0.00291 on a sum near 250 million (relative difference about 1.2e-11).
- Mandelbrot starts at zero and counts the iteration that first crosses the escape threshold. C disables floating-point contraction in Mandelbrot to preserve the rounding of each operation; nbody allows it, which makes C faster there. Since 1.0 Fang does not fuse `a*b+c` unless it is told to (`--fast-fp`), so its large Mandelbrot lead of December is gone. Matrix multiplication uses the required i-k-j order and prints both the sum and the selected element.
- Each sieve reserves a byte per number, counts 2 separately, and marks odd multiples in 32 KiB blocks. The tree arenas release all nodes together between trees and reuse backing storage. Rust and Blood encode null with index zero. C and Odin use pointers.
- Rust uses a preallocated standard HashMap with a multiplicative integer hasher. C, Odin and Blood use 2²¹ open-addressed slots, multiplicative hashing and linear probing. The positive counts allow an empty slot to use value zero. These hash functions target this fixed benchmark, not untrusted inputs.
- Sort measures the available implementation as well as the language. Rust uses `sort_unstable`, Odin uses `slice.sort`, Blood uses `std.slice.sort_u64`, and C uses six stable radix passes. All validate ascending order and compute the wrapping checksum.
- Parallel programs target this 16-thread machine. Blood schedules tasks on its standard pool. Rust and C reuse workers with barriers for spectral. Odin starts threads per matrix-vector operation. Scheduling costs are included. Blood uses its release target defaults while the other three compilers explicitly target the host CPU.
- Huge pages (`FANG_HUGE`, on by default): `dot_par` took 196 ms with them and 181 ms without on 1 January 2027. `/proc/vmstat` showed 25 `compact_stall` per run with them and none without; `dot`, on one thread,
  had about one and is 11% faster with them. The machine had some forty free blocks of 2 MB and the program asks for seventy. After a restart this can look different. Since then a program with parallel loops asks for huge pages only if
  there are free ones for all of a block: 31 `compact_stall` per run became 2.6.
- SHA-256 and the like (`bench/work`): clang put half of the eight values that are turned in each round into a vector and took them out again, in C as well. `-mprefer-vector-width=128` or no SLP at all would have helped it and slowed down others by half (`matmul`, `blur`, `nbody`, `spectral`);
  so the compiler puts an empty piece of assembly behind such an exchange (`src/turns.fang`).
- `sieve` is 4% behind C: a test in front of each of 3.7 million short marking loops, which then run without checks. `dot` runs the same instructions as C but for the fused multiply-add, which changes nothing there; what is left moves with the run.
