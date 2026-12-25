fn next(s: &mut u64) -> u64 {
    *s = s.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *s;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}
fn main() {
    let mut s = 42;
    let mut a: Vec<_> = (0..10_000_000).map(|_| next(&mut s)).collect();
    a.sort_unstable();
    assert!(a.is_sorted());
    println!(
        "{}",
        a.iter()
            .enumerate()
            .fold(0u64, |sum, (i, x)| sum.wrapping_add(x ^ i as u64))
    )
}
