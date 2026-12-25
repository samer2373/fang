package main

import "core:fmt"
WORKERS :: 1

sums: [WORKERS]int

work :: proc(id: int) {
    total := 0
    for y := id; y < 2000; y += WORKERS {
        cy := 2*f64(y)/2000 - 1
        for x in 0..<2000 {
            cx := 2*f64(x)/2000 - 1.5
            r, i, rr, ii: f64
            n := 0
            for n < 200 && rr+ii <= 4 {
                i = 2*r*i + cy
                r = rr - ii + cx
                rr = r*r
                ii = i*i
                n += 1
            }
            total += n
        }
    }
    sums[id] = total
}

main :: proc() {
    work(0)
    total := 0
    for v in sums { total += v }
    fmt.println(total)
}
