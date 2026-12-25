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

N :: 1000
a, b, c: [N*N]f64

work :: proc(id: int) {
    for i in id*N/WORKERS..<(id+1)*N/WORKERS {
        for k in 0..<N {
            x := a[i*N+k]
            for j in 0..<N { c[i*N+j] += x*b[k*N+j] }
        }
    }
}

main :: proc() {
    for i in 0..<N {
        for j in 0..<N {
            a[i*N+j] = f64(i*j%7 + 1)
            b[i*N+j] = f64((i+j)%5 - 2)
        }
    }
    run()
    sum: f64
    for v in c { sum += v }
    fmt.printf("%.0f\n%.0f\n", sum, c[123*N+456])
}
