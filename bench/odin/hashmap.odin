package main

import "core:fmt"
next :: proc(state: ^u64) -> u64 {
    state^ += 0x9e3779b97f4a7c15
    z := state^
    z = (z ~ (z >> 30)) * 0xbf58476d1ce4e5b9
    z = (z ~ (z >> 27)) * 0x94d049bb133111eb
    return z ~ (z >> 31)
}

Entry :: struct { key, value: u64 }

main :: proc() {
    MASK :: (1<<21)-1
    table := make([]Entry, MASK+1)
    defer delete(table)
    state := u64(1)
    keys, sum: u64
    for _ in 0..<5_000_000 {
        key := next(&state) % 1_000_000
        pos := (key * 0x9e3779b97f4a7c15) >> 43
        // Positive counts let zero denote an unused slot.
        for table[pos].value != 0 && table[pos].key != key {
            pos = (pos+1) & MASK
        }
        if table[pos].value == 0 {
            table[pos].key = key
            keys += 1
        }
        table[pos].value += 1
    }
    for e in table { sum += e.value*e.value }
    fmt.println(keys)
    fmt.println(sum)
}
