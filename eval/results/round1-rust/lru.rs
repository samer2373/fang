use std::collections::{BTreeMap, HashMap};
use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut lines = input.lines();
    let cap: usize = lines.next().unwrap().trim().parse().unwrap();
    // key -> (value, recency stamp)
    let mut map: HashMap<String, (String, u64)> = HashMap::new();
    // recency stamp -> key, smallest stamp is least recent
    let mut order: BTreeMap<u64, String> = BTreeMap::new();
    let mut clock: u64 = 0;
    let mut out = String::new();
    for line in lines {
        let parts: Vec<&str> = line.split_whitespace().collect();
        if parts.is_empty() {
            continue;
        }
        if parts[0] == "put" && parts.len() >= 3 {
            let key = parts[1].to_string();
            let value = parts[2..].join(" ");
            if let Some((_, old)) = map.remove(&key) {
                order.remove(&old);
            }
            clock += 1;
            order.insert(clock, key.clone());
            map.insert(key, (value, clock));
            while map.len() > cap {
                let stamp = *order.keys().next().unwrap();
                let victim = order.remove(&stamp).unwrap();
                map.remove(&victim);
            }
        } else if parts[0] == "get" && parts.len() >= 2 {
            let key = parts[1];
            let found = map.get(key).map(|e| (e.0.clone(), e.1));
            match found {
                Some((value, old)) => {
                    order.remove(&old);
                    clock += 1;
                    order.insert(clock, key.to_string());
                    if let Some(e) = map.get_mut(key) {
                        e.1 = clock;
                    }
                    out.push_str(&value);
                    out.push('\n');
                }
                None => out.push_str("miss\n"),
            }
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
