use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut it = input.split_ascii_whitespace().map(|t| t.parse::<i64>().unwrap());
    let n = it.next().unwrap() as usize;
    let c = it.next().unwrap();

    let mut items: Vec<(i64, i64)> = Vec::with_capacity(n);
    for _ in 0..n {
        let w = it.next().unwrap();
        let v = it.next().unwrap();
        items.push((w, v));
    }

    // Capacity above the total weight is useless, so cap the table size.
    let total_w: i64 = items.iter().map(|&(w, _)| w).sum();
    let cap: usize = c.min(total_w).max(0) as usize;

    // dp[j] = best value using a subset of the items seen so far with weight <= j.
    let mut dp = vec![0i64; cap + 1];
    for &(w, v) in items.iter() {
        if w < 0 || w > cap as i64 {
            continue;
        }
        let wu = w as usize;
        for j in (wu..=cap).rev() {
            let cand = dp[j - wu] + v;
            if cand > dp[j] {
                dp[j] = cand;
            }
        }
    }

    let mut out = dp[cap].to_string();
    out.push('\n');
    io::stdout().write_all(out.as_bytes()).unwrap();
}
