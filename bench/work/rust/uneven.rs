use std::sync::atomic::{AtomicI64, Ordering};

struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}
// The most value that fits into a knapsack; the size of the problem depends very much on `seed`.
fn knapsack(seed: i64) -> i64 {
    let mut r = Random { s: seed * 7919 + 1 };
    for _ in 0..5 { r.next(2); }
    let d = r.next(100);
    let room = (500 + d * d * d / 8) as usize;
    let mut best = vec![0i64; room + 1];
    for _ in 0..100 {
        let weight = r.next(room as i64 / 10) as usize + 1;
        let value = r.next(1000) + weight as i64;
        for k in (weight..=room).rev() { best[k] = best[k].max(best[k - weight] + value); }
    }
    best[room]
}
fn main() {
    let n = 1000;
    let out: Vec<AtomicI64> = (0..n).map(|_| AtomicI64::new(0)).collect();
    let next = AtomicI64::new(0);
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(1, |n| n.get()) {
            s.spawn(|| {
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    if i >= n { break; }
                    out[i as usize].store(knapsack(i), Ordering::Relaxed);
                }
            });
        }
    });
    let out: Vec<i64> = out.into_iter().map(|x| x.into_inner()).collect();
    let h = out.iter().fold(0, |h, v| (h * 31 + v) % 1000000007);
    println!("{} {} {h}", out.iter().max().unwrap(), out.iter().min().unwrap());
}
