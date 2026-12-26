use std::cmp::Ordering;
use std::collections::HashMap;
use std::io::{self, BufRead, Write};

const BASE: u64 = 1_000_000_000;

// Arbitrary-size signed integer: magnitude in base 1e9, little-endian limbs,
// no high zero limbs; zero is an empty magnitude and is never negative.
#[derive(Clone, Debug)]
struct Big {
    neg: bool,
    mag: Vec<u32>,
}

fn trim(v: &mut Vec<u32>) {
    while let Some(&0) = v.last() {
        v.pop();
    }
}

fn mk(neg: bool, mut mag: Vec<u32>) -> Big {
    trim(&mut mag);
    let neg = neg && !mag.is_empty();
    Big { neg, mag }
}

fn from_digits(s: &str) -> Big {
    let mut mag = Vec::new();
    let mut end = s.len();
    while end > 0 {
        let start = end.saturating_sub(9);
        mag.push(s[start..end].parse::<u32>().unwrap());
        end = start;
    }
    mk(false, mag)
}

fn to_text(b: &Big) -> String {
    if b.mag.is_empty() {
        return "0".to_string();
    }
    let mut s = String::new();
    if b.neg {
        s.push('-');
    }
    let n = b.mag.len();
    s.push_str(&b.mag[n - 1].to_string());
    for i in (0..n - 1).rev() {
        s.push_str(&format!("{:09}", b.mag[i]));
    }
    s
}

fn cmp_mag(a: &[u32], b: &[u32]) -> Ordering {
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

fn add_mag(a: &[u32], b: &[u32]) -> Vec<u32> {
    let n = a.len().max(b.len());
    let mut res = Vec::with_capacity(n + 1);
    let mut carry = 0u64;
    for i in 0..n {
        let s = carry + *a.get(i).unwrap_or(&0) as u64 + *b.get(i).unwrap_or(&0) as u64;
        res.push((s % BASE) as u32);
        carry = s / BASE;
    }
    if carry > 0 {
        res.push(carry as u32);
    }
    trim(&mut res);
    res
}

// requires a >= b in magnitude
fn sub_mag(a: &[u32], b: &[u32]) -> Vec<u32> {
    let mut res = Vec::with_capacity(a.len());
    let mut borrow = 0i64;
    for i in 0..a.len() {
        let mut d = a[i] as i64 - *b.get(i).unwrap_or(&0) as i64 - borrow;
        if d < 0 {
            d += BASE as i64;
            borrow = 1;
        } else {
            borrow = 0;
        }
        res.push(d as u32);
    }
    trim(&mut res);
    res
}

fn mul_mag(a: &[u32], b: &[u32]) -> Vec<u32> {
    if a.is_empty() || b.is_empty() {
        return Vec::new();
    }
    let mut res = vec![0u64; a.len() + b.len() + 1];
    for i in 0..a.len() {
        let mut carry = 0u64;
        for j in 0..b.len() {
            let cur = res[i + j] + a[i] as u64 * b[j] as u64 + carry;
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
    let mut out: Vec<u32> = res.iter().map(|&x| x as u32).collect();
    trim(&mut out);
    out
}

fn mul_small(a: &[u32], k: u64) -> Vec<u32> {
    let mut res = Vec::with_capacity(a.len() + 2);
    let mut carry = 0u64;
    for &x in a {
        let cur = x as u64 * k + carry;
        res.push((cur % BASE) as u32);
        carry = cur / BASE;
    }
    while carry > 0 {
        res.push((carry % BASE) as u32);
        carry /= BASE;
    }
    trim(&mut res);
    res
}

// magnitude division; b must be nonzero
fn divmod_mag(a: &[u32], b: &[u32]) -> (Vec<u32>, Vec<u32>) {
    if cmp_mag(a, b) == Ordering::Less {
        return (Vec::new(), a.to_vec());
    }
    let mut q = vec![0u32; a.len()];
    let mut r: Vec<u32> = Vec::new();
    for i in (0..a.len()).rev() {
        r.insert(0, a[i]);
        trim(&mut r);
        // largest d in [0, BASE) with b*d <= r
        let mut lo = 0u64;
        let mut hi = BASE - 1;
        while lo < hi {
            let mid = (lo + hi + 1) / 2;
            let t = mul_small(b, mid);
            if cmp_mag(&t, &r) != Ordering::Greater {
                lo = mid;
            } else {
                hi = mid - 1;
            }
        }
        q[i] = lo as u32;
        if lo > 0 {
            let t = mul_small(b, lo);
            r = sub_mag(&r, &t);
        }
    }
    trim(&mut q);
    trim(&mut r);
    (q, r)
}

fn neg(a: &Big) -> Big {
    mk(!a.neg, a.mag.clone())
}

fn add(a: &Big, b: &Big) -> Big {
    if a.neg == b.neg {
        mk(a.neg, add_mag(&a.mag, &b.mag))
    } else {
        match cmp_mag(&a.mag, &b.mag) {
            Ordering::Less => mk(b.neg, sub_mag(&b.mag, &a.mag)),
            _ => mk(a.neg, sub_mag(&a.mag, &b.mag)),
        }
    }
}

fn mul(a: &Big, b: &Big) -> Big {
    mk(a.neg != b.neg, mul_mag(&a.mag, &b.mag))
}

// truncating division
fn div(a: &Big, b: &Big) -> Big {
    let (q, _) = divmod_mag(&a.mag, &b.mag);
    mk(a.neg != b.neg, q)
}

// remainder with the sign of the left side
fn rem(a: &Big, b: &Big) -> Big {
    let (_, r) = divmod_mag(&a.mag, &b.mag);
    mk(a.neg, r)
}

fn is_zero(a: &Big) -> bool {
    a.mag.is_empty()
}

fn pow(base: &Big, exp: &Big) -> Big {
    // exp is nonnegative here
    let mut e: u64 = 0;
    for &limb in exp.mag.iter().rev() {
        e = e.saturating_mul(BASE).saturating_add(limb as u64);
    }
    let mut result = mk(false, vec![1]);
    let mut b = base.clone();
    while e > 0 {
        if e & 1 == 1 {
            result = mul(&result, &b);
        }
        e >>= 1;
        if e > 0 {
            b = mul(&b, &b);
        }
    }
    result
}

#[derive(Clone, Debug)]
enum Tok {
    Num(String),
    Name(String),
    Sym(char),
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
            out.push(Tok::Num(s[st..i].to_string()));
        } else if c.is_ascii_alphabetic() {
            let st = i;
            while i < b.len() && (b[i].is_ascii_alphanumeric() || b[i] == b'_') {
                i += 1;
            }
            out.push(Tok::Name(s[st..i].to_string()));
        } else {
            out.push(Tok::Sym(c as char));
            i += 1;
        }
    }
    out
}

#[derive(Debug)]
enum Expr {
    Num(Big),
    Var(String),
    Neg(Box<Expr>),
    Bin(char, Box<Expr>, Box<Expr>),
    Pow(Box<Expr>, Box<Expr>),
    Call(String, Vec<Expr>),
}

struct Parser {
    t: Vec<Tok>,
    p: usize,
}

impl Parser {
    fn peek_sym(&self) -> Option<char> {
        match self.t.get(self.p) {
            Some(Tok::Sym(c)) => Some(*c),
            _ => None,
        }
    }

    fn expr(&mut self) -> Expr {
        let mut l = self.term();
        while let Some(c) = self.peek_sym() {
            if c == '+' || c == '-' {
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
        while let Some(c) = self.peek_sym() {
            if c == '*' || c == '/' || c == '%' {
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
        if self.peek_sym() == Some('-') {
            self.p += 1;
            return Expr::Neg(Box::new(self.unary()));
        }
        self.power()
    }

    // right associative; the right side may start with a minus
    fn power(&mut self) -> Expr {
        let base = self.primary();
        if self.peek_sym() == Some('^') {
            self.p += 1;
            let rhs = self.power_rhs();
            return Expr::Pow(Box::new(base), Box::new(rhs));
        }
        base
    }

    fn power_rhs(&mut self) -> Expr {
        if self.peek_sym() == Some('-') {
            self.p += 1;
            return Expr::Neg(Box::new(self.power_rhs()));
        }
        self.power()
    }

    fn primary(&mut self) -> Expr {
        let t = self.t.get(self.p).cloned();
        self.p += 1;
        match t {
            Some(Tok::Num(s)) => Expr::Num(from_digits(&s)),
            Some(Tok::Name(name)) => {
                if self.peek_sym() == Some('(') {
                    self.p += 1;
                    let mut args = Vec::new();
                    if self.peek_sym() != Some(')') {
                        loop {
                            args.push(self.expr());
                            if self.peek_sym() == Some(',') {
                                self.p += 1;
                            } else {
                                break;
                            }
                        }
                    }
                    if self.peek_sym() == Some(')') {
                        self.p += 1;
                    }
                    Expr::Call(name, args)
                } else {
                    Expr::Var(name)
                }
            }
            Some(Tok::Sym('(')) => {
                let e = self.expr();
                if self.peek_sym() == Some(')') {
                    self.p += 1;
                }
                e
            }
            _ => Expr::Num(from_digits("0")),
        }
    }
}

struct Func {
    params: Vec<String>,
    body: Expr,
}

struct Env {
    vars: HashMap<String, Big>,
    funcs: HashMap<String, Func>,
}

fn eval(e: &Expr, scope: &HashMap<String, Big>, env: &Env) -> Result<Big, String> {
    match e {
        Expr::Num(b) => Ok(b.clone()),
        Expr::Var(name) => {
            if let Some(v) = scope.get(name) {
                Ok(v.clone())
            } else if let Some(v) = env.vars.get(name) {
                Ok(v.clone())
            } else {
                Err(format!("error: no variable {}", name))
            }
        }
        Expr::Neg(x) => Ok(neg(&eval(x, scope, env)?)),
        Expr::Bin(op, l, r) => {
            let a = eval(l, scope, env)?;
            let b = eval(r, scope, env)?;
            match op {
                '+' => Ok(add(&a, &b)),
                '-' => Ok(add(&a, &neg(&b))),
                '*' => Ok(mul(&a, &b)),
                '/' => {
                    if is_zero(&b) {
                        Err("error: division by zero".to_string())
                    } else {
                        Ok(div(&a, &b))
                    }
                }
                _ => {
                    if is_zero(&b) {
                        Err("error: division by zero".to_string())
                    } else {
                        Ok(rem(&a, &b))
                    }
                }
            }
        }
        Expr::Pow(l, r) => {
            let a = eval(l, scope, env)?;
            let b = eval(r, scope, env)?;
            if b.neg {
                return Err("error: negative power".to_string());
            }
            Ok(pow(&a, &b))
        }
        Expr::Call(name, args) => {
            let mut vals = Vec::new();
            for a in args {
                vals.push(eval(a, scope, env)?);
            }
            let f = match env.funcs.get(name) {
                Some(f) => f,
                None => return Err(format!("error: no function {}", name)),
            };
            if f.params.len() != vals.len() {
                return Err(format!("error: {} takes {}", name, f.params.len()));
            }
            let mut inner: HashMap<String, Big> = HashMap::new();
            for (p, v) in f.params.iter().zip(vals.into_iter()) {
                inner.insert(p.clone(), v);
            }
            eval(&f.body, &inner, env)
        }
    }
}

fn parse_expr(s: &str) -> Expr {
    let mut p = Parser { t: tokenize(s), p: 0 };
    p.expr()
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    let mut env = Env {
        vars: HashMap::new(),
        funcs: HashMap::new(),
    };
    let empty: HashMap<String, Big> = HashMap::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        if let Some(rest) = line.strip_prefix("def ") {
            let open = rest.find('(').unwrap();
            let close = rest.find(')').unwrap();
            let name = rest[..open].trim().to_string();
            let params: Vec<String> = rest[open + 1..close]
                .split(',')
                .map(|p| p.trim().to_string())
                .filter(|p| !p.is_empty())
                .collect();
            let after = &rest[close + 1..];
            let eq = after.find('=').unwrap();
            let body = parse_expr(&after[eq + 1..]);
            env.funcs.insert(name, Func { params, body });
        } else if let Some(eq) = line.find('=') {
            let name = line[..eq].trim().to_string();
            match eval(&parse_expr(&line[eq + 1..]), &empty, &env) {
                Ok(v) => {
                    env.vars.insert(name, v);
                }
                Err(e) => {
                    writeln!(out, "{}", e).unwrap();
                }
            }
        } else {
            match eval(&parse_expr(line), &empty, &env) {
                Ok(v) => writeln!(out, "{}", to_text(&v)).unwrap(),
                Err(e) => writeln!(out, "{}", e).unwrap(),
            }
        }
    }
}
