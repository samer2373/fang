fn dot(a: &[f64], b: &[f64]) -> f64 {
    let mut sum = [0.; 8];
    for _ in 0..50 {
        for (x, y) in a.chunks_exact(8).zip(b.chunks_exact(8)) {
            for i in 0..8 {
                sum[i] += x[i] * y[i]
            }
        }
    }
    sum.iter().sum()
}
fn main() {
    let a: Vec<_> = (0..10_000_000).map(|i| i as f64 * 0.5).collect();
    let b: Vec<_> = (1..=10_000_000).map(|i| 1. / i as f64).collect();
    let n = dot(&a, &b);
    println!("{n:.9}")
}
