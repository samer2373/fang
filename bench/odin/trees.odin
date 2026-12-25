package main

import "core:fmt"
import "core:mem"

Node :: struct { left, right: ^Node }

build :: proc(pool: []Node, cursor: ^int, depth: int) -> ^Node {
    root := &pool[cursor^]
    cursor^ += 1
    if depth == 0 {
        root^ = {}
    } else {
        root.left = build(pool, cursor, depth-1)
        root.right = build(pool, cursor, depth-1)
    }
    return root
}

count :: proc(root: ^Node) -> int {
    if root.left == nil { return 1 }
    return 1 + count(root.left) + count(root.right)
}

main :: proc() {
    data := make([]byte, (1<<19)*size_of(Node))
    defer delete(data)
    arena: mem.Arena
    mem.arena_init(&arena, data)
    alloc := mem.arena_allocator(&arena)
    total := 0
    for _ in 0..<200 {
        pool := make([]Node, (1<<19)-1, alloc)
        cursor := 0
        total += count(build(pool, &cursor, 18))
        free_all(alloc)
    }
    fmt.println(total)
}
