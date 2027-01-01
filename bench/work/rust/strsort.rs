struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}
fn main() {
    let mut r = Random { s: 1234 };
    let places = ["north/", "south/", "east/hill/", "west/river/", ""];
    let mut names: Vec<String> = Vec::new();
    for _ in 0..1000000 {
        let mut b = String::from(places[r.next(5) as usize]);
        for k in 0..r.next(12) + 3 { b.push((b'a' + r.next(if k < 2 { 26 } else { 6 }) as u8) as char); }
        names.push(b);
    }
    names.sort();
    let count = names.len();
    let mut unique: Vec<&str> = names.iter().map(|s| s.as_str()).collect();
    unique.dedup();
    let all = unique.join(",");
    let h = all.bytes().fold(0i64, |h, c| (h * 31 + c as i64) % 1000000007);
    println!("{count} {} {} {h}", unique.len(), all.len());
    println!("{} {} {}", unique[0], unique[unique.len() / 2], unique[unique.len() - 1]);
}
