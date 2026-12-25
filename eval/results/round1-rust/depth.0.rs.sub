use std::io::{self, Read, Write};

struct P<'a> {
    s: &'a [u8],
    i: usize,
}

impl<'a> P<'a> {
    fn peek(&self) -> Option<u8> {
        self.s.get(self.i).copied()
    }

    fn ws(&mut self) {
        while let Some(c) = self.peek() {
            if c == b' ' || c == b'\t' || c == b'\r' || c == b'\n' {
                self.i += 1;
            } else {
                break;
            }
        }
    }

    fn lit(&mut self, word: &[u8]) -> Option<()> {
        if self.s[self.i..].starts_with(word) {
            self.i += word.len();
            Some(())
        } else {
            None
        }
    }

    fn digits(&mut self) -> usize {
        let start = self.i;
        while let Some(c) = self.peek() {
            if c.is_ascii_digit() {
                self.i += 1;
            } else {
                break;
            }
        }
        self.i - start
    }

    fn number(&mut self) -> Option<()> {
        if self.peek() == Some(b'-') {
            self.i += 1;
        }
        match self.peek()? {
            b'0' => self.i += 1,
            b'1'..=b'9' => {
                self.digits();
            }
            _ => return None,
        }
        if self.peek() == Some(b'.') {
            self.i += 1;
            if self.digits() == 0 {
                return None;
            }
        }
        if matches!(self.peek(), Some(b'e') | Some(b'E')) {
            self.i += 1;
            if matches!(self.peek(), Some(b'+') | Some(b'-')) {
                self.i += 1;
            }
            if self.digits() == 0 {
                return None;
            }
        }
        Some(())
    }

    fn string(&mut self) -> Option<()> {
        if self.peek() != Some(b'"') {
            return None;
        }
        self.i += 1;
        loop {
            let c = self.peek()?;
            if c == b'"' {
                self.i += 1;
                return Some(());
            }
            if c < 0x20 {
                return None;
            }
            if c == b'\\' {
                self.i += 1;
                let e = self.peek()?;
                if e == b'u' {
                    self.i += 1;
                    for _ in 0..4 {
                        let h = self.peek()?;
                        if !h.is_ascii_hexdigit() {
                            return None;
                        }
                        self.i += 1;
                    }
                } else if matches!(e, b'"' | b'\\' | b'/' | b'b' | b'f' | b'n' | b'r' | b't') {
                    self.i += 1;
                } else {
                    return None;
                }
            } else {
                self.i += 1;
            }
        }
    }

    fn array(&mut self) -> Option<usize> {
        self.i += 1;
        self.ws();
        if self.peek() == Some(b']') {
            self.i += 1;
            return Some(1);
        }
        let mut max: usize = 0;
        loop {
            let d = self.value()?;
            max = max.max(d);
            self.ws();
            match self.peek()? {
                b',' => self.i += 1,
                b']' => {
                    self.i += 1;
                    break;
                }
                _ => return None,
            }
        }
        Some(1 + max)
    }

    fn object(&mut self) -> Option<usize> {
        self.i += 1;
        self.ws();
        if self.peek() == Some(b'}') {
            self.i += 1;
            return Some(1);
        }
        let mut max: usize = 0;
        loop {
            self.ws();
            self.string()?;
            self.ws();
            if self.peek()? != b':' {
                return None;
            }
            self.i += 1;
            let d = self.value()?;
            max = max.max(d);
            self.ws();
            match self.peek()? {
                b',' => self.i += 1,
                b'}' => {
                    self.i += 1;
                    break;
                }
                _ => return None,
            }
        }
        Some(1 + max)
    }

    fn lit_or_scalar(&mut self) -> Option<usize> {
        Some(0)
    }

    fn value(&mut self) -> Option<usize> {
        self.ws();
        match self.peek()? {
            b'[' => self.array(),
            b'{' => self.object(),
            b'"' => self.string().map(|_| 0),
            b't' => self.lit(b"true").map(|_| 0),
            b'f' => self.lit(b"false").map(|_| 0),
            b'n' => self.lit(b"null").map(|_| 0),
            b'-' | b'0'..=b'9' => self.number().map(|_| 0),
            _ => None,
        }
    }
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut out = String::new();
    for line in input.lines() {
        let mut p = P {
            s: line.as_bytes(),
            i: 0,
        };
        let result = match p.value() {
            Some(d) => {
                p.ws();
                if p.i == p.s.len() {
                    Some(d)
                } else {
                    None
                }
            }
            None => None,
        };
        match result {
            Some(d) => out.push_str(&format!("{}\n", d)),
            None => out.push_str("INVALID\n"),
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
