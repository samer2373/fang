use std::cmp::Ordering;
use std::collections::HashMap;
use std::io::{self, Read, Write};

#[derive(Clone, Copy, PartialEq)]
enum Op {
    Lt,
    Gt,
    Eq,
    Ne,
    Le,
    Ge,
}

enum Item {
    Plain(usize),
    Count,
    Sum(usize),
    Min(usize),
    Max(usize),
}

// "looks like an integer": optional '-' then one or more digits
fn is_int(s: &str) -> bool {
    let t = s.strip_prefix('-').unwrap_or(s);
    !t.is_empty() && t.bytes().all(|b| b.is_ascii_digit())
}

// compare two integer-looking strings of any size
fn int_cmp(a: &str, b: &str) -> Ordering {
    let na = a.starts_with('-');
    let nb = b.starts_with('-');
    let da = a.trim_start_matches('-').trim_start_matches('0');
    let db = b.trim_start_matches('-').trim_start_matches('0');
    let na = na && !da.is_empty();
    let nb = nb && !db.is_empty();
    let mag = |x: &str, y: &str| x.len().cmp(&y.len()).then(x.cmp(y));
    match (na, nb) {
        (true, false) => Ordering::Less,
        (false, true) => Ordering::Greater,
        (false, false) => mag(da, db),
        (true, true) => mag(db, da),
    }
}

fn cmp_values(a: &str, b: &str) -> Ordering {
    if is_int(a) && is_int(b) {
        int_cmp(a, b)
    } else {
        a.as_bytes().cmp(b.as_bytes())
    }
}

// stable merge sort on row indices; never panics whatever the comparator
fn stable_sort(v: &mut Vec<usize>, cmp: &dyn Fn(usize, usize) -> Ordering) {
    if v.len() <= 1 {
        return;
    }
    let mid = v.len() / 2;
    let mut left = v[..mid].to_vec();
    let mut right = v[mid..].to_vec();
    stable_sort(&mut left, cmp);
    stable_sort(&mut right, cmp);
    let (mut i, mut j, mut k) = (0, 0, 0);
    while i < left.len() && j < right.len() {
        if cmp(left[i], right[j]) != Ordering::Greater {
            v[k] = left[i];
            i += 1;
        } else {
            v[k] = right[j];
            j += 1;
        }
        k += 1;
    }
    while i < left.len() {
        v[k] = left[i];
        i += 1;
        k += 1;
    }
    while j < right.len() {
        v[k] = right[j];
        j += 1;
        k += 1;
    }
}

fn is_kw(t: &str) -> bool {
    matches!(t, "group" | "order" | "limit")
}

// parses "COL<OP>VALUE" into (col, op, value)
fn parse_cmp(t: &str) -> (String, Op, String) {
    let pos = t.find(|c| c == '<' || c == '>' || c == '=' || c == '!').unwrap_or(t.len());
    let col = t[..pos].to_string();
    let rest = &t[pos..];
    let (op, n) = if rest.starts_with("<=") {
        (Op::Le, 2)
    } else if rest.starts_with(">=") {
        (Op::Ge, 2)
    } else if rest.starts_with("!=") {
        (Op::Ne, 2)
    } else if rest.starts_with('<') {
        (Op::Lt, 1)
    } else if rest.starts_with('>') {
        (Op::Gt, 1)
    } else {
        (Op::Eq, 1)
    };
    let val = if rest.len() >= n { rest[n..].to_string() } else { String::new() };
    (col, op, val)
}

fn func_arg<'a>(s: &'a str, name: &str) -> Option<&'a str> {
    s.strip_prefix(name)?.strip_prefix('(')?.strip_suffix(')')
}

fn run(q: &str, header: &[String], rows: &[Vec<String>]) -> Result<Vec<String>, String> {
    let toks: Vec<&str> = q.split_whitespace().collect();
    let items_str = toks.get(1).copied().unwrap_or("");

    // clauses
    let mut where_toks: Vec<&str> = Vec::new();
    let mut group: Option<&str> = None;
    let mut order: Option<(&str, bool)> = None;
    let mut limit: Option<usize> = None;
    let mut i = 2;
    while i < toks.len() {
        match toks[i] {
            "where" => {
                i += 1;
                while i < toks.len() && !is_kw(toks[i]) {
                    where_toks.push(toks[i]);
                    i += 1;
                }
            }
            "group" => {
                group = toks.get(i + 1).copied();
                i += 2;
            }
            "order" => {
                let col = toks.get(i + 1).copied().unwrap_or("");
                i += 2;
                let mut desc = false;
                if i < toks.len() && toks[i] == "desc" {
                    desc = true;
                    i += 1;
                }
                order = Some((col, desc));
            }
            "limit" => {
                limit = toks.get(i + 1).and_then(|s| s.parse().ok());
                i += 2;
            }
            _ => i += 1,
        }
    }

    let ci = |name: &str| -> Result<usize, String> {
        header
            .iter()
            .position(|h| h == name)
            .ok_or_else(|| format!("error: no column {}", name))
    };

    // validate in order: items, group, where, order
    let mut items: Vec<Item> = Vec::new();
    for it in items_str.split(',') {
        let item = if it.starts_with("count(") {
            Item::Count
        } else if let Some(a) = func_arg(it, "sum") {
            Item::Sum(ci(a)?)
        } else if let Some(a) = func_arg(it, "min") {
            Item::Min(ci(a)?)
        } else if let Some(a) = func_arg(it, "max") {
            Item::Max(ci(a)?)
        } else {
            Item::Plain(ci(it)?)
        };
        items.push(item);
    }
    let group_col: Option<usize> = match group {
        Some(g) => Some(ci(g)?),
        None => None,
    };
    // OR of AND-groups
    let mut or_groups: Vec<Vec<(usize, Op, String)>> = vec![Vec::new()];
    for t in &where_toks {
        if *t == "and" {
            continue;
        } else if *t == "or" {
            or_groups.push(Vec::new());
        } else {
            let (col, op, val) = parse_cmp(t);
            let idx = ci(&col)?;
            or_groups.last_mut().unwrap().push((idx, op, val));
        }
    }
    let order_col: Option<(usize, bool)> = match order {
        Some((o, desc)) => Some((ci(o)?, desc)),
        None => None,
    };

    let get = |r: &Vec<String>, c: usize| -> String { r.get(c).cloned().unwrap_or_default() };

    // filter
    let has_where = !where_toks.is_empty();
    let mut idx: Vec<usize> = Vec::new();
    for (ri, r) in rows.iter().enumerate() {
        let pass = if !has_where {
            true
        } else {
            or_groups.iter().any(|g| {
                g.iter().all(|(c, op, val)| {
                    let ord = cmp_values(&get(r, *c), val);
                    match op {
                        Op::Lt => ord == Ordering::Less,
                        Op::Gt => ord == Ordering::Greater,
                        Op::Eq => ord == Ordering::Equal,
                        Op::Ne => ord != Ordering::Equal,
                        Op::Le => ord != Ordering::Greater,
                        Op::Ge => ord != Ordering::Less,
                    }
                })
            })
        };
        if pass {
            idx.push(ri);
        }
    }

    // sort
    if let Some((c, desc)) = order_col {
        stable_sort(&mut idx, &|a, b| {
            if desc {
                cmp_values(&get(&rows[b], c), &get(&rows[a], c))
            } else {
                cmp_values(&get(&rows[a], c), &get(&rows[b], c))
            }
        });
    }

    let has_func = items.iter().any(|it| !matches!(it, Item::Plain(_)));
    let grouped = group_col.is_some() || has_func;
    let mut lines: Vec<String> = Vec::new();

    if !grouped {
        for &ri in &idx {
            let r = &rows[ri];
            let vals: Vec<String> = items
                .iter()
                .map(|it| match it {
                    Item::Plain(c) => get(r, *c),
                    _ => String::new(),
                })
                .collect();
            lines.push(vals.join(","));
        }
    } else {
        // groups: list of row-index lists, in order of first appearance
        let mut groups: Vec<Vec<usize>> = Vec::new();
        match group_col {
            Some(gc) => {
                let mut seen: HashMap<String, usize> = HashMap::new();
                for &ri in &idx {
                    let key = get(&rows[ri], gc);
                    match seen.get(&key) {
                        Some(&g) => groups[g].push(ri),
                        None => {
                            seen.insert(key, groups.len());
                            groups.push(vec![ri]);
                        }
                    }
                }
            }
            None => groups.push(idx.clone()),
        }
        for g in &groups {
            let vals: Vec<String> = items
                .iter()
                .map(|it| match it {
                    Item::Plain(c) => match g.first() {
                        Some(&ri) => get(&rows[ri], *c),
                        None => "-".to_string(),
                    },
                    Item::Count => g.len().to_string(),
                    Item::Sum(c) => {
                        let mut total: i128 = 0;
                        for &ri in g {
                            let v = get(&rows[ri], *c);
                            if is_int(&v) {
                                total += v.parse::<i128>().unwrap_or(0);
                            }
                        }
                        total.to_string()
                    }
                    Item::Min(c) | Item::Max(c) => {
                        let want_max = matches!(it, Item::Max(_));
                        let mut best: Option<String> = None;
                        for &ri in g {
                            let v = get(&rows[ri], *c);
                            best = match best {
                                None => Some(v),
                                Some(cur) => {
                                    let o = cmp_values(&v, &cur);
                                    let better = if want_max {
                                        o == Ordering::Greater
                                    } else {
                                        o == Ordering::Less
                                    };
                                    if better { Some(v) } else { Some(cur) }
                                }
                            };
                        }
                        best.unwrap_or_else(|| "-".to_string())
                    }
                })
                .collect();
            lines.push(vals.join(","));
        }
    }

    if let Some(n) = limit {
        lines.truncate(n);
    }
    Ok(lines)
}

fn main() {
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).unwrap();
    let mut all = s.lines().map(|l| l.trim_end_matches('\r'));
    let header: Vec<String> = match all.next() {
        Some(h) => h.split(',').map(|x| x.to_string()).collect(),
        None => Vec::new(),
    };
    let mut rows: Vec<Vec<String>> = Vec::new();
    for l in all.by_ref() {
        if l.trim().is_empty() {
            break;
        }
        rows.push(l.split(',').map(|x| x.to_string()).collect());
    }
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for l in all {
        let q = l.trim();
        if q.is_empty() {
            continue;
        }
        match run(q, &header, &rows) {
            Ok(lines) => {
                for line in lines {
                    writeln!(out, "{}", line).unwrap();
                }
            }
            Err(e) => {
                writeln!(out, "{}", e).unwrap();
            }
        }
        writeln!(out).unwrap();
    }
}
