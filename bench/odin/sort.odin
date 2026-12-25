package main

import "core:fmt"
import "core:slice"

next :: proc(state: ^u64) -> u64 {
    state^ += 0x9e3779b97f4a7c15
    z := state^
    z = (z ~ (z >> 30)) * 0xbf58476d1ce4e5b9
    z = (z ~ (z >> 27)) * 0x94d049bb133111eb
    return z ~ (z >> 31)
}

main :: proc() {
    a := make([]u64, 10_000_000)
    defer delete(a)
    state := u64(42)
    for &v in a { v = next(&state) }
    slice.sort(a)
    assert(slice.is_sorted(a))
    sum: u64
    for v, i in a { sum += v ~ u64(i) }
    fmt.println(sum)
}
