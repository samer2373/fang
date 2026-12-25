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
use std::sync::{Barrier, RwLock};
fn main() {
    const THREADS: usize = 16;
    let u = RwLock::new([1.; N]);
    let v = RwLock::new([0.; N]);
    let tmp = RwLock::new([0.; N]);
    let phase = Barrier::new(THREADS);
    std::thread::scope(|scope| {
        for id in 0..THREADS {
            let (u, v, tmp, phase) = (&u, &v, &tmp, &phase);
            scope.spawn(move || {
                let lo = id * N / THREADS;
                let hi = (id + 1) * N / THREADS;
                let mut part = vec![0.; hi - lo];
                for _ in 0..10 {
                    for (src, dest) in [(u, v), (v, u)] {
                        rows::<false>(&*src.read().unwrap(), &mut part, lo);
                        tmp.write().unwrap()[lo..hi].copy_from_slice(&part);
                        phase.wait();
                        rows::<true>(&*tmp.read().unwrap(), &mut part, lo);
                        dest.write().unwrap()[lo..hi].copy_from_slice(&part);
                        phase.wait();
                    }
                }
            });
        }
    });
    let u = u.into_inner().unwrap();
    let v = v.into_inner().unwrap();
    let uv: f64 = u.iter().zip(&v).map(|(x, y)| x * y).sum();
    let vv: f64 = v.iter().map(|x| x * x).sum();
    println!("{:.9}", (uv / vv).sqrt())
}
