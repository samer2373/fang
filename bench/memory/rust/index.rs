use std::collections::HashMap;
fn main() {
    let text = std::fs::read_to_string("words.txt").unwrap();
    let mut index: HashMap<&str, Vec<i64>> = HashMap::new();
    for (n, line) in text.lines().enumerate() { for w in line.split(' ') { index.entry(w).or_default().push(n as i64) } }
    let mut words: Vec<&str> = index.keys().copied().collect(); words.sort();
    let mut sum = 0; for w in &words { for n in &index[w] { sum = (sum * 31 + n) % 1000003 } }
    println!("{} {} {sum}", words.len(), words[0]);
}
