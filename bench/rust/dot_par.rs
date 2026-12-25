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
    let mut a = vec![0.; 10_000_000];
    let mut b = vec![0.; 10_000_000];
    let n = std::thread::scope(|s| {
        a.chunks_mut(625000)
            .zip(b.chunks_mut(625000))
            .enumerate()
            .map(|(k, (x, y))| {
                s.spawn(move || {
                    for (j, (a, b)) in x.iter_mut().zip(y.iter_mut()).enumerate() {
                        let i = k * 625000 + j;
                        *a = i as f64 * 0.5;
                        *b = 1. / (i + 1) as f64;
                    }
                    dot(x, y)
                })
            })
            .collect::<Vec<_>>()
            .into_iter()
            .map(|t| t.join().unwrap())
            .sum::<f64>()
    });
    println!("{n:.9}")
}
