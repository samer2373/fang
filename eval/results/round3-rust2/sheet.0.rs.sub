use std::collections::{BTreeMap, BTreeSet};
use std::io::{self, BufRead, Write};

type Cell = (u8, u64); // (letter, row)

#[derive(Clone, Copy, PartialEq, Debug)]
enum Val {
    Num(i128),
    Div,
    Cyc,
}

#[derive(Clone, Debug)]
enum Tok {
    Num(i128),
    Cell(Cell),
    Func(String),
    Op(char),
}

#[derive(Clone, Debug)]
enum Expr {
    Num(i128),
    Ref(Cell),
    Range(Cell, Cell),
    Neg(Box<Expr>),
    Bin(char, Box<Expr>, Box<Expr>),
    Func(String, Vec<Expr>),
}

fn lex(s: &str) -> Vec<Tok> {
    let b = s.as_bytes();
    let mut toks = Vec::new();
    let mut p = 0usize;
    while p < b.len() {
        let c = b[p];
        if c == b' ' || c == b'\t' || c == b'\r' {
            p += 1;
        } else if c.is_ascii_digit() {
            let st = p;
            while p < b.len() && b[p].is_ascii_digit() {
                p += 1;
            }
            toks.push(Tok::Num(s[st..p].parse().unwrap()));
        } else if c.is_ascii_uppercase() {
            let st = p;
            while p < b.len() && b[p].is_ascii_uppercase() {
                p += 1;
            }
            let word = &s[st..p];
            if word.len() == 1 && p < b.len() && b[p].is_ascii_digit() {
                let ds = p;
                while p < b.len() && b[p].is_ascii_digit() {
                    p += 1;
                }
                let row: u64 = s[ds..p].parse().unwrap();
                toks.push(Tok::Cell((c, row)));
            } else {
                toks.push(Tok::Func(word.to_string()));
            }
        } else {
            toks.push(Tok::Op(c as char));
            p += 1;
        }
    }
    toks
}

struct Parser {
    t: Vec<Tok>,
    i: usize,
}

impl Parser {
    fn peek_op(&self) -> Option<char> {
        match self.t.get(self.i) {
            Some(Tok::Op(c)) => Some(*c),
            _ => None,
        }
    }

    fn expr(&mut self) -> Expr {
        let mut l = self.term();
        loop {
            match self.peek_op() {
                Some(c @ ('+' | '-')) => {
                    self.i += 1;
                    let r = self.term();
                    l = Expr::Bin(c, Box::new(l), Box::new(r));
                }
                _ => break,
            }
        }
        l
    }

    fn term(&mut self) -> Expr {
        let mut l = self.unary();
        loop {
            match self.peek_op() {
                Some(c @ ('*' | '/')) => {
                    self.i += 1;
                    let r = self.unary();
                    l = Expr::Bin(c, Box::new(l), Box::new(r));
                }
                _ => break,
            }
        }
        l
    }

    fn unary(&mut self) -> Expr {
        match self.peek_op() {
            Some('-') => {
                self.i += 1;
                Expr::Neg(Box::new(self.unary()))
            }
            Some('+') => {
                self.i += 1;
                self.unary()
            }
            _ => self.primary(),
        }
    }

    fn primary(&mut self) -> Expr {
        let tok = self.t.get(self.i).cloned();
        match tok {
            Some(Tok::Num(n)) => {
                self.i += 1;
                Expr::Num(n)
            }
            Some(Tok::Cell(c)) => {
                self.i += 1;
                Expr::Ref(c)
            }
            Some(Tok::Func(name)) => {
                self.i += 2; // name and '('
                let mut args = Vec::new();
                loop {
                    let a = self.t.get(self.i).cloned();
                    let b = self.t.get(self.i + 1).cloned();
                    if let (Some(Tok::Cell(x)), Some(Tok::Op(':'))) = (a, b) {
                        if let Some(Tok::Cell(y)) = self.t.get(self.i + 2).cloned() {
                            args.push(Expr::Range(x, y));
                            self.i += 3;
                        } else {
                            args.push(self.expr());
                        }
                    } else {
                        args.push(self.expr());
                    }
                    match self.peek_op() {
                        Some(',') => self.i += 1,
                        Some(')') => {
                            self.i += 1;
                            break;
                        }
                        _ => break,
                    }
                }
                Expr::Func(name, args)
            }
            Some(Tok::Op('(')) => {
                self.i += 1;
                let e = self.expr();
                if self.peek_op() == Some(')') {
                    self.i += 1;
                }
                e
            }
            _ => {
                self.i += 1;
                Expr::Num(0)
            }
        }
    }
}

fn rect(a: Cell, b: Cell) -> Vec<Cell> {
    let c1 = a.0.min(b.0);
    let c2 = a.0.max(b.0);
    let r1 = a.1.min(b.1);
    let r2 = a.1.max(b.1);
    let mut v = Vec::new();
    for col in c1..=c2 {
        for row in r1..=r2 {
            v.push((col, row));
        }
    }
    v
}

fn collect_deps(e: &Expr, out: &mut Vec<Cell>) {
    match e {
        Expr::Num(_) => {}
        Expr::Ref(c) => out.push(*c),
        Expr::Range(a, b) => out.extend(rect(*a, *b)),
        Expr::Neg(x) => collect_deps(x, out),
        Expr::Bin(_, a, b) => {
            collect_deps(a, out);
            collect_deps(b, out);
        }
        Expr::Func(_, args) => {
            for a in args {
                collect_deps(a, out);
            }
        }
    }
}

fn floor_div(a: i128, b: i128) -> i128 {
    let q = a / b;
    if a % b != 0 && ((a < 0) != (b < 0)) {
        q - 1
    } else {
        q
    }
}

struct Ctx {
    defs: BTreeMap<Cell, Expr>,
    marked: BTreeSet<Cell>,
    memo: BTreeMap<Cell, Val>,
}

impl Ctx {
    fn cell_value(&mut self, c: Cell) -> Val {
        if !self.defs.contains_key(&c) {
            return Val::Num(0);
        }
        if self.marked.contains(&c) {
            return Val::Cyc;
        }
        if let Some(v) = self.memo.get(&c) {
            return *v;
        }
        let e = self.defs[&c].clone();
        let v = self.eval(&e);
        self.memo.insert(c, v);
        v
    }

    fn eval(&mut self, e: &Expr) -> Val {
        match e {
            Expr::Num(n) => Val::Num(*n),
            Expr::Ref(c) => self.cell_value(*c),
            Expr::Range(_, _) => Val::Num(0),
            Expr::Neg(x) => match self.eval(x) {
                Val::Num(v) => Val::Num(-v),
                other => other,
            },
            Expr::Bin(op, a, b) => {
                let va = self.eval(a);
                let vb = self.eval(b);
                match (va, vb) {
                    (Val::Num(x), Val::Num(y)) => match op {
                        '+' => Val::Num(x + y),
                        '-' => Val::Num(x - y),
                        '*' => Val::Num(x * y),
                        _ => {
                            if y == 0 {
                                Val::Div
                            } else {
                                Val::Num(floor_div(x, y))
                            }
                        }
                    },
                    (Val::Cyc, _) | (_, Val::Cyc) => Val::Cyc,
                    _ => Val::Div,
                }
            }
            Expr::Func(name, args) => {
                if name == "SUM" {
                    let mut total: i128 = 0;
                    for a in args {
                        match a {
                            Expr::Range(x, y) => {
                                for c in rect(*x, *y) {
                                    match self.cell_value(c) {
                                        Val::Num(v) => total += v,
                                        other => return other,
                                    }
                                }
                            }
                            _ => match self.eval(a) {
                                Val::Num(v) => total += v,
                                other => return other,
                            },
                        }
                    }
                    Val::Num(total)
                } else {
                    // MAX
                    let mut best: Option<i128> = None;
                    for a in args {
                        let vals: Vec<Val> = match a {
                            Expr::Range(x, y) => rect(*x, *y).into_iter().map(|c| self.cell_value(c)).collect(),
                            _ => vec![self.eval(a)],
                        };
                        for v in vals {
                            match v {
                                Val::Num(n) => best = Some(best.map_or(n, |b| b.max(n))),
                                other => return other,
                            }
                        }
                    }
                    Val::Num(best.unwrap_or(0))
                }
            }
        }
    }
}

fn fmt_cell(c: Cell) -> String {
    format!("{}{}", c.0 as char, c.1)
}

fn parse_cell(s: &str) -> Option<Cell> {
    let b = s.as_bytes();
    if b.len() < 2 || !b[0].is_ascii_uppercase() {
        return None;
    }
    let row: u64 = s[1..].parse().ok()?;
    Some((b[0], row))
}

fn main() {
    let stdin = io::stdin();
    let mut defs: BTreeMap<Cell, Expr> = BTreeMap::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let (lhs, rhs) = match line.split_once('=') {
            Some(p) => p,
            None => continue,
        };
        let cell = match parse_cell(lhs.trim()) {
            Some(c) => c,
            None => continue,
        };
        let toks = lex(rhs);
        let mut p = Parser { t: toks, i: 0 };
        let e = p.expr();
        defs.insert(cell, e);
    }

    // Dependency lists for defined cells.
    let mut deps: BTreeMap<Cell, Vec<Cell>> = BTreeMap::new();
    for (c, e) in &defs {
        let mut d = Vec::new();
        collect_deps(e, &mut d);
        deps.insert(*c, d);
    }

    // Reachability through defined cells.
    let reach = |start: Cell| -> BTreeSet<Cell> {
        let mut seen = BTreeSet::new();
        let mut stack: Vec<Cell> = deps.get(&start).cloned().unwrap_or_default();
        while let Some(c) = stack.pop() {
            if !seen.insert(c) {
                continue;
            }
            if let Some(ds) = deps.get(&c) {
                stack.extend(ds.iter().cloned());
            }
        }
        seen
    };

    let cells: Vec<Cell> = defs.keys().cloned().collect();
    let reaches: BTreeMap<Cell, BTreeSet<Cell>> = cells.iter().map(|&c| (c, reach(c))).collect();
    let on_cycle: BTreeSet<Cell> = cells
        .iter()
        .filter(|c| reaches[c].contains(c))
        .cloned()
        .collect();
    let marked: BTreeSet<Cell> = cells
        .iter()
        .filter(|c| reaches[c].iter().any(|j| on_cycle.contains(j)))
        .cloned()
        .collect();

    let mut ctx = Ctx {
        defs,
        marked,
        memo: BTreeMap::new(),
    };
    let mut out = String::new();
    for c in &cells {
        let v = ctx.cell_value(*c);
        let s = match v {
            Val::Num(n) => n.to_string(),
            Val::Div => "#DIV".to_string(),
            Val::Cyc => "#CYCLE".to_string(),
        };
        out.push_str(&format!("{} {}\n", fmt_cell(*c), s));
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
