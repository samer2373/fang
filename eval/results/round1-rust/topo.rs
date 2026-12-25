use std::collections::{BTreeMap, BTreeSet};
use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut deps: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for line in input.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let (name, rest) = match line.split_once(':') {
            Some((a, b)) => (a.trim().to_string(), b.to_string()),
            None => (line.to_string(), String::new()),
        };
        let dlist: Vec<String> = rest.split_whitespace().map(|s| s.to_string()).collect();
        for d in &dlist {
            deps.entry(d.clone()).or_default();
        }
        deps.entry(name).or_default().extend(dlist);
    }
    let total = deps.len();
    let mut remaining: BTreeMap<String, usize> = BTreeMap::new();
    let mut dependents: BTreeMap<String, Vec<String>> = BTreeMap::new();
    for (node, ds) in &deps {
        remaining.insert(node.clone(), ds.len());
        for d in ds {
            dependents.entry(d.clone()).or_default().push(node.clone());
        }
    }
    let mut ready: BTreeSet<String> = BTreeSet::new();
    for (node, c) in &remaining {
        if *c == 0 {
            ready.insert(node.clone());
        }
    }
    let mut order: Vec<String> = Vec::new();
    while let Some(n) = ready.pop_first() {
        if let Some(ds) = dependents.get(&n) {
            for m in ds {
                let c = remaining.get_mut(m).unwrap();
                *c -= 1;
                if *c == 0 {
                    ready.insert(m.clone());
                }
            }
        }
        order.push(n);
    }
    let mut out = String::new();
    if order.len() < total {
        out.push_str("CYCLE\n");
    } else {
        out.push_str(&order.join(" "));
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
