package main

import "core:fmt"
import "core:thread"

WORKERS :: 16

run :: proc() {
    threads: [WORKERS]^thread.Thread
    for i in 1..<WORKERS {
        threads[i] = thread.create_and_start_with_poly_data(i, work)
    }
    work(0)
    for i in 1..<WORKERS {
        thread.join(threads[i])
        thread.destroy(threads[i])
    }
}

N :: 10_000_000
a, b: [N]f64
sums: [WORKERS]f64

work :: proc(id: int) {
    for i in id*N/WORKERS..<(id+1)*N/WORKERS {
        a[i] = f64(i)*0.5
        b[i] = 1/f64(i+1)
    }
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
    run()
    total: f64
    for v in sums { total += v }
    fmt.printf("%.9f\n", total)
}
