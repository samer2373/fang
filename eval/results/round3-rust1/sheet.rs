use std::collections::{BTreeMap, HashMap};
use std::io::{self, BufRead, Write};

// cell key: (column letter, row number); BTreeMap order = letter, then row
type Key = (u8, u64);

#[derive(Clone, Debug)]
enum Tok {
    Num(i128),
    Cell(u8, u64),
    Func(String),
    Op(u8),
    LP,
    RP,
    Comma,
    Colon,
}

#[derive(Clone, Debug)]
enum Arg {
    E(Expr),
    Range(Key, Key),
}

#[derive(Clone, Debug)]
enum Expr {
    Num(i128),
    Ref(Key),
    Neg(Box<Expr>),
    Bin(u8, Box<Expr>, Box<Expr>),
    // true = MAX, false = SUM
    Func(bool, Vec<Arg>),
}

fn tokenize(s: &str) -> Vec<Tok> {
    let b = s.as_bytes();
    let mut out = Vec::new();
    let mut i = 0;
    while i < b.len() {
        let c = b[i];
        if c == b' ' || c == b'\t' || c == b'\r' {
            i += 1;
        } else if c.is_ascii_digit() {
            let st = i;
            while i < b.len() && b[i].is_ascii_digit() {
                i += 1;
            }
            out.push(Tok::Num(s[st..i].parse().unwrap()));
        } else if c.is_ascii_alphabetic() {
            let st = i;
            while i < b.len() && b[i].is_ascii_alphanumeric() {
                i += 1;
            }
            let w = &s[st..i];
            let wb = w.as_bytes();
            if wb.len() >= 2 && wb[0].is_ascii_uppercase() && wb[1..].iter().all(|x| x.is_ascii_digit()) {
                out.push(Tok::Cell(wb[0], w[1..].parse().unwrap()));
            } else {
                out.push(Tok::Func(w.to_string()));
            }
        } else {
            match c {
                b'(' => out.push(Tok::LP),
                b')' => out.push(Tok::RP),
                b',' => out.push(Tok::Comma),
                b':' => out.push(Tok::Colon),
                _ => out.push(Tok::Op(c)),
            }
            i += 1;
        }
    }
    out
}

struct Parser {
    t: Vec<Tok>,
    p: usize,
}

impl Parser {
    fn peek(&self) -> Option<&Tok> {
        self.t.get(self.p)
    }

    fn peek_op(&self) -> Option<u8> {
        match self.t.get(self.p) {
            Some(Tok::Op(c)) => Some(*c),
            _ => None,
        }
    }

    fn expr(&mut self) -> Expr {
        let mut l = self.term();
        while let Some(c) = self.peek_op() {
            if c == b'+' || c == b'-' {
                self.p += 1;
                let r = self.term();
                l = Expr::Bin(c, Box::new(l), Box::new(r));
            } else {
                break;
            }
        }
        l
    }

    fn term(&mut self) -> Expr {
        let mut l = self.unary();
        while let Some(c) = self.peek_op() {
            if c == b'*' || c == b'/' {
                self.p += 1;
                let r = self.unary();
                l = Expr::Bin(c, Box::new(l), Box::new(r));
            } else {
                break;
            }
        }
        l
    }

    fn unary(&mut self) -> Expr {
        if self.peek_op() == Some(b'-') {
            self.p += 1;
            return Expr::Neg(Box::new(self.unary()));
        }
        if self.peek_op() == Some(b'+') {
            self.p += 1;
            return self.unary();
        }
        self.primary()
    }

    fn primary(&mut self) -> Expr {
        let t = self.peek().cloned();
        self.p += 1;
        match t {
            Some(Tok::Num(n)) => Expr::Num(n),
            Some(Tok::Cell(c, r)) => Expr::Ref((c, r)),
            Some(Tok::Func(name)) => {
                // expect '('
                self.p += 1;
                let mut args = Vec::new();
                loop {
                    let is_range = matches!(self.peek(), Some(Tok::Cell(..)))
                        && matches!(self.t.get(self.p + 1), Some(Tok::Colon));
                    if is_range {
                        let a = match self.t[self.p] {
                            Tok::Cell(c, r) => (c, r),
                            _ => unreachable!(),
                        };
                        let b = match self.t[self.p + 2] {
                            Tok::Cell(c, r) => (c, r),
                            _ => (a.0, a.1),
                        };
                        self.p += 3;
                        args.push(Arg::Range(a, b));
                    } else {
                        args.push(Arg::E(self.expr()));
                    }
                    if matches!(self.peek(), Some(Tok::Comma)) {
                        self.p += 1;
                    } else {
                        break;
                    }
                }
                // ')'
                self.p += 1;
                Expr::Func(name == "MAX", args)
            }
            Some(Tok::LP) => {
                let e = self.expr();
                self.p += 1; // ')'
                e
            }
            _ => Expr::Num(0),
        }
    }
}

// Value of an evaluation: None means #DIV
type Val = Option<i128>;

struct Sheet {
    cells: BTreeMap<Key, Expr>,
    memo: HashMap<Key, Val>,
}

impl Sheet {
    fn in_rect(k: &Key, a: &Key, b: &Key) -> bool {
        let (c1, c2) = (a.0.min(b.0), a.0.max(b.0));
        let (r1, r2) = (a.1.min(b.1), a.1.max(b.1));
        k.0 >= c1 && k.0 <= c2 && k.1 >= r1 && k.1 <= r2
    }

    fn cell_val(&mut self, k: Key) -> Val {
        if let Some(v) = self.memo.get(&k) {
            return *v;
        }
        let v = match self.cells.get(&k).cloned() {
            None => Some(0),
            Some(e) => self.eval(&e),
        };
        self.memo.insert(k, v);
        v
    }

    fn range_stats(&mut self, a: Key, b: Key) -> (Option<i128>, Option<i128>) {
        // returns (sum, max) over the rectangle, undefined cells count as 0; None = #DIV
        let (c1, c2) = (a.0.min(b.0), a.0.max(b.0));
        let (r1, r2) = (a.1.min(b.1), a.1.max(b.1));
        let keys: Vec<Key> = self
            .cells
            .keys()
            .filter(|k| Self::in_rect(k, &a, &b))
            .cloned()
            .collect();
        let area: i128 = (c2 as i128 - c1 as i128 + 1) * (r2 as i128 - r1 as i128 + 1);
        let mut sum: i128 = 0;
        let mut max: Option<i128> = None;
        let mut any_div = false;
        let defined = keys.len() as i128;
        for k in keys {
            match self.cell_val(k) {
                None => any_div = true,
                Some(v) => {
                    sum += v;
                    max = Some(match max {
                        None => v,
                        Some(m) => m.max(v),
                    });
                }
            }
        }
        if any_div {
            return (None, None);
        }
        let undefined = area - defined;
        if undefined > 0 {
            max = Some(match max {
                None => 0,
                Some(m) => m.max(0),
            });
        }
        (Some(sum), Some(max.unwrap_or(0)))
    }

    fn eval(&mut self, e: &Expr) -> Val {
        match e {
            Expr::Num(n) => Some(*n),
            Expr::Ref(k) => self.cell_val(*k),
            Expr::Neg(x) => {
                let v = self.eval(x)?;
                Some(-v)
            }
            Expr::Bin(op, l, r) => {
                let a = self.eval(l)?;
                let b = self.eval(r)?;
                match op {
                    b'+' => Some(a + b),
                    b'-' => Some(a - b),
                    b'*' => Some(a * b),
                    _ => {
                        if b == 0 {
                            None
                        } else {
                            let q = a / b;
                            if a % b != 0 && ((a < 0) != (b < 0)) {
                                Some(q - 1)
                            } else {
                                Some(q)
                            }
                        }
                    }
                }
            }
            Expr::Func(is_max, args) => {
                let mut sum: i128 = 0;
                let mut best: Option<i128> = None;
                let mut any = false;
                for a in args {
                    match a {
                        Arg::E(x) => {
                            let v = self.eval(x)?;
                            sum += v;
                            best = Some(match best {
                                None => v,
                                Some(m) => m.max(v),
                            });
                            any = true;
                        }
                        Arg::Range(p, q) => {
                            let (s, m) = self.range_stats(*p, *q);
                            let s = s?;
                            let m = m?;
                            sum += s;
                            best = Some(match best {
                                None => m,
                                Some(x) => x.max(m),
                            });
                            any = true;
                        }
                    }
                }
                if *is_max {
                    Some(if any { best.unwrap() } else { 0 })
                } else {
                    Some(sum)
                }
            }
        }
    }
}

// all cell references (defined cells only) that an expression depends on
fn refs(e: &Expr, cells: &BTreeMap<Key, Expr>, out: &mut Vec<Key>) {
    match e {
        Expr::Num(_) => {}
        Expr::Ref(k) => {
            if cells.contains_key(k) {
                out.push(*k);
            }
        }
        Expr::Neg(x) => refs(x, cells, out),
        Expr::Bin(_, l, r) => {
            refs(l, cells, out);
            refs(r, cells, out);
        }
        Expr::Func(_, args) => {
            for a in args {
                match a {
                    Arg::E(x) => refs(x, cells, out),
                    Arg::Range(p, q) => {
                        for k in cells.keys() {
                            if Sheet::in_rect(k, p, q) {
                                out.push(*k);
                            }
                        }
                    }
                }
            }
        }
    }
}

fn main() {
    let stdin = io::stdin();
    let mut cells: BTreeMap<Key, Expr> = BTreeMap::new();
    let mut raw: Vec<(Key, String)> = Vec::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let eq = match line.find('=') {
            Some(p) => p,
            None => continue,
        };
        let name = line[..eq].trim();
        let nb = name.as_bytes();
        if nb.is_empty() {
            continue;
        }
        let key: Key = (nb[0], name[1..].trim().parse().unwrap_or(0));
        raw.push((key, line[eq + 1..].to_string()));
    }
    for (k, f) in raw {
        let mut p = Parser { t: tokenize(&f), p: 0 };
        let e = p.expr();
        cells.insert(k, e);
    }

    let keys: Vec<Key> = cells.keys().cloned().collect();
    let index: HashMap<Key, usize> = keys.iter().enumerate().map(|(i, k)| (*k, i)).collect();
    let n = keys.len();
    let mut deps: Vec<Vec<usize>> = vec![Vec::new(); n];
    for (i, k) in keys.iter().enumerate() {
        let mut r = Vec::new();
        refs(&cells[k], &cells, &mut r);
        let mut v: Vec<usize> = r.iter().filter_map(|x| index.get(x).copied()).collect();
        v.sort();
        v.dedup();
        deps[i] = v;
    }

    // cyclic: a cell that reaches itself through dependencies
    let mut bad = vec![false; n];
    for i in 0..n {
        let mut seen = vec![false; n];
        let mut stack: Vec<usize> = deps[i].clone();
        let mut found = false;
        while let Some(x) = stack.pop() {
            if x == i {
                found = true;
                break;
            }
            if seen[x] {
                continue;
            }
            seen[x] = true;
            stack.extend(deps[x].iter().cloned());
        }
        bad[i] = found;
    }
    // every cell depending on a bad cell is bad too
    loop {
        let mut changed = false;
        for i in 0..n {
            if !bad[i] && deps[i].iter().any(|&j| bad[j]) {
                bad[i] = true;
                changed = true;
            }
        }
        if !changed {
            break;
        }
    }

    let mut sheet = Sheet { cells: cells.clone(), memo: HashMap::new() };
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for (i, k) in keys.iter().enumerate() {
        let text = if bad[i] {
            "#CYCLE".to_string()
        } else {
            match sheet.cell_val(*k) {
                Some(v) => v.to_string(),
                None => "#DIV".to_string(),
            }
        };
        writeln!(out, "{}{} {}", k.0 as char, k.1, text).unwrap();
    }
}
