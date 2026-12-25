use std::io::{self, Read};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut tok = input.split_ascii_whitespace();
    // little-endian decimal digits
    let a: Vec<u64> = tok
        .next()
        .unwrap_or("0")
        .bytes()
        .rev()
        .map(|x| (x - b'0') as u64)
        .collect();
    let b: Vec<u64> = tok
        .next()
        .unwrap_or("0")
        .bytes()
        .rev()
        .map(|x| (x - b'0') as u64)
        .collect();
    let mut res: Vec<u64> = vec![0; a.len() + b.len() + 1];
    for (i, &x) in a.iter().enumerate() {
        for (j, &y) in b.iter().enumerate() {
            res[i + j] += x * y;
        }
    }
    let mut digits: Vec<u8> = Vec::with_capacity(res.len() + 20);
    let mut carry: u64 = 0;
    for v in res {
        let t = v + carry;
        digits.push((t % 10) as u8);
        carry = t / 10;
    }
    while carry > 0 {
        digits.push((carry % 10) as u8);
        carry /= 10;
    }
    while digits.len() > 1 && digits[digits.len() - 1] == 0 {
        digits.pop();
    }
    let s: String = digits.iter().rev().map(|&d| (b'0' + d) as char).collect();
    println!("{}", s);
}
