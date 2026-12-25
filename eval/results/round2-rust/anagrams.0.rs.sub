use std::collections::{BTreeMap, BTreeSet};
use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();

    // key: the word's letters sorted; value: its distinct words, in byte order.
    let mut groups: BTreeMap<Vec<u8>, BTreeSet<String>> = BTreeMap::new();
    for w in input.split_whitespace() {
        let mut key: Vec<u8> = w.bytes().collect();
        key.sort();
        groups
            .entry(key)
            .or_insert_with(BTreeSet::new)
            .insert(w.to_string());
    }

    let mut lines: Vec<String> = groups
        .values()
        .map(|set| set.iter().cloned().collect::<Vec<String>>().join(" "))
        .collect();
    lines.sort();

    let mut out = String::new();
    for l in lines.iter() {
        out.push_str(l);
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
