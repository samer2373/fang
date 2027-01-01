struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}

// Packed: for each step the number of plain bytes, those bytes, the length of the match (0 at the end), its distance in two bytes.
const WINDOW: usize = 65535;
const SHORTEST: usize = 4;

fn read4(s: &[u8], i: usize) -> u32 { u32::from_le_bytes(s[i..i + 4].try_into().unwrap()) }
fn slot(x: u32) -> usize { (x.wrapping_mul(2654435761) >> 16) as usize }

fn put_number(out: &mut Vec<u8>, mut n: usize) {
    while n >= 128 {
        out.push((n & 127 | 128) as u8);
        n >>= 7;
    }
    out.push(n as u8);
}
fn pack(src: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    let mut last = vec![-1i32; 1 << 16];
    let mut i = 0;
    let mut plain = 0; // where the bytes begin that are not written yet
    while i + SHORTEST <= src.len() {
        let x = read4(src, i);
        let h = slot(x);
        let at = last[h];
        last[h] = i as i32;
        if at < 0 || i - at as usize > WINDOW || read4(src, at as usize) != x {
            i += 1;
            continue;
        }
        let at = at as usize;
        let mut n = SHORTEST;
        while i + n < src.len() && src[at + n] == src[i + n] { n += 1; }
        put_number(&mut out, i - plain);
        out.extend_from_slice(&src[plain..i]);
        put_number(&mut out, n);
        out.extend_from_slice(&((i - at) as u16).to_le_bytes());
        i += n;
        plain = i;
    }
    put_number(&mut out, src.len() - plain);
    out.extend_from_slice(&src[plain..]);
    put_number(&mut out, 0);
    out
}

struct Input<'a> { bytes: &'a [u8], at: usize }
impl Input<'_> {
    fn number(&mut self) -> usize {
        let (mut n, mut shift) = (0, 0);
        loop {
            let b = self.bytes[self.at] as usize;
            self.at += 1;
            n |= (b & 127) << shift;
            if b < 128 { return n; }
            shift += 7;
        }
    }
}
fn unpack(src: &[u8]) -> Vec<u8> {
    let mut out: Vec<u8> = Vec::new();
    let mut r = Input { bytes: src, at: 0 };
    loop {
        let plain = r.number();
        out.extend_from_slice(&src[r.at..r.at + plain]);
        r.at += plain;
        let n = r.number();
        if n == 0 { return out; }
        let from = out.len() - u16::from_le_bytes(src[r.at..r.at + 2].try_into().unwrap()) as usize;
        r.at += 2;
        for k in 0..n { out.push(out[from + k]); }
    }
}

fn main() {
    let t0 = std::time::Instant::now();
    let mut r = Random { s: 99 };
    let mut words: Vec<Vec<u8>> = Vec::new();
    for _ in 0..3000 {
        let n = r.next(8) + 2;
        words.push((0..n).map(|_| b'a' + r.next(26) as u8).collect());
    }
    let mut text: Vec<u8> = Vec::new();
    while text.len() < 24000000 {
        let a = r.next(3000);
        text.extend_from_slice(&words[(a * r.next(3000) / 3000) as usize]);
        text.push(if r.next(12) == 0 { b'\n' } else { b' ' });
    }
    let t1 = t0.elapsed();
    let small = pack(&text);
    let t2 = t0.elapsed();
    let back = unpack(&small);
    let t3 = t0.elapsed();
    let h = small.iter().fold(0i64, |h, &b| (h * 31 + b as i64) % 1000000007);
    let t4 = t0.elapsed();
    eprintln!("make {} pack {} unpack {} hash {}", t1.as_micros(), (t2 - t1).as_micros(), (t3 - t2).as_micros(), (t4 - t3).as_micros());
    println!("{} {} {} {h}", text.len(), small.len(), back == text);
}
