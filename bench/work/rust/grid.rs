use std::cmp::Reverse;
use std::collections::BinaryHeap;

fn main() {
    let w = 2000usize;
    let mut s = 11i64;
    let cost: Vec<i32> = (0..w * w)
        .map(|_| {
            s = (s * 1103515245 + 12345) % 2147483648;
            ((s >> 8) % 9 + 1) as i32
        })
        .collect();
    let mut dist = vec![i32::MAX; w * w];
    let mut todo = BinaryHeap::new();
    dist[0] = 0;
    todo.push(Reverse((0i32, 0i32)));
    while let Some(Reverse((d0, at))) = todo.pop() {
        let at = at as usize;
        if d0 > dist[at] { continue; }
        let (x, y) = ((at % w) as i64, (at / w) as i64);
        for (dx, dy) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
            let (nx, ny) = (x + dx, y + dy);
            if nx < 0 || ny < 0 || nx >= w as i64 || ny >= w as i64 { continue; }
            let to = ny as usize * w + nx as usize;
            let d = d0 + cost[to];
            if d < dist[to] {
                dist[to] = d;
                todo.push(Reverse((d, to as i32)));
            }
        }
    }
    let far = dist.iter().max().unwrap();
    let sum: i64 = dist.iter().map(|&d| d as i64).sum();
    println!("{} {far} {sum}", dist[w * w - 1]);
}
