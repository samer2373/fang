package main

import "core:fmt"
WORKERS :: 1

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
    work(0)
    sum: f64
    for v in c { sum += v }
    fmt.printf("%.0f\n%.0f\n", sum, c[123*N+456])
}
