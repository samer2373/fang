use std::cmp::Ordering;
use std::collections::HashMap;
use std::io::{self, BufRead, Write};

// An item of the select list: a plain column, or a function with an argument.
enum Item {
    Col(String),
    Func(String, String),
}

struct Cmp {
    col: String,
    op: String,
    val: String,
}

// Integer-looking: optional '-' then one or more digits.
fn int_parts(s: &str) -> Option<(bool, &str)> {
    let (neg, digits) = match s.strip_prefix('-') {
        Some(d) => (true, d),
        None => (false, s),
    };
    if digits.is_empty() || !digits.bytes().all(|c| c.is_ascii_digit()) {
        return None;
    }
    Some((neg, digits))
}

fn cmp_vals(a: &str, b: &str) -> Ordering {
    match (int_parts(a), int_parts(b)) {
        (Some((na, da)), Some((nb, db))) => {
            let da = da.trim_start_matches('0');
            let db = db.trim_start_matches('0');
            let neg_a = na && !da.is_empty();
            let neg_b = nb && !db.is_empty();
            if neg_a != neg_b {
                return if neg_a { Ordering::Less } else { Ordering::Greater };
            }
            let mag = (da.len(), da).cmp(&(db.len(), db));
            if neg_a { mag.reverse() } else { mag }
        }
        _ => a.as_bytes().cmp(b.as_bytes()),
    }
}

fn eval_cmp(c: &Cmp, row: &[String], cols: &HashMap<String, usize>) -> bool {
    let v = &row[cols[&c.col]];
    let o = cmp_vals(v, &c.val);
    match c.op.as_str() {
        "<" => o == Ordering::Less,
        ">" => o == Ordering::Greater,
        "=" => o == Ordering::Equal,
        "!=" => o != Ordering::Equal,
        "<=" => o != Ordering::Greater,
        ">=" => o != Ordering::Less,
        _ => false,
    }
}

fn parse_cmp(tok: &str) -> Cmp {
    let idx = tok.find(|c: char| "<>=!".contains(c)).unwrap_or(tok.len());
    let col = &tok[..idx];
    let rest = &tok[idx..];
    let op_len = rest.find(|c: char| !"<>=!".contains(c)).unwrap_or(rest.len());
    Cmp {
        col: col.to_string(),
        op: rest[..op_len].to_string(),
        val: rest[op_len..].to_string(),
    }
}

fn parse_item(s: &str) -> Item {
    match s.find('(') {
        Some(i) => {
            let name = &s[..i];
            let arg = s[i + 1..].trim_end_matches(')');
            Item::Func(name.to_string(), arg.to_string())
        }
        None => Item::Col(s.to_string()),
    }
}

fn col_index(name: &str, cols: &HashMap<String, usize>) -> Result<usize, String> {
    match cols.get(name) {
        Some(&i) => Ok(i),
        None => Err(format!("error: no column {}", name)),
    }
}

fn run_query(line: &str, header: &[String], cols: &HashMap<String, usize>, rows: &[Vec<String>]) -> String {
    let t: Vec<&str> = line.split_whitespace().collect();
    // t[0] is "select"
    let items: Vec<Item> = t[1].split(',').map(parse_item).collect();
    let mut wher: Vec<Vec<Cmp>> = Vec::new(); // OR of AND-chains
    let mut group: Option<String> = None;
    let mut order: Option<(String, bool)> = None;
    let mut limit: Option<usize> = None;
    let mut i = 2;
    while i < t.len() {
        match t[i] {
            "where" => {
                i += 1;
                wher.push(vec![parse_cmp(t[i])]);
                i += 1;
                while i < t.len() && (t[i] == "and" || t[i] == "or") {
                    let is_and = t[i] == "and";
                    i += 1;
                    let c = parse_cmp(t[i]);
                    i += 1;
                    if is_and {
                        wher.last_mut().unwrap().push(c);
                    } else {
                        wher.push(vec![c]);
                    }
                }
            }
            "group" => {
                group = Some(t[i + 1].to_string());
                i += 2;
            }
            "order" => {
                let col = t[i + 1].to_string();
                i += 2;
                let mut desc = false;
                if i < t.len() && t[i] == "desc" {
                    desc = true;
                    i += 1;
                }
                order = Some((col, desc));
            }
            "limit" => {
                limit = Some(t[i + 1].parse().unwrap_or(0));
                i += 2;
            }
            _ => i += 1,
        }
    }

    // Check columns: items, group, where, order.
    for it in &items {
        match it {
            Item::Col(c) => {
                if let Err(e) = col_index(c, cols) {
                    return e;
                }
            }
            Item::Func(f, a) => {
                if f != "count" {
                    if let Err(e) = col_index(a, cols) {
                        return e;
                    }
                }
            }
        }
    }
    if let Some(g) = &group {
        if let Err(e) = col_index(g, cols) {
            return e;
        }
    }
    for c in wher.iter().flatten() {
        if let Err(e) = col_index(&c.col, cols) {
            return e;
        }
    }
    if let Some((o, _)) = &order {
        if let Err(e) = col_index(o, cols) {
            return e;
        }
    }
    let _ = header;

    // Filter.
    let mut sel: Vec<&Vec<String>> = rows
        .iter()
        .filter(|row| {
            if wher.is_empty() {
                return true;
            }
            wher.iter().any(|ands| ands.iter().all(|c| eval_cmp(c, row, cols)))
        })
        .collect();

    // Sort (stable).
    if let Some((o, desc)) = &order {
        let oi = cols[o];
        let desc = *desc;
        sel.sort_by(|a, b| {
            let r = cmp_vals(&a[oi], &b[oi]);
            if desc { r.reverse() } else { r }
        });
    }

    let has_func = items.iter().any(|it| matches!(it, Item::Func(..)));
    let mut lines: Vec<String> = Vec::new();

    if group.is_none() && !has_func {
        let idxs: Vec<usize> = items
            .iter()
            .map(|it| match it {
                Item::Col(c) => cols[c],
                Item::Func(..) => 0,
            })
            .collect();
        for row in &sel {
            let vals: Vec<&str> = idxs.iter().map(|&i| row[i].as_str()).collect();
            lines.push(vals.join(","));
        }
    } else {
        // Build groups in order of first appearance.
        let mut groups: Vec<Vec<&Vec<String>>> = Vec::new();
        match &group {
            None => groups.push(sel.clone()),
            Some(g) => {
                let gi = cols[g];
                let mut key_to: HashMap<&str, usize> = HashMap::new();
                for row in &sel {
                    let k = row[gi].as_str();
                    match key_to.get(k) {
                        Some(&gidx) => groups[gidx].push(row),
                        None => {
                            key_to.insert(k, groups.len());
                            groups.push(vec![row]);
                        }
                    }
                }
            }
        }
        for grp in &groups {
            let mut vals: Vec<String> = Vec::new();
            for it in &items {
                let v = match it {
                    Item::Col(c) => match grp.first() {
                        Some(r) => r[cols[c]].clone(),
                        None => "-".to_string(),
                    },
                    Item::Func(f, a) => match f.as_str() {
                        "count" => grp.len().to_string(),
                        "sum" => {
                            let ci = cols[a];
                            let mut total: i128 = 0;
                            for r in grp {
                                if int_parts(&r[ci]).is_some() {
                                    total += r[ci].parse::<i128>().unwrap_or(0);
                                }
                            }
                            total.to_string()
                        }
                        "min" | "max" => {
                            let ci = cols[a];
                            let mut best: Option<&str> = None;
                            for r in grp {
                                let v = r[ci].as_str();
                                best = match best {
                                    None => Some(v),
                                    Some(b) => {
                                        let o = cmp_vals(v, b);
                                        let better = if f == "min" { o == Ordering::Less } else { o == Ordering::Greater };
                                        if better { Some(v) } else { Some(b) }
                                    }
                                };
                            }
                            match best {
                                Some(b) => b.to_string(),
                                None => "-".to_string(),
                            }
                        }
                        _ => "-".to_string(),
                    },
                };
                vals.push(v);
            }
            lines.push(vals.join(","));
        }
    }

    if let Some(n) = limit {
        lines.truncate(n);
    }
    let mut out = String::new();
    for l in lines {
        out.push_str(&l);
        out.push('\n');
    }
    out.push('\n');
    out
}

fn main() {
    let stdin = io::stdin();
    let mut lines = stdin.lock().lines().map(|l| l.unwrap());
    let header_line = lines.next().unwrap_or_default();
    let header: Vec<String> = header_line.split(',').map(|s| s.to_string()).collect();
    let mut cols: HashMap<String, usize> = HashMap::new();
    for (i, h) in header.iter().enumerate() {
        cols.insert(h.clone(), i);
    }
    let mut rows: Vec<Vec<String>> = Vec::new();
    for l in lines.by_ref() {
        if l.is_empty() {
            break;
        }
        rows.push(l.split(',').map(|s| s.to_string()).collect());
    }
    let mut out = String::new();
    for l in lines {
        if l.trim().is_empty() {
            continue;
        }
        out.push_str(&run_query(&l, &header, &cols, &rows));
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
