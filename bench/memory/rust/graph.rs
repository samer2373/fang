use std::{collections::BinaryHeap, cmp::Reverse};
#[derive(Clone)] struct Edge { to: usize, cost: i64 }
fn main() {
    let n = 200000i64; let mut out: Vec<Vec<Edge>> = vec![vec![]; n as usize]; let mut s = 5i64;
    for _ in 0..n * 5 {
        s = (s * 1103515245 + 12345) % 2147483648; let a = s / 16 % n;
        s = (s * 1103515245 + 12345) % 2147483648;
        out[a as usize].push(Edge { to: (s / 16 % n) as usize, cost: s / 1024 % 100 + 1 });
    }
    let mut dist = vec![i64::MAX; n as usize]; let mut todo = BinaryHeap::new();
    dist[0] = 0; todo.push(Reverse((0i64, 0usize)));
    while let Some(Reverse((sd, at))) = todo.pop() {
        if sd > dist[at] { continue }
        for e in &out[at] { let d = sd + e.cost; if d < dist[e.to] { dist[e.to] = d; todo.push(Reverse((d, e.to))) } }
    }
    let (mut far, mut seen) = (0, 0); for d in dist { if d < i64::MAX { seen += 1; far = far.max(d) } }
    println!("{seen} {far}");
}
