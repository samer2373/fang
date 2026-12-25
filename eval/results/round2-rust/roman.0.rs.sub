use std::io::{self, Read, Write};

fn to_roman(mut n: i64) -> String {
    let table: [(i64, &str); 13] = [
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    ];
    let mut s = String::new();
    for &(v, sym) in table.iter() {
        while n >= v {
            s.push_str(sym);
            n -= v;
        }
    }
    s
}

fn digit_value(c: u8) -> i64 {
    match c {
        b'I' => 1,
        b'V' => 5,
        b'X' => 10,
        b'L' => 50,
        b'C' => 100,
        b'D' => 500,
        b'M' => 1000,
        _ => 0,
    }
}

fn from_roman(s: &str) -> i64 {
    let b = s.as_bytes();
    let mut total: i64 = 0;
    for i in 0..b.len() {
        let v = digit_value(b[i]);
        if i + 1 < b.len() && v < digit_value(b[i + 1]) {
            total -= v;
        } else {
            total += v;
        }
    }
    total
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut out = String::new();
    for line in input.lines() {
        let t = line.trim();
        if t.is_empty() {
            continue;
        }
        if t.bytes().all(|c| c.is_ascii_digit()) {
            let n: i64 = t.parse().unwrap();
            out.push_str(&to_roman(n));
        } else {
            out.push_str(&from_roman(t).to_string());
        }
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
