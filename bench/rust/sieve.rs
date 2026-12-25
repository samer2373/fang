fn main() {
    const N: usize = 100_000_000;
    let mut marked = vec![0u8; N + 1];
    // Each odd prime's next multiple carries across cache-sized blocks.
    let mut next: Vec<_> = (3..=10000).step_by(2).map(|p| p * p).collect();
    let mut count = 1usize;
    for lo in (3..=N).step_by(32768) {
        let hi = (lo + 32768).min(N + 1);
        for (p, j) in (3..=10000).step_by(2).zip(&mut next) {
            if p * p >= hi {
                break;
            }
            if marked[p] == 0 {
                while *j < hi {
                    marked[*j] = 1;
                    *j += 2 * p
                }
            }
        }
        count += marked[lo..hi]
            .iter()
            .step_by(2)
            .filter(|&&v| v == 0)
            .count();
    }
    println!("{count}")
}
