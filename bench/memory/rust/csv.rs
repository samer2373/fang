struct Item { id: i64, name: String, city: String, price: f64, qty: i64 }
fn split_row(s: &str) -> Vec<String> {
    let (mut out, mut cur, mut q) = (vec![], String::new(), false);
    for c in s.chars() { match c { '"' => q = !q, ',' if !q => out.push(std::mem::take(&mut cur)), _ => cur.push(c) } }
    out.push(cur); out
}
fn esc(b: &mut String, s: &str) { b.push('"'); for c in s.chars() { match c { '"' => b.push_str("\\\""), '\\' => b.push_str("\\\\"), '\n' => b.push_str("\\n"), _ => b.push(c) } } b.push('"'); }
struct P<'a> { s: &'a [u8], i: usize }
impl P<'_> {
    fn ws(&mut self) { while self.i < self.s.len() && self.s[self.i].is_ascii_whitespace() { self.i += 1 } }
    fn eat(&mut self, c: u8) -> bool { self.ws(); if self.i < self.s.len() && self.s[self.i] == c { self.i += 1; true } else { false } }
    fn text(&mut self) -> String { assert!(self.eat(b'"')); let mut b = vec![]; while self.s[self.i] != b'"' { if self.s[self.i] == b'\\' { self.i += 1 } b.push(self.s[self.i]); self.i += 1; } self.i += 1; String::from_utf8(b).unwrap() }
    fn num(&mut self) -> &str { self.ws(); let a = self.i; while matches!(self.s[self.i], b'0'..=b'9' | b'.' | b'-' | b'e') { self.i += 1 } std::str::from_utf8(&self.s[a..self.i]).unwrap() }
}
use std::fmt::Write;
fn main() {
    let src = std::fs::read_to_string("items.csv").unwrap();
    let rows: Vec<Vec<String>> = src.lines().map(split_row).collect();
    let mut items = vec![];
    for r in &rows[1..] { items.push(Item { id: r[0].parse().unwrap(), name: r[1].clone(), city: r[2].clone(), price: r[3].parse().unwrap(), qty: r[4].parse().unwrap() }) }
    let mut t = String::from("[");
    for (i, x) in items.iter().enumerate() {
        if i > 0 { t.push(',') }
        write!(t, "{{\"id\":{},\"name\":", x.id).unwrap(); esc(&mut t, &x.name); t.push_str(",\"city\":"); esc(&mut t, &x.city);
        write!(t, ",\"price\":{:?},\"qty\":{}}}", x.price, x.qty).unwrap();
    }
    t.push(']');
    let mut p = P { s: t.as_bytes(), i: 0 }; let mut back: Vec<Item> = vec![];
    p.eat(b'[');
    while !p.eat(b']') {
        p.eat(b','); p.eat(b'{'); let mut x = Item { id: 0, name: String::new(), city: String::new(), price: 0.0, qty: 0 };
        while !p.eat(b'}') { p.eat(b','); let k = p.text(); p.eat(b':'); match k.as_str() { "id" => x.id = p.num().parse().unwrap(), "name" => x.name = p.text(), "city" => x.city = p.text(), "price" => x.price = p.num().parse().unwrap(), "qty" => x.qty = p.num().parse().unwrap(), _ => panic!() } }
        back.push(x);
    }
    let mut total = 0.0; for x in &back { total += x.price * x.qty as f64 }
    println!("{} {} {:.2}", t.len(), back.len(), total);
}
