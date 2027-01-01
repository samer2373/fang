// Numbers of any size: limbs of 32 bits, the lowest first, without zeros at the top.
use std::fmt::Write;

fn trim(a: &mut Vec<u32>) {
    while a.last() == Some(&0) { a.pop(); }
}
fn add(a: &[u32], b: &[u32]) -> Vec<u32> {
    if a.len() < b.len() { return add(b, a); }
    let mut out = Vec::with_capacity(a.len() + 1);
    let mut carry = 0u64;
    for i in 0..a.len() {
        let t = a[i] as u64 + b.get(i).copied().unwrap_or(0) as u64 + carry;
        out.push(t as u32);
        carry = t >> 32;
    }
    if carry > 0 { out.push(carry as u32); }
    out
}
fn sub(a: &[u32], b: &[u32]) -> Vec<u32> {
    let mut out = Vec::with_capacity(a.len());
    let mut borrow = 0i64;
    for i in 0..a.len() {
        let t = a[i] as i64 - b.get(i).copied().unwrap_or(0) as i64 - borrow;
        out.push(t as u32);
        borrow = (t < 0) as i64;
    }
    trim(&mut out);
    out
}
fn mul(a: &[u32], b: &[u32]) -> Vec<u32> {
    let mut out = vec![0u32; a.len() + b.len()];
    for (i, &x) in a.iter().enumerate() {
        let mut carry = 0u64;
        for (o, &y) in out[i..].iter_mut().zip(b) {
            let t = x as u64 * y as u64 + *o as u64 + carry;
            *o = t as u32;
            carry = t >> 32;
        }
        out[i + b.len()] = carry as u32;
    }
    trim(&mut out);
    out
}
fn mul_small(a: &mut Vec<u32>, n: u32) {
    let mut carry = 0u64;
    for x in a.iter_mut() {
        let t = *x as u64 * n as u64 + carry;
        *x = t as u32;
        carry = t >> 32;
    }
    if carry > 0 { a.push(carry as u32); }
}
fn decimal(a: &[u32]) -> String {
    let mut rest = a.to_vec();
    let mut parts = Vec::new();
    while !rest.is_empty() {
        let mut r = 0u64;
        for x in rest.iter_mut().rev() {
            let t = r << 32 | *x as u64;
            *x = (t / 1000000000) as u32;
            r = t % 1000000000;
        }
        trim(&mut rest);
        parts.push(r as u32);
    }
    let Some(top) = parts.pop() else { return "0".to_string() };
    let mut out = top.to_string();
    for p in parts.iter().rev() { write!(out, "{p:09}").unwrap(); }
    out
}
fn fib(n: u64) -> Vec<u32> {
    let mut a = vec![]; // F(k)
    let mut b = vec![1]; // F(k + 1)
    for bit in (0..=62).rev() {
        let c = mul(&a, &sub(&add(&b, &b), &a));
        let d = add(&mul(&a, &a), &mul(&b, &b));
        if n >> bit & 1 == 0 {
            a = c;
            b = d;
        } else {
            b = add(&c, &d);
            a = d;
        }
    }
    a
}
fn show(name: &str, s: &str) {
    let h = s.bytes().fold(0i64, |h, c| (h * 31 + c as i64) % 1000000007);
    println!("{name}: {} digits, {}...{}, {h}", s.len(), &s[..20], &s[s.len() - 20..]);
}
fn main() {
    show("fib(600000)", &decimal(&fib(600000)));
    let mut f = vec![1];
    for i in 2..=12000 { mul_small(&mut f, i); }
    show("12000!", &decimal(&f));
}
