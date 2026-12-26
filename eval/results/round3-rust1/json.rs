use std::collections::BTreeMap;
use std::io::{self, Read, Write};

#[derive(Debug)]
enum V {
    Null,
    Bool(bool),
    Num(i128),
    Str(Vec<u8>),
    Arr(Vec<V>),
    Obj(BTreeMap<Vec<u8>, V>),
}

enum Step {
    Key(Vec<u8>),
    Idx(i64),
}

struct P<'a> {
    b: &'a [u8],
    i: usize,
}

impl<'a> P<'a> {
    fn ws(&mut self) {
        while self.i < self.b.len() && matches!(self.b[self.i], b' ' | b'\t' | b'\r' | b'\n') {
            self.i += 1;
        }
    }

    fn peek(&self) -> u8 {
        if self.i < self.b.len() { self.b[self.i] } else { 0 }
    }

    fn parse(&mut self) -> V {
        self.ws();
        let c = self.peek();
        match c {
            b'{' => {
                self.i += 1;
                let mut m = BTreeMap::new();
                self.ws();
                if self.peek() == b'}' {
                    self.i += 1;
                    return V::Obj(m);
                }
                loop {
                    self.ws();
                    let k = self.string();
                    self.ws();
                    // skip ':'
                    if self.peek() == b':' {
                        self.i += 1;
                    }
                    let v = self.parse();
                    m.insert(k, v);
                    self.ws();
                    let d = self.peek();
                    self.i += 1;
                    if d == b'}' || self.i > self.b.len() {
                        break;
                    }
                }
                V::Obj(m)
            }
            b'[' => {
                self.i += 1;
                let mut a = Vec::new();
                self.ws();
                if self.peek() == b']' {
                    self.i += 1;
                    return V::Arr(a);
                }
                loop {
                    let v = self.parse();
                    a.push(v);
                    self.ws();
                    let d = self.peek();
                    self.i += 1;
                    if d == b']' || self.i > self.b.len() {
                        break;
                    }
                }
                V::Arr(a)
            }
            b'"' => V::Str(self.string()),
            b't' => {
                self.i += 4;
                V::Bool(true)
            }
            b'f' => {
                self.i += 5;
                V::Bool(false)
            }
            b'n' => {
                self.i += 4;
                V::Null
            }
            _ => {
                // number
                let st = self.i;
                if self.peek() == b'-' {
                    self.i += 1;
                }
                while self.i < self.b.len() && self.b[self.i].is_ascii_digit() {
                    self.i += 1;
                }
                let s = std::str::from_utf8(&self.b[st..self.i]).unwrap_or("0");
                V::Num(s.parse::<i128>().unwrap_or(0))
            }
        }
    }

    // expects current char to be the opening quote
    fn string(&mut self) -> Vec<u8> {
        let mut out = Vec::new();
        if self.peek() == b'"' {
            self.i += 1;
        }
        while self.i < self.b.len() {
            let c = self.b[self.i];
            if c == b'"' {
                self.i += 1;
                break;
            }
            if c == b'\\' {
                self.i += 1;
                let e = self.peek();
                self.i += 1;
                match e {
                    b'n' => out.push(b'\n'),
                    b't' => out.push(b'\t'),
                    b'r' => out.push(b'\r'),
                    b'b' => out.push(8),
                    b'f' => out.push(12),
                    b'u' => {
                        let hex = std::str::from_utf8(&self.b[self.i..self.i + 4]).unwrap_or("0");
                        let code = u32::from_str_radix(hex, 16).unwrap_or(0xFFFD);
                        self.i += 4;
                        let ch = char::from_u32(code).unwrap_or('\u{FFFD}');
                        let mut buf = [0u8; 4];
                        out.extend_from_slice(ch.encode_utf8(&mut buf).as_bytes());
                    }
                    other => out.push(other),
                }
            } else {
                out.push(c);
                self.i += 1;
            }
        }
        out
    }
}

fn quote(s: &[u8], out: &mut Vec<u8>) {
    out.push(b'"');
    for &c in s {
        match c {
            b'"' => out.extend_from_slice(b"\\\""),
            b'\\' => out.extend_from_slice(b"\\\\"),
            b'\n' => out.extend_from_slice(b"\\n"),
            b'\t' => out.extend_from_slice(b"\\t"),
            _ => out.push(c),
        }
    }
    out.push(b'"');
}

fn enc(v: &V, out: &mut Vec<u8>) {
    match v {
        V::Null => out.extend_from_slice(b"null"),
        V::Bool(b) => out.extend_from_slice(if *b { b"true" } else { b"false" }),
        V::Num(n) => out.extend_from_slice(n.to_string().as_bytes()),
        V::Str(s) => quote(s, out),
        V::Arr(a) => {
            out.push(b'[');
            for (i, x) in a.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                enc(x, out);
            }
            out.push(b']');
        }
        V::Obj(m) => {
            out.push(b'{');
            for (i, (k, x)) in m.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                quote(k, out);
                out.push(b':');
                enc(x, out);
            }
            out.push(b'}');
        }
    }
}

fn parse_path(p: &str) -> Option<Vec<Step>> {
    let b = p.as_bytes();
    let mut steps = Vec::new();
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'.' {
            i += 1;
            let st = i;
            while i < b.len() && (b[i].is_ascii_alphabetic() || b[i] == b'_') {
                i += 1;
            }
            if st == i {
                return None;
            }
            steps.push(Step::Key(b[st..i].to_vec()));
        } else if b[i] == b'[' {
            i += 1;
            let st = i;
            while i < b.len() && b[i] != b']' {
                i += 1;
            }
            if i >= b.len() {
                return None;
            }
            let t = &p[st..i];
            i += 1;
            let n: i64 = t.parse().ok()?;
            steps.push(Step::Idx(n));
        } else {
            return None;
        }
    }
    Some(steps)
}

fn resolve<'a>(doc: &'a V, steps: &[Step]) -> Option<&'a V> {
    let mut cur = doc;
    for st in steps {
        match st {
            Step::Key(k) => match cur {
                V::Obj(m) => cur = m.get(k)?,
                _ => return None,
            },
            Step::Idx(i) => match cur {
                V::Arr(a) => {
                    let n = a.len() as i64;
                    let j = if *i < 0 { *i + n } else { *i };
                    if j < 0 || j >= n {
                        return None;
                    }
                    cur = &a[j as usize];
                }
                _ => return None,
            },
        }
    }
    Some(cur)
}

fn sum(v: &V) -> i128 {
    match v {
        V::Num(n) => *n,
        V::Arr(a) => a.iter().map(sum).sum(),
        V::Obj(m) => m.values().map(sum).sum(),
        _ => 0,
    }
}

fn main() {
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).unwrap();
    let mut lines = s.lines();
    let first = lines.next().unwrap_or("");
    let mut p = P { b: first.as_bytes(), i: 0 };
    let doc = p.parse();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in lines {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let (cmd, path) = match line.find(' ') {
            Some(k) => (&line[..k], line[k + 1..].trim()),
            None => (line, ""),
        };
        let res: Option<&V> = parse_path(path).and_then(|steps| resolve(&doc, &steps));
        let mut buf: Vec<u8> = Vec::new();
        match cmd {
            "get" => match res {
                Some(v) => enc(v, &mut buf),
                None => buf.extend_from_slice(b"missing"),
            },
            "type" => match res {
                Some(v) => {
                    let t = match v {
                        V::Null => "null",
                        V::Bool(_) => "bool",
                        V::Num(_) => "number",
                        V::Str(_) => "string",
                        V::Arr(_) => "array",
                        V::Obj(_) => "object",
                    };
                    buf.extend_from_slice(t.as_bytes());
                }
                None => buf.extend_from_slice(b"missing"),
            },
            "len" => match res {
                Some(V::Str(s)) => {
                    let n = String::from_utf8_lossy(s).chars().count();
                    buf.extend_from_slice(n.to_string().as_bytes());
                }
                Some(V::Arr(a)) => buf.extend_from_slice(a.len().to_string().as_bytes()),
                Some(V::Obj(m)) => buf.extend_from_slice(m.len().to_string().as_bytes()),
                Some(_) => buf.extend_from_slice(b"none"),
                None => buf.extend_from_slice(b"missing"),
            },
            "sum" => match res {
                Some(v) => buf.extend_from_slice(sum(v).to_string().as_bytes()),
                None => buf.extend_from_slice(b"missing"),
            },
            _ => {}
        }
        if !buf.is_empty() {
            buf.push(b'\n');
            out.write_all(&buf).unwrap();
        }
    }
}
