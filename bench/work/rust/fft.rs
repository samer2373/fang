use std::f64::consts::PI;

#[derive(Clone, Copy)]
struct Complex { re: f64, im: f64 }

// `turns` holds e^(-2 pi i k / n) for k below n / 2.
fn table(n: usize) -> Vec<Complex> {
    (0..n / 2)
        .map(|k| {
            let a = -2.0 * PI * k as f64 / n as f64;
            Complex { re: a.cos(), im: a.sin() }
        })
        .collect()
}
fn fft(a: &mut [Complex], turns: &[Complex], back: bool) {
    let n = a.len();
    let mut j = 0;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j |= bit;
        if i < j { a.swap(i, j); }
    }
    let mut len = 2;
    while len <= n {
        let step = n / len;
        for part in a.chunks_exact_mut(len) {
            let (low, high) = part.split_at_mut(len / 2);
            for (k, (p, q)) in low.iter_mut().zip(high).enumerate() {
                let t = turns[k * step];
                let im = if back { -t.im } else { t.im };
                let (x, y) = (*p, *q);
                let re2 = y.re * t.re - y.im * im;
                let im2 = y.re * im + y.im * t.re;
                *p = Complex { re: x.re + re2, im: x.im + im2 };
                *q = Complex { re: x.re - re2, im: x.im - im2 };
            }
        }
        len *= 2;
    }
    if back {
        for x in a.iter_mut() {
            x.re /= n as f64;
            x.im /= n as f64;
        }
    }
}
fn main() {
    let n = 1 << 20;
    let turns = table(n);
    let mut s = 17i64;
    let signal: Vec<Complex> = (0..n)
        .map(|_| {
            s = (s * 1103515245 + 12345) % 2147483648;
            Complex { re: (s >> 8) as f64 / 8388608.0 - 0.5, im: 0.0 }
        })
        .collect();
    let mut a = signal.clone();
    for round in 0..3 {
        fft(&mut a, &turns, false);
        if round == 0 {
            let power: f64 = a.iter().fold(0.0, |p, x| p + (x.re * x.re + x.im * x.im));
            println!("{:.6} {:.6} {:.6} {:.6}", a[1].re, a[1].im, a[n / 3].re, power / n as f64);
        }
        fft(&mut a, &turns, true);
    }
    let worst = a.iter().zip(&signal).fold(0.0f64, |w, (x, y)| w.max((x.re - y.re).abs()));
    println!("{}", worst < 0.000000000001);
}
