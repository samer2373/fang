fn rows(start: usize, stride: usize) -> u64 {
    let mut total = 0;
    for y in (start..2000).step_by(stride) {
        let cy = 2.0 * y as f64 / 2000.0 - 1.0;
        for x in 0..2000 {
            let cx = 2.0 * x as f64 / 2000.0 - 1.5;
            let (mut r, mut i, mut rr, mut ii) = (0., 0., 0., 0.);
            let mut n = 0;
            while n < 200 && rr + ii <= 4. {
                i = 2. * r * i + cy;
                r = rr - ii + cx;
                rr = r * r;
                ii = i * i;
                n += 1
            }
            total += n
        }
    }
    total
}
fn main() {
    let n = std::thread::scope(|s| {
        (0..16)
            .map(|i| s.spawn(move || rows(i, 16)))
            .collect::<Vec<_>>()
            .into_iter()
            .map(|t| t.join().unwrap())
            .sum::<u64>()
    });
    println!("{n}")
}
