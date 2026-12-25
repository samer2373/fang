const N: usize = 3000;
fn rows<const T: bool>(a: &[f64], out: &mut [f64], start: usize) {
    for (i, v) in out.iter_mut().enumerate() {
        let i = (start + i) as f64;
        let mut sum = [0.; 8];
        for (k, chunk) in a.chunks_exact(8).enumerate() {
            for l in 0..8 {
                let j = (k * 8) as f64 + l as f64;
                let d = i + j;
                let den = d * (d + 1.) * 0.5 + (if T { j } else { i }) + 1.;
                sum[l] += chunk[l] / den
            }
        }
        *v = sum.iter().sum()
    }
}
fn apply<const T: bool>(a: &[f64], out: &mut [f64]) {
    rows::<T>(a, out, 0)
}
fn main() {
    let mut u = vec![1.; N];
    let mut v = vec![0.; N];
    let mut t = vec![0.; N];
    for _ in 0..10 {
        apply::<false>(&u, &mut t);
        apply::<true>(&t, &mut v);
        apply::<false>(&v, &mut t);
        apply::<true>(&t, &mut u)
    }
    let uv: f64 = u.iter().zip(&v).map(|(x, y)| x * y).sum();
    let vv: f64 = v.iter().map(|x| x * x).sum();
    println!("{:.9}", (uv / vv).sqrt())
}
