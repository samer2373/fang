use std::collections::HashMap;
#[derive(Default, Clone, Copy)] struct Hit { count: i64, bytes: i64 }
fn main() {
    let text = std::fs::read_to_string("log.txt").unwrap();
    let mut by_ip: HashMap<&str, i64> = HashMap::new();
    let mut by_path: HashMap<&str, Hit> = HashMap::new();
    let mut by_code: HashMap<i64, i64> = HashMap::new();
    for line in text.lines() {
        let q: Vec<&str> = line.split('"').collect();
        let req: Vec<&str> = q[1].split(' ').collect();
        let tail: Vec<&str> = q[2].trim().split(' ').collect();
        let bytes: i64 = tail[1].parse().unwrap_or(0);
        *by_ip.entry(line.split(' ').next().unwrap()).or_insert(0) += 1;
        *by_code.entry(tail[0].parse().unwrap_or(0)).or_insert(0) += 1;
        let h = by_path.entry(req[1]).or_default(); h.count += 1; h.bytes += bytes;
    }
    let mut top: Vec<_> = by_ip.iter().map(|(k, v)| (*k, *v)).collect();
    top.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(b.0)));
    for (ip, n) in &top[..10] { println!("{ip} {n}"); }
    let mut paths: Vec<_> = by_path.iter().map(|(k, v)| (*k, *v)).collect();
    paths.sort_by(|a, b| b.1.bytes.cmp(&a.1.bytes).then(a.0.cmp(b.0)));
    for (p, h) in &paths[..10] { println!("{p} {} {}", h.count, h.bytes); }
    let mut c: Vec<_> = by_code.keys().copied().collect(); c.sort();
    for c in c { println!("{c} {}", by_code[&c]); }
    println!("{} {}", by_ip.len(), by_path.len());
}
