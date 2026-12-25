fn next(s: &mut u64) -> u64 {
    *s = s.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *s;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}
use std::{
    collections::HashMap,
    hash::{BuildHasherDefault, Hasher},
};
#[derive(Default)]
struct Multiply(u64);
impl Hasher for Multiply {
    fn write_u64(&mut self, x: u64) {
        self.0 = x.wrapping_mul(0x9e3779b97f4a7c15)
    }
    fn write(&mut self, b: &[u8]) {
        for &x in b {
            self.write_u64(self.0 ^ x as u64)
        }
    }
    fn finish(&self) -> u64 {
        self.0
    }
}
fn main() {
    let mut s = 1;
    let mut m = HashMap::<u64, u64, BuildHasherDefault<Multiply>>::with_capacity_and_hasher(
        1_000_000,
        Default::default(),
    );
    for _ in 0..5_000_000 {
        *m.entry(next(&mut s) % 1_000_000).or_default() += 1
    }
    println!("{}\n{}", m.len(), m.values().map(|v| v * v).sum::<u64>())
}
