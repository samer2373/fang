use std::borrow::Cow;
use std::fmt::Write;

struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}

enum Value<'a> { Null, Bool(bool), Int(i64), Num(f64), Str(Cow<'a, str>), Arr(Vec<Value<'a>>), Obj(Vec<Field<'a>>) }
struct Field<'a> { key: Cow<'a, str>, value: Value<'a> }

struct Reader<'a> { text: &'a str, at: usize }

impl<'a> Reader<'a> {
    fn fail<T>(&self, what: &str) -> Result<T, String> { Err(format!("{what} at byte {}", self.at)) }
    fn peek(&self) -> u8 { self.text.as_bytes().get(self.at).copied().unwrap_or(0) }
    fn space(&mut self) {
        while self.peek().is_ascii_whitespace() { self.at += 1; }
    }
    fn word(&mut self, w: &str, v: Value<'a>) -> Result<Value<'a>, String> {
        if !self.text.as_bytes()[self.at..].starts_with(w.as_bytes()) { return self.fail("unknown word"); }
        self.at += w.len();
        Ok(v)
    }
    fn string(&mut self) -> Result<Cow<'a, str>, String> {
        self.at += 1;
        let from = self.at;
        let bytes = self.text.as_bytes();
        while self.at < bytes.len() {
            match bytes[self.at] {
                b'"' => {
                    self.at += 1;
                    return Ok(Cow::Borrowed(&self.text[from..self.at - 1]));
                }
                b'\\' => return self.escaped(from),
                _ => self.at += 1,
            }
        }
        Err(format!("text without an end at byte {from}"))
    }
    fn escaped(&mut self, from: usize) -> Result<Cow<'a, str>, String> {
        let bytes = self.text.as_bytes();
        let mut out = bytes[from..self.at].to_vec();
        while self.at < bytes.len() {
            let c = bytes[self.at];
            self.at += 1;
            match c {
                b'"' => return String::from_utf8(out).map(Cow::Owned).map_err(|e| e.to_string()),
                b'\\' => {
                    let e = self.peek();
                    self.at += 1;
                    out.push(match e {
                        b'"' | b'\\' | b'/' => e,
                        b'n' => b'\n',
                        b't' => b'\t',
                        b'r' => b'\r',
                        _ => return Err(format!("unknown escape at byte {}", self.at - 1)),
                    });
                }
                _ => out.push(c),
            }
        }
        Err(format!("text without an end at byte {from}"))
    }
    fn number(&mut self) -> Result<Value<'a>, String> {
        let minus = self.peek() == b'-';
        if minus { self.at += 1; }
        if !self.peek().is_ascii_digit() { return self.fail("expected a value"); }
        let mut n = 0i64;
        while self.peek().is_ascii_digit() {
            n = n * 10 + (self.peek() - b'0') as i64;
            self.at += 1;
        }
        if self.peek() != b'.' { return Ok(Value::Int(if minus { -n } else { n })); }
        self.at += 1;
        let mut scale = 1i64;
        while self.peek().is_ascii_digit() {
            n = n * 10 + (self.peek() - b'0') as i64;
            scale *= 10;
            self.at += 1;
        }
        let x = n as f64 / scale as f64;
        Ok(Value::Num(if minus { -x } else { x }))
    }
    fn value(&mut self) -> Result<Value<'a>, String> {
        self.space();
        match self.peek() {
            b'{' => {
                let mut fields = Vec::new();
                self.at += 1;
                self.space();
                if self.peek() == b'}' {
                    self.at += 1;
                    return Ok(Value::Obj(fields));
                }
                loop {
                    self.space();
                    if self.peek() != b'"' { return self.fail("expected a name"); }
                    let key = self.string()?;
                    self.space();
                    if self.peek() != b':' { return self.fail("expected `:`"); }
                    self.at += 1;
                    fields.push(Field { key, value: self.value()? });
                    self.space();
                    let c = self.peek();
                    self.at += 1;
                    match c {
                        b'}' => return Ok(Value::Obj(fields)),
                        b',' => {}
                        _ => return self.fail("expected `,`"),
                    }
                }
            }
            b'[' => {
                let mut items = Vec::new();
                self.at += 1;
                self.space();
                if self.peek() == b']' {
                    self.at += 1;
                    return Ok(Value::Arr(items));
                }
                loop {
                    items.push(self.value()?);
                    self.space();
                    let c = self.peek();
                    self.at += 1;
                    match c {
                        b']' => return Ok(Value::Arr(items)),
                        b',' => {}
                        _ => return self.fail("expected `,`"),
                    }
                }
            }
            b'"' => Ok(Value::Str(self.string()?)),
            b't' => self.word("true", Value::Bool(true)),
            b'f' => self.word("false", Value::Bool(false)),
            b'n' => self.word("null", Value::Null),
            _ => self.number(),
        }
    }
}

fn write_text(out: &mut String, s: &str) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\t' => out.push_str("\\t"),
            '\r' => out.push_str("\\r"),
            _ => out.push(c),
        }
    }
    out.push('"');
}

impl<'a> Value<'a> {
    fn write(&self, out: &mut String) {
        match self {
            Value::Null => out.push_str("null"),
            Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
            Value::Int(n) => write!(out, "{n}").unwrap(),
            Value::Num(x) => write!(out, "{x:.2}").unwrap(),
            Value::Str(s) => write_text(out, s),
            Value::Arr(items) => {
                out.push('[');
                for (i, x) in items.iter().enumerate() {
                    if i > 0 { out.push(','); }
                    x.write(out);
                }
                out.push(']');
            }
            Value::Obj(fields) => {
                out.push('{');
                for (i, f) in fields.iter().enumerate() {
                    if i > 0 { out.push(','); }
                    write_text(out, &f.key);
                    out.push(':');
                    f.value.write(out);
                }
                out.push('}');
            }
        }
    }
    fn field(&self, key: &str) -> Option<&Value<'a>> {
        match self {
            Value::Obj(fields) => fields.iter().find(|f| f.key == key).map(|f| &f.value),
            _ => None,
        }
    }
}

fn make(n: i64) -> String {
    let tags = ["red", "green", "blue", "round", "flat", "heavy"];
    let mut r = Random { s: 42 };
    let mut out = String::from("[");
    for i in 0..n {
        if i > 0 { out.push_str(",\n"); }
        let (name, active) = (r.next(100000), r.next(2) == 0);
        write!(out, "{{\"id\": {i}, \"name\": \"user {name}\", \"active\": {active}, ").unwrap();
        let (a, b) = (r.next(1000), r.next(100));
        write!(out, "\"score\": {a}.{b:02}, \"tags\": [").unwrap();
        for k in 0..r.next(5) {
            if k > 0 { out.push_str(", "); }
            write!(out, "\"{}\"", tags[r.next(6) as usize]).unwrap();
        }
        let (road, zip) = (r.next(300), r.next(90000) + 10000);
        write!(out, "], \"address\": {{\"street\": \"{road} Long Road\", \"zip\": {zip}}}, \"note\": ").unwrap();
        if r.next(4) == 0 {
            write!(out, "\"said \\\"no\\\"\\nand left {}\"}}", r.next(50)).unwrap();
        } else {
            out.push_str("null}");
        }
    }
    out.push(']');
    out
}

fn main() {
    let text = make(300000);
    let mut reader = Reader { text: &text, at: 0 };
    let root = reader.value().unwrap();
    let Value::Arr(rows) = &root else { return };
    let (mut active, mut score, mut zips, mut tags) = (0, 0.0, 0, 0);
    for row in rows {
        if let Some(Value::Bool(true)) = row.field("active") { active += 1; }
        if let Some(Value::Num(x)) = row.field("score") { score += x; }
        if let Some(Value::Arr(t)) = row.field("tags") { tags += t.len(); }
        if let Some(Value::Int(z)) = row.field("address").and_then(|a| a.field("zip")) { zips += z; }
    }
    let mut out = String::new();
    root.write(&mut out);
    let h = out.bytes().fold(0i64, |h, c| (h * 31 + c as i64) % 1000000007);
    println!("{} {} {active} {score:.2} {tags} {zips}", text.len(), rows.len());
    println!("{} {h}", out.len());
}
