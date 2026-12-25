use std::io::{self, Read, Write};

#[derive(Debug)]
enum CalcError {
    DivZero,
    Syntax,
}

struct Parser {
    chars: Vec<u8>,
    pos: usize,
}

impl Parser {
    fn peek(&self) -> Option<u8> {
        self.chars.get(self.pos).copied()
    }

    fn parse_expr(&mut self) -> Result<i64, CalcError> {
        let mut value = self.parse_term()?;
        loop {
            match self.peek() {
                Some(b'+') => {
                    self.pos += 1;
                    let rhs = self.parse_term()?;
                    value = value.wrapping_add(rhs);
                }
                Some(b'-') => {
                    self.pos += 1;
                    let rhs = self.parse_term()?;
                    value = value.wrapping_sub(rhs);
                }
                _ => break,
            }
        }
        Ok(value)
    }

    fn parse_term(&mut self) -> Result<i64, CalcError> {
        let mut value = self.parse_unary()?;
        loop {
            match self.peek() {
                Some(b'*') => {
                    self.pos += 1;
                    let rhs = self.parse_unary()?;
                    value = value.wrapping_mul(rhs);
                }
                Some(b'/') => {
                    self.pos += 1;
                    let rhs = self.parse_unary()?;
                    if rhs == 0 {
                        return Err(CalcError::DivZero);
                    }
                    value = value.wrapping_div(rhs);
                }
                _ => break,
            }
        }
        Ok(value)
    }

    fn parse_unary(&mut self) -> Result<i64, CalcError> {
        if self.peek() == Some(b'-') {
            self.pos += 1;
            let v = self.parse_unary()?;
            return Ok(v.wrapping_neg());
        }
        self.parse_primary()
    }

    fn parse_primary(&mut self) -> Result<i64, CalcError> {
        match self.peek() {
            Some(b'(') => {
                self.pos += 1;
                let v = self.parse_expr()?;
                if self.peek() != Some(b')') {
                    return Err(CalcError::Syntax);
                }
                self.pos += 1;
                Ok(v)
            }
            Some(c) if c.is_ascii_digit() => {
                let mut v: i64 = 0;
                while let Some(d) = self.peek() {
                    if !d.is_ascii_digit() {
                        break;
                    }
                    v = v.wrapping_mul(10).wrapping_add((d - b'0') as i64);
                    self.pos += 1;
                }
                Ok(v)
            }
            _ => Err(CalcError::Syntax),
        }
    }
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut out = String::new();
    for line in input.lines() {
        let chars: Vec<u8> = line.bytes().filter(|c| !c.is_ascii_whitespace()).collect();
        if chars.is_empty() {
            continue;
        }
        let mut p = Parser { chars, pos: 0 };
        let result = p.parse_expr();
        match result {
            Ok(v) if p.pos == p.chars.len() => {
                out.push_str(&format!("{}\n", v));
            }
            _ => out.push_str("ERR\n"),
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
