package main

import "core:fmt"
import "core:math"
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

N :: 3000
src, dst: ^[N]f64
transpose: bool

work :: proc(id: int) {
    for i in id*N/WORKERS..<(id+1)*N/WORKERS {
        acc: [8]f64
        for k in 0..<N/8 {
            #unroll for lane in 0..<8 {
                j := k*8 + lane
                d := f64(i+j)
                offset := transpose ? j : i
                acc[lane] += src[j] / (d*(d+1)*0.5 + f64(offset) + 1)
            }
        }
        sum: f64
        for x in acc { sum += x }
        dst[i] = sum
    }
}

apply :: proc(a, out: ^[N]f64, t: bool) {
    src, dst, transpose = a, out, t
    run()
}

main :: proc() {
    u, v, tmp: [N]f64
    for &x in u { x = 1 }
    for _ in 0..<10 {
        apply(&u, &tmp, false)
        apply(&tmp, &v, true)
        apply(&v, &tmp, false)
        apply(&tmp, &u, true)
    }
    uv, vv: f64
    for i in 0..<N {
        uv += u[i]*v[i]
        vv += v[i]*v[i]
    }
    fmt.printf("%.9f\n", math.sqrt(uv/vv))
}
