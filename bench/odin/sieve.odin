package main

import "core:fmt"

main :: proc() {
    N :: 100_000_000
    marked := make([]u8, N+1)
    defer delete(marked)
    next: [10001]int
    for p := 3; p*p <= N; p += 2 { next[p] = p*p }
    primes := 1
    // Carry the first unmarked multiple forward to the next block.
    for lo := 3; lo <= N; lo += 32768 {
        hi := min(lo+32768, N+1)
        for p := 3; p*p < hi; p += 2 {
            if marked[p] != 0 { continue }
            j := next[p]
            for ; j < hi; j += 2*p { marked[j] = 1 }
            next[p] = j
        }
        for i := lo; i < hi; i += 2 {
            if marked[i] == 0 { primes += 1 }
        }
    }
    fmt.println(primes)
}
