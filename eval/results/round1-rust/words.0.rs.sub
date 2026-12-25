use std::collections::BTreeMap;
use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let (first, rest) = match input.find('\n') {
        Some(i) => (&input[..i], &input[i + 1..]),
        None => (input.as_str(), ""),
    };
    let k: usize = first.trim().parse().unwrap_or(0);
    let mut counts: BTreeMap<String, usize> = BTreeMap::new();
    let mut cur = String::new();
    for ch in rest.chars().chain(std::iter::once(' ')) {
        if ch.is_ascii_alphabetic() {
            cur.push(ch.to_ascii_lowercase());
        } else if !cur.is_empty() {
            *counts.entry(cur.clone()).or_insert(0) += 1;
            cur.clear();
        }
    }
    let mut items: Vec<(String, usize)> = counts.into_iter().collect();
    items.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
    let mut out = String::new();
    for (w, c) in items.iter().take(k) {
        out.push_str(&format!("{} {}\n", w, c));
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
