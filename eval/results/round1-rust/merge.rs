use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let nums: Vec<i64> = input
        .split_ascii_whitespace()
        .map(|t| t.parse().unwrap())
        .collect();
    let mut iv: Vec<(i64, i64)> = nums.chunks_exact(2).map(|c| (c[0], c[1])).collect();
    iv.sort();
    let mut merged: Vec<(i64, i64)> = Vec::new();
    for (a, b) in iv {
        if let Some(last) = merged.last_mut() {
            if a <= last.1 {
                if b > last.1 {
                    last.1 = b;
                }
                continue;
            }
        }
        merged.push((a, b));
    }
    let mut out = String::new();
    for (a, b) in merged {
        out.push_str(&format!("{} {}\n", a, b));
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
