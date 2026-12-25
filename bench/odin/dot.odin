package main

import "core:fmt"
WORKERS :: 1

N :: 10_000_000
a, b: [N]f64
sums: [WORKERS]f64

work :: proc(id: int) {
    acc: [8]f64
    for _ in 0..<50 {
        for i := id*N/WORKERS; i < (id+1)*N/WORKERS; i += 8 {
            #unroll for j in 0..<8 { acc[j] += a[i+j]*b[i+j] }
        }
    }
    total: f64
    for v in acc { total += v }
    sums[id] = total
}

main :: proc() {
    for i in 0..<N {
        a[i] = f64(i)*0.5
        b[i] = 1/f64(i+1)
    }
    work(0)
    total: f64
    for v in sums { total += v }
    fmt.printf("%.9f\n", total)
}
