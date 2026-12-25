use std::io::{self, Read, Write};

fn flush_line(out: &mut String, line: &[&str], len: usize, k: usize) {
    for _ in len..k {
        out.push(' ');
    }
    out.push_str(&line.join(" "));
    out.push('\n');
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut it = input.split_whitespace();
    let k: usize = match it.next() {
        Some(t) => t.parse().unwrap(),
        None => return,
    };

    let mut out = String::new();
    let mut line: Vec<&str> = Vec::new();
    let mut len: usize = 0;
    for w in it {
        let wl = w.chars().count();
        if line.is_empty() {
            line.push(w);
            len = wl;
        } else if len + 1 + wl <= k {
            line.push(w);
            len += 1 + wl;
        } else {
            flush_line(&mut out, &line, len, k);
            line.clear();
            line.push(w);
            len = wl;
        }
    }
    if !line.is_empty() {
        flush_line(&mut out, &line, len, k);
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
