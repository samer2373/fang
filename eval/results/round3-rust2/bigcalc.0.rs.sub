use std::cmp::Ordering;
use std::collections::HashMap;
use std::io::{self, BufRead, Write};

const BASE: u64 = 1_000_000_000;

// Arbitrary-precision signed integer: little-endian limbs in base 1e9.
#[derive(Clone, Debug)]
struct Big {
    neg: bool,
    mag: Vec<u64>,
}

fn trim(v: &mut Vec<u64>) {
    while let Some(&0) = v.last() {
        v.pop();
    }
}

fn cmp_mag(a: &[u64], b: &[u64]) -> Ordering {
    if a.len() != b.len() {
        return a.len().cmp(&b.len());
    }
    for i in (0..a.len()).rev() {
        if a[i] != b[i] {
            return a[i].cmp(&b[i]);
        }
    }
    Ordering::Equal
}

fn add_mag(a: &[u64], b: &[u64]) -> Vec<u64> {
    let mut r = Vec::with_capacity(a.len().max(b.len()) + 1);
    let mut carry = 0u64;
    for i in 0..a.len().max(b.len()) {
        let x = if i < a.len() { a[i] } else { 0 };
        let y = if i < b.len() { b[i] } else { 0 };
        let s = x + y + carry;
        r.push(s % BASE);
        carry = s / BASE;
    }
    if carry > 0 {
        r.push(carry);
    }
    trim(&mut r);
    r
}

// requires a >= b
fn sub_mag(a: &[u64], b: &[u64]) -> Vec<u64> {
    let mut r = Vec::with_capacity(a.len());
    let mut borrow = 0i64;
    for i in 0..a.len() {
        let y = if i < b.len() { b[i] as i64 } else { 0 };
        let mut d = a[i] as i64 - y - borrow;
        if d < 0 {
            d += BASE as i64;
            borrow = 1;
        } else {
            borrow = 0;
        }
        r.push(d as u64);
    }
    trim(&mut r);
    r
}

fn mul_mag(a: &[u64], b: &[u64]) -> Vec<u64> {
    if a.is_empty() || b.is_empty() {
        return Vec::new();
    }
    let mut res = vec![0u64; a.len() + b.len() + 1];
    for (i, &x) in a.iter().enumerate() {
        let mut carry = 0u64;
        for (j, &y) in b.iter().enumerate() {
            let cur = res[i + j] + x * y + carry;
            res[i + j] = cur % BASE;
            carry = cur / BASE;
        }
        let mut k = i + b.len();
        while carry > 0 {
            let cur = res[k] + carry;
            res[k] = cur % BASE;
            carry = cur / BASE;
            k += 1;
        }
    }
    trim(&mut res);
    res
}

fn mul_small(a: &[u64], k: u64) -> Vec<u64> {
    let mut r = Vec::with_capacity(a.len() + 1);
    let mut carry = 0u64;
    for &x in a {
        let cur = x * k + carry;
        r.push(cur % BASE);
        carry = cur / BASE;
    }
    while carry > 0 {
        r.push(carry % BASE);
        carry /= BASE;
    }
    trim(&mut r);
    r
}

fn divmod_mag(a: &[u64], b: &[u64]) -> (Vec<u64>, Vec<u64>) {
    let mut q = vec![0u64; a.len()];
    let mut r: Vec<u64> = Vec::new();
    for i in (0..a.len()).rev() {
        r.insert(0, a[i]);
        trim(&mut r);
        let (mut lo, mut hi) = (0u64, BASE - 1);
        while lo < hi {
            let mid = (lo + hi + 1) / 2;
            let t = mul_small(b, mid);
            if cmp_mag(&t, &r) != Ordering::Greater {
                lo = mid;
            } else {
                hi = mid - 1;
            }
        }
        if lo > 0 {
            let t = mul_small(b, lo);
            r = sub_mag(&r, &t);
        }
        q[i] = lo;
    }
    trim(&mut q);
    (q, r)
}

impl Big {
    fn zero() -> Big {
        Big { neg: false, mag: Vec::new() }
    }

    fn from_u64(v: u64) -> Big {
        let mut mag = Vec::new();
        let mut x = v;
        while x > 0 {
            mag.push(x % BASE);
            x /= BASE;
        }
        Big { neg: false, mag }
    }

    fn from_digits(s: &str) -> Big {
        let mut limbs = Vec::new();
        let mut end = s.len();
        while end > 0 {
            let start = end.saturating_sub(9);
            limbs.push(s[start..end].parse::<u64>().unwrap());
            end = start;
        }
        trim(&mut limbs);
        Big { neg: false, mag: limbs }
    }

    fn is_zero(&self) -> bool {
        self.mag.is_empty()
    }

    fn normalized(mut self) -> Big {
        if self.mag.is_empty() {
            self.neg = false;
        }
        self
    }

    fn negate(&self) -> Big {
        Big { neg: !self.neg, mag: self.mag.clone() }.normalized()
    }

    fn add(&self, o: &Big) -> Big {
        if self.neg == o.neg {
            return Big { neg: self.neg, mag: add_mag(&self.mag, &o.mag) }.normalized();
        }
        match cmp_mag(&self.mag, &o.mag) {
            Ordering::Equal => Big::zero(),
            Ordering::Greater => Big { neg: self.neg, mag: sub_mag(&self.mag, &o.mag) }.normalized(),
            Ordering::Less => Big { neg: o.neg, mag: sub_mag(&o.mag, &self.mag) }.normalized(),
        }
    }

    fn sub(&self, o: &Big) -> Big {
        self.add(&o.negate())
    }

    fn mul(&self, o: &Big) -> Big {
        Big { neg: self.neg != o.neg, mag: mul_mag(&self.mag, &o.mag) }.normalized()
    }

    // truncating division; caller guarantees o is nonzero
    fn div(&self, o: &Big) -> Big {
        let (q, _) = divmod_mag(&self.mag, &o.mag);
        Big { neg: self.neg != o.neg, mag: q }.normalized()
    }

    // remainder with the sign of self; caller guarantees o is nonzero
    fn rem(&self, o: &Big) -> Big {
        let (_, r) = divmod_mag(&self.mag, &o.mag);
        Big { neg: self.neg, mag: r }.normalized()
    }

    fn to_u64_saturating(&self) -> u64 {
        let mut v: u64 = 0;
        for &limb in self.mag.iter().rev() {
            v = v.saturating_mul(BASE).saturating_add(limb);
        }
        v
    }

    fn pow(&self, mut e: u64) -> Big {
        let mut result = Big::from_u64(1);
        let mut base = self.clone();
        while e > 0 {
            if e & 1 == 1 {
                result = result.mul(&base);
            }
            e >>= 1;
            if e > 0 {
                base = base.mul(&base);
            }
        }
        result
    }

    fn to_string_big(&self) -> String {
        if self.mag.is_empty() {
            return "0".to_string();
        }
        let mut s = String::new();
        if self.neg {
            s.push('-');
        }
        s.push_str(&self.mag.last().unwrap().to_string());
        for limb in self.mag.iter().rev().skip(1) {
            s.push_str(&format!("{:09}", limb));
        }
        s
    }
}

// ---------- tokens and parsing ----------

#[derive(Clone, Debug, PartialEq)]
enum Tok {
    Num(String),
    Name(String),
    Op(char),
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
            toks.push(Tok::Num(s[st..p].to_string()));
        } else if c.is_ascii_lowercase() {
            let st = p;
            while p < b.len() && b[p].is_ascii_lowercase() {
                p += 1;
            }
            toks.push(Tok::Name(s[st..p].to_string()));
        } else {
            toks.push(Tok::Op(c as char));
            p += 1;
        }
    }
    toks
}

#[derive(Debug, Clone)]
enum E {
    Num(Big),
    Var(String),
    Neg(Box<E>),
    Bin(char, Box<E>, Box<E>),
    Call(String, Vec<E>),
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

    fn expr(&mut self) -> E {
        let mut l = self.term();
        while let Some(c) = self.peek_op() {
            if c != '+' && c != '-' {
                break;
            }
            self.i += 1;
            let r = self.term();
            l = E::Bin(c, Box::new(l), Box::new(r));
        }
        l
    }

    fn term(&mut self) -> E {
        let mut l = self.unary();
        while let Some(c) = self.peek_op() {
            if c != '*' && c != '/' && c != '%' {
                break;
            }
            self.i += 1;
            let r = self.unary();
            l = E::Bin(c, Box::new(l), Box::new(r));
        }
        l
    }

    fn unary(&mut self) -> E {
        if self.peek_op() == Some('-') {
            self.i += 1;
            return E::Neg(Box::new(self.unary()));
        }
        self.power()
    }

    fn power(&mut self) -> E {
        let base = self.atom();
        if self.peek_op() == Some('^') {
            self.i += 1;
            let rhs = self.pow_operand();
            return E::Bin('^', Box::new(base), Box::new(rhs));
        }
        base
    }

    fn pow_operand(&mut self) -> E {
        if self.peek_op() == Some('-') {
            self.i += 1;
            return E::Neg(Box::new(self.pow_operand()));
        }
        self.power()
    }

    fn atom(&mut self) -> E {
        let tok = self.t.get(self.i).cloned();
        self.i += 1;
        match tok {
            Some(Tok::Num(s)) => E::Num(Big::from_digits(&s)),
            Some(Tok::Name(n)) => {
                if self.peek_op() == Some('(') {
                    self.i += 1;
                    let mut args = Vec::new();
                    if self.peek_op() == Some(')') {
                        self.i += 1;
                    } else {
                        loop {
                            args.push(self.expr());
                            match self.peek_op() {
                                Some(',') => self.i += 1,
                                _ => {
                                    self.i += 1; // ')'
                                    break;
                                }
                            }
                        }
                    }
                    E::Call(n, args)
                } else {
                    E::Var(n)
                }
            }
            Some(Tok::Op('(')) => {
                let e = self.expr();
                self.i += 1; // ')'
                e
            }
            _ => E::Num(Big::zero()),
        }
    }
}

fn parse_expr(s: &str) -> E {
    let mut p = Parser { t: lex(s), i: 0 };
    p.expr()
}

// ---------- evaluation ----------

struct Interp {
    vars: HashMap<String, Big>,
    funcs: HashMap<String, (Vec<String>, String)>,
    active: Vec<String>,
}

impl Interp {
    fn eval(&mut self, e: &E, env: &[(String, Big)]) -> Result<Big, String> {
        match e {
            E::Num(b) => Ok(b.clone()),
            E::Var(n) => {
                if let Some((_, v)) = env.iter().find(|(k, _)| k == n) {
                    return Ok(v.clone());
                }
                match self.vars.get(n) {
                    Some(v) => Ok(v.clone()),
                    None => Err(format!("error: no variable {}", n)),
                }
            }
            E::Neg(x) => Ok(self.eval(x, env)?.negate()),
            E::Bin(op, a, b) => {
                let va = self.eval(a, env)?;
                let vb = self.eval(b, env)?;
                match op {
                    '+' => Ok(va.add(&vb)),
                    '-' => Ok(va.sub(&vb)),
                    '*' => Ok(va.mul(&vb)),
                    '/' | '%' => {
                        if vb.is_zero() {
                            return Err("error: division by zero".to_string());
                        }
                        if *op == '/' {
                            Ok(va.div(&vb))
                        } else {
                            Ok(va.rem(&vb))
                        }
                    }
                    _ => {
                        // '^'
                        if vb.neg && !vb.is_zero() {
                            return Err("error: negative power".to_string());
                        }
                        Ok(va.pow(vb.to_u64_saturating()))
                    }
                }
            }
            E::Call(name, args) => {
                let mut vals = Vec::new();
                for a in args {
                    vals.push(self.eval(a, env)?);
                }
                let f = match self.funcs.get(name).cloned() {
                    Some(f) if !self.active.contains(name) => f,
                    _ => return Err(format!("error: no function {}", name)),
                };
                let (params, body) = f;
                if params.len() != vals.len() {
                    return Err(format!("error: {} takes {}", name, params.len()));
                }
                let new_env: Vec<(String, Big)> = params.into_iter().zip(vals).collect();
                let tree = parse_expr(&body);
                self.active.push(name.clone());
                let r = self.eval(&tree, &new_env);
                self.active.pop();
                r
            }
        }
    }
}

fn is_lower_name(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|c| c.is_ascii_lowercase())
}

fn main() {
    let stdin = io::stdin();
    let mut it = Interp {
        vars: HashMap::new(),
        funcs: HashMap::new(),
        active: Vec::new(),
    };
    let mut out = String::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        if let Some(rest) = line.strip_prefix("def ") {
            if let Some(open) = rest.find('(') {
                let name = rest[..open].trim().to_string();
                let close = rest.find(')').unwrap();
                let params: Vec<String> = rest[open + 1..close]
                    .split(',')
                    .map(|p| p.trim().to_string())
                    .filter(|p| !p.is_empty())
                    .collect();
                let after = &rest[close + 1..];
                let eq = after.find('=').unwrap();
                let body = after[eq + 1..].trim().to_string();
                it.funcs.insert(name, (params, body));
                continue;
            }
        }
        if let Some(eq) = line.find('=') {
            let lhs = line[..eq].trim();
            if is_lower_name(lhs) {
                match it.eval(&parse_expr(&line[eq + 1..]), &[]) {
                    Ok(v) => {
                        it.vars.insert(lhs.to_string(), v);
                    }
                    Err(e) => {
                        out.push_str(&e);
                        out.push('\n');
                    }
                }
                continue;
            }
        }
        match it.eval(&parse_expr(line), &[]) {
            Ok(v) => {
                out.push_str(&v.to_string_big());
                out.push('\n');
            }
            Err(e) => {
                out.push_str(&e);
                out.push('\n');
            }
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
