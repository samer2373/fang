use std::collections::HashMap;
use std::io::{self, Read, Write};

struct Store {
    base: HashMap<String, String>,
    // one layer per open transaction; None marks a deletion inside that layer
    layers: Vec<HashMap<String, Option<String>>>,
}

impl Store {
    fn get(&self, key: &str) -> Option<String> {
        for layer in self.layers.iter().rev() {
            if let Some(v) = layer.get(key) {
                return v.clone();
            }
        }
        self.base.get(key).cloned()
    }

    fn set(&mut self, key: &str, value: Option<String>) {
        match self.layers.last_mut() {
            Some(top) => {
                top.insert(key.to_string(), value);
            }
            None => match value {
                Some(v) => {
                    self.base.insert(key.to_string(), v);
                }
                None => {
                    self.base.remove(key);
                }
            },
        }
    }
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut store = Store {
        base: HashMap::new(),
        layers: Vec::new(),
    };
    let mut out = String::new();
    for line in input.lines() {
        let parts: Vec<&str> = line.split_whitespace().collect();
        if parts.is_empty() {
            continue;
        }
        match parts[0] {
            "SET" if parts.len() >= 3 => {
                let value = parts[2..].join(" ");
                store.set(parts[1], Some(value));
            }
            "DEL" if parts.len() >= 2 => store.set(parts[1], None),
            "GET" if parts.len() >= 2 => match store.get(parts[1]) {
                Some(v) => {
                    out.push_str(&v);
                    out.push('\n');
                }
                None => out.push_str("NULL\n"),
            },
            "BEGIN" => store.layers.push(HashMap::new()),
            "COMMIT" => match store.layers.pop() {
                Some(top) => {
                    for (k, v) in top {
                        store.set(&k, v);
                    }
                }
                None => out.push_str("NO TRANSACTION\n"),
            },
            "ROLLBACK" => {
                if store.layers.pop().is_none() {
                    out.push_str("NO TRANSACTION\n");
                }
            }
            _ => {}
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
