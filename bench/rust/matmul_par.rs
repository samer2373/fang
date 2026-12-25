const N: usize = 1000;
fn mul(a: &[f64], b: &[f64], c: &mut [f64]) {
    for (row, out) in a.chunks_exact(N).zip(c.chunks_exact_mut(N)) {
        for (&x, y) in row.iter().zip(b.chunks_exact(N)) {
            for j in 0..N {
                out[j] += x * y[j]
            }
        }
    }
}
fn main() {
    let mut a = vec![0.; N * N];
    let mut b = vec![0.; N * N];
    let mut c = vec![0.; N * N];
    for i in 0..N {
        for j in 0..N {
            a[i * N + j] = (i * j % 7 + 1) as f64;
            b[i * N + j] = ((i + j) % 5) as f64 - 2.
        }
    }
    let b = &b;
    std::thread::scope(|s| {
        for (x, z) in a.chunks(63 * N).zip(c.chunks_mut(63 * N)) {
            s.spawn(move || mul(x, b, z));
        }
    });
    println!("{:.0}\n{:.0}", c.iter().sum::<f64>(), c[123 * N + 456])
}
