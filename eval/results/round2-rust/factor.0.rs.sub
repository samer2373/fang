use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut out = String::new();
    for line in input.lines() {
        let t = line.trim();
        if t.is_empty() {
            continue;
        }
        let mut n: u64 = t.parse().unwrap();
        let mut parts: Vec<String> = Vec::new();
        let mut p: u64 = 2;
        while p * p <= n {
            if n % p == 0 {
                let mut e: u32 = 0;
                while n % p == 0 {
                    n /= p;
                    e += 1;
                }
                if e == 1 {
                    parts.push(p.to_string());
                } else {
                    parts.push(format!("{}^{}", p, e));
                }
            }
            p += 1;
        }
        if n > 1 {
            parts.push(n.to_string());
        }
        out.push_str(&parts.join(" * "));
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
