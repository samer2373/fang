use std::io::{self, BufRead, Write};

enum Node {
    // one character matching a set; neg = complement; ranges are inclusive byte ranges
    Set { neg: bool, ranges: Vec<(u8, u8)> },
    Cat(Vec<Node>),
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
    fn peek(&self) -> u8 {
        if self.i < self.b.len() { self.b[self.i] } else { 0 }
    }

    fn at_end(&self) -> bool {
        self.i >= self.b.len()
    }

    fn parse_alt(&mut self) -> Node {
        let mut alts = vec![self.parse_cat()];
        while !self.at_end() && self.peek() == b'|' {
            self.i += 1;
            alts.push(self.parse_cat());
        }
        if alts.len() == 1 {
            alts.pop().unwrap()
        } else {
            Node::Alt(alts)
        }
    }

    fn parse_cat(&mut self) -> Node {
        let mut items = Vec::new();
        while !self.at_end() && self.peek() != b'|' && self.peek() != b')' {
            let mut a = self.atom();
            loop {
                match self.peek() {
                    b'*' if !self.at_end() => {
                        self.i += 1;
                        a = Node::Star(Box::new(a));
                    }
                    b'+' if !self.at_end() => {
                        self.i += 1;
                        a = Node::Plus(Box::new(a));
                    }
                    b'?' if !self.at_end() => {
                        self.i += 1;
                        a = Node::Opt(Box::new(a));
                    }
                    _ => break,
                }
            }
            items.push(a);
        }
        if items.len() == 1 {
            items.pop().unwrap()
        } else {
            Node::Cat(items)
        }
    }

    fn atom(&mut self) -> Node {
        let c = self.peek();
        if c == b'(' {
            self.i += 1;
            let n = self.parse_alt();
            if !self.at_end() && self.peek() == b')' {
                self.i += 1;
            }
            n
        } else if c == b'[' {
            self.i += 1;
            let mut neg = false;
            if !self.at_end() && self.peek() == b'^' {
                neg = true;
                self.i += 1;
            }
            let mut ranges = Vec::new();
            while !self.at_end() && self.peek() != b']' {
                let lo = self.peek();
                if self.i + 2 < self.b.len() && self.b[self.i + 1] == b'-' && self.b[self.i + 2] != b']' {
                    ranges.push((lo, self.b[self.i + 2]));
                    self.i += 3;
                } else {
                    ranges.push((lo, lo));
                    self.i += 1;
                }
            }
            if !self.at_end() {
                self.i += 1; // ']'
            }
            Node::Set { neg, ranges }
        } else if c == b'.' {
            self.i += 1;
            Node::Set { neg: true, ranges: Vec::new() }
        } else {
            self.i += 1;
            Node::Set { neg: false, ranges: vec![(c, c)] }
        }
    }
}

// all positions reachable by matching node from any position in cur
// sets are boolean vectors over positions 0..=n
fn step(node: &Node, t: &[u8], cur: &[bool]) -> Vec<bool> {
    let n = t.len();
    match node {
        Node::Set { neg, ranges } => {
            let mut res = vec![false; n + 1];
            for p in 0..n {
                if cur[p] {
                    let c = t[p];
                    let inside = ranges.iter().any(|&(a, b)| c >= a && c <= b);
                    if inside != *neg {
                        res[p + 1] = true;
                    }
                }
            }
            res
        }
        Node::Cat(items) => {
            let mut c = cur.to_vec();
            for it in items {
                c = step(it, t, &c);
            }
            c
        }
        Node::Alt(alts) => {
            let mut res = vec![false; n + 1];
            for a in alts {
                let r = step(a, t, cur);
                for i in 0..=n {
                    res[i] = res[i] || r[i];
                }
            }
            res
        }
        Node::Opt(x) => {
            let r = step(x, t, cur);
            let mut res = cur.to_vec();
            for i in 0..=n {
                res[i] = res[i] || r[i];
            }
            res
        }
        Node::Star(x) => closure(x, t, cur),
        Node::Plus(x) => {
            let first = step(x, t, cur);
            closure(x, t, &first)
        }
    }
}

// positions reachable by zero or more repetitions of x starting from cur
fn closure(x: &Node, t: &[u8], cur: &[bool]) -> Vec<bool> {
    let n = t.len();
    let mut res = cur.to_vec();
    let mut frontier = cur.to_vec();
    loop {
        let nxt = step(x, t, &frontier);
        let mut newf = vec![false; n + 1];
        let mut any = false;
        for i in 0..=n {
            if nxt[i] && !res[i] {
                res[i] = true;
                newf[i] = true;
                any = true;
            }
        }
        if !any {
            break;
        }
        frontier = newf;
    }
    res
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let line = line.trim_end_matches('\r');
        if line.is_empty() {
            continue;
        }
        let (pat, text) = match line.find(' ') {
            Some(p) => (&line[..p], &line[p + 1..]),
            None => (line, ""),
        };
        let mut parser = Parser { b: pat.as_bytes(), i: 0 };
        let mut root = parser.parse_alt();
        // stray ')' at top level: treat the rest as a continuation
        while !parser.at_end() {
            parser.i += 1;
            let more = parser.parse_alt();
            root = Node::Cat(vec![root, more]);
        }
        let t = text.as_bytes();
        let n = t.len();
        let mut answer: Option<(usize, usize)> = None;
        for start in 0..=n {
            let mut cur = vec![false; n + 1];
            cur[start] = true;
            let res = step(&root, t, &cur);
            if let Some(end) = (0..=n).rev().find(|&e| res[e]) {
                answer = Some((start, end));
                break;
            }
        }
        match answer {
            Some((s, e)) => writeln!(out, "{} {}", s, e).unwrap(),
            None => writeln!(out, "none").unwrap(),
        }
    }
}
