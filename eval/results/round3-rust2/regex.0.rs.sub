use std::collections::BTreeSet;
use std::io::{self, BufRead, Write};

// Byte set (256 flags) for one character position.
type Class = [bool; 256];

enum Node {
    Cls(Box<Class>),
    Seq(Vec<Node>),
    Alt(Vec<Node>),
    Star(Box<Node>),
    Plus(Box<Node>),
    Opt(Box<Node>),
}

struct Parser<'a> {
    b: &'a [u8],
    i: usize,
}

impl<'a> Parser<'a> {
    fn alt(&mut self) -> Node {
        let mut alts = vec![self.seq()];
        while self.i < self.b.len() && self.b[self.i] == b'|' {
            self.i += 1;
            alts.push(self.seq());
        }
        if alts.len() == 1 {
            alts.pop().unwrap()
        } else {
            Node::Alt(alts)
        }
    }

    fn seq(&mut self) -> Node {
        let mut items = Vec::new();
        while self.i < self.b.len() && self.b[self.i] != b'|' && self.b[self.i] != b')' {
            let mut atom = self.atom();
            while self.i < self.b.len() && matches!(self.b[self.i], b'*' | b'+' | b'?') {
                atom = match self.b[self.i] {
                    b'*' => Node::Star(Box::new(atom)),
                    b'+' => Node::Plus(Box::new(atom)),
                    _ => Node::Opt(Box::new(atom)),
                };
                self.i += 1;
            }
            items.push(atom);
        }
        Node::Seq(items)
    }

    fn atom(&mut self) -> Node {
        let c = self.b[self.i];
        self.i += 1;
        match c {
            b'(' => {
                let inner = self.alt();
                if self.i < self.b.len() && self.b[self.i] == b')' {
                    self.i += 1;
                }
                inner
            }
            b'[' => {
                let mut set: Class = [false; 256];
                let mut neg = false;
                if self.b[self.i] == b'^' {
                    neg = true;
                    self.i += 1;
                }
                while self.i < self.b.len() && self.b[self.i] != b']' {
                    let lo = self.b[self.i];
                    self.i += 1;
                    if self.i + 1 < self.b.len() && self.b[self.i] == b'-' && self.b[self.i + 1] != b']' {
                        let hi = self.b[self.i + 1];
                        self.i += 2;
                        for ch in lo..=hi {
                            set[ch as usize] = true;
                        }
                    } else {
                        set[lo as usize] = true;
                    }
                }
                self.i += 1; // ']'
                if neg {
                    for v in set.iter_mut() {
                        *v = !*v;
                    }
                }
                Node::Cls(Box::new(set))
            }
            b'.' => Node::Cls(Box::new([true; 256])),
            other => {
                let mut set: Class = [false; 256];
                set[other as usize] = true;
                Node::Cls(Box::new(set))
            }
        }
    }
}

// All end positions of matches of `node` that start at `p`.
fn ends(node: &Node, text: &[u8], p: usize) -> BTreeSet<usize> {
    match node {
        Node::Cls(set) => {
            let mut r = BTreeSet::new();
            if p < text.len() && set[text[p] as usize] {
                r.insert(p + 1);
            }
            r
        }
        Node::Seq(items) => {
            let mut cur: BTreeSet<usize> = BTreeSet::new();
            cur.insert(p);
            for it in items {
                let mut next = BTreeSet::new();
                for &q in &cur {
                    next.extend(ends(it, text, q));
                }
                cur = next;
            }
            cur
        }
        Node::Alt(alts) => {
            let mut r = BTreeSet::new();
            for a in alts {
                r.extend(ends(a, text, p));
            }
            r
        }
        Node::Star(n) => {
            let mut start = BTreeSet::new();
            start.insert(p);
            star(n, text, start)
        }
        Node::Plus(n) => {
            let first = ends(n, text, p);
            star(n, text, first)
        }
        Node::Opt(n) => {
            let mut r = ends(n, text, p);
            r.insert(p);
            r
        }
    }
}

// Closure: zero or more further repetitions of `n` starting from `starts`.
fn star(n: &Node, text: &[u8], starts: BTreeSet<usize>) -> BTreeSet<usize> {
    let mut result = starts.clone();
    let mut frontier: Vec<usize> = starts.into_iter().collect();
    while let Some(p) = frontier.pop() {
        for q in ends(n, text, p) {
            if result.insert(q) {
                frontier.push(q);
            }
        }
    }
    result
}

fn main() {
    let stdin = io::stdin();
    let mut out = String::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        if line.is_empty() {
            continue;
        }
        let (pat, text) = match line.split_once(' ') {
            Some((p, t)) => (p, t),
            None => (line.as_str(), ""),
        };
        let mut parser = Parser { b: pat.as_bytes(), i: 0 };
        let mut root = Node::Seq(Vec::new());
        // Top-level: parse alternatives until the end of the pattern.
        while parser.i < parser.b.len() {
            root = parser.alt();
            if parser.i < parser.b.len() {
                // Unbalanced ')': skip it and continue.
                parser.i += 1;
                let rest = parser.alt();
                root = Node::Seq(vec![root, rest]);
            }
        }
        let tb = text.as_bytes();
        let mut found = false;
        for s in 0..=tb.len() {
            let e = ends(&root, tb, s);
            if let Some(&last) = e.iter().next_back() {
                out.push_str(&format!("{} {}\n", s, last));
                found = true;
                break;
            }
        }
        if !found {
            out.push_str("none\n");
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
