// Many words at once in a long text (Aho and Corasick).
use std::collections::HashSet;

struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}
struct Finder {
    next: Vec<i32>, // 256 for each state
    word: Vec<i32>, // the word that ends here, or -1
    more: Vec<i32>, // the next shorter state in which a word ends, or 0
}
fn finder(words: &[Vec<u8>]) -> Finder {
    let mut next = vec![0i32; 256];
    let mut word = vec![-1i32];
    for (n, w) in words.iter().enumerate() {
        let mut at = 0;
        for &c in w {
            let p = at * 256 + c as usize;
            if next[p] == 0 {
                next[p] = word.len() as i32;
                next.resize(next.len() + 256, 0);
                word.push(-1);
            }
            at = next[p] as usize;
        }
        word[at] = n as i32;
    }
    let mut fall = vec![0i32; word.len()];
    let mut more = vec![0i32; word.len()];
    let mut queue: Vec<usize> = Vec::new();
    for c in 0..256 { if next[c] != 0 { queue.push(next[c] as usize); } }
    let mut head = 0;
    while head < queue.len() {
        let at = queue[head];
        head += 1;
        let f = fall[at] as usize;
        more[at] = if word[f] >= 0 { f as i32 } else { more[f] };
        for c in 0..256 {
            let to = next[at * 256 + c] as usize;
            if to == 0 {
                next[at * 256 + c] = next[f * 256 + c];
            } else {
                fall[to] = next[f * 256 + c];
                queue.push(to);
            }
        }
    }
    Finder { next, word, more }
}
fn word_of(r: &mut Random, least: i64, more: i64) -> Vec<u8> {
    let n = r.next(more) + least;
    (0..n).map(|_| b'a' + r.next(26) as u8).collect()
}

fn main() {
    let mut r = Random { s: 2027 };
    let vocabulary: Vec<Vec<u8>> = (0..20000).map(|_| word_of(&mut r, 2, 9)).collect();
    let mut wanted = HashSet::new();
    let mut words = Vec::new();
    while words.len() < 400 {
        let w = if r.next(4) == 0 { word_of(&mut r, 2, 2) } else { vocabulary[r.next(20000) as usize].clone() };
        if wanted.insert(w.clone()) { words.push(w); }
    }
    let mut text: Vec<u8> = Vec::new();
    while text.len() < 60000000 {
        text.extend_from_slice(&vocabulary[r.next(20000) as usize]);
        text.push(if r.next(10) == 0 { b'\n' } else { b' ' });
    }
    let f = finder(&words);
    let mut hits = vec![0i64; words.len()];
    let mut lines = 0;
    let mut in_line = false;
    let mut at = 0;
    for &c in &text {
        if c == b'\n' {
            if in_line { lines += 1; }
            in_line = false;
        }
        at = f.next[at * 256 + c as usize] as usize;
        let mut s = if f.word[at] >= 0 { at } else { f.more[at] as usize };
        while s != 0 {
            hits[f.word[s] as usize] += 1;
            in_line = true;
            s = f.more[s] as usize;
        }
    }
    let mut total = 0;
    let mut top = 0;
    for (i, &n) in hits.iter().enumerate() {
        total += n;
        if n > hits[top] { top = i; }
    }
    println!("{} {total} {lines} {} {}", f.word.len(), String::from_utf8_lossy(&words[top]), hits[top]);
}
