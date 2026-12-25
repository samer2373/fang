use std::io::{self, Read, Write};

fn parse_csv(text: &str) -> Vec<Vec<String>> {
    let chars: Vec<char> = text.chars().collect();
    let n = chars.len();
    let mut rows: Vec<Vec<String>> = Vec::new();
    let mut row: Vec<String> = Vec::new();
    let mut field = String::new();
    let mut in_quotes = false;
    let mut i = 0;
    while i < n {
        let c = chars[i];
        if in_quotes {
            if c == '"' {
                if i + 1 < n && chars[i + 1] == '"' {
                    field.push('"');
                    i += 2;
                    continue;
                }
                in_quotes = false;
            } else {
                field.push(c);
            }
        } else {
            match c {
                '"' => in_quotes = true,
                ',' => row.push(std::mem::take(&mut field)),
                '\n' => {
                    row.push(std::mem::take(&mut field));
                    rows.push(std::mem::take(&mut row));
                }
                '\r' => {}
                _ => field.push(c),
            }
        }
        i += 1;
    }
    if !field.is_empty() || !row.is_empty() {
        row.push(field);
        rows.push(row);
    }
    rows
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let rows = parse_csv(&input);
    if rows.is_empty() {
        return;
    }
    let col = rows[0].iter().position(|h| h.trim() == "amount");
    let mut sum: i64 = 0;
    if let Some(ci) = col {
        for row in &rows[1..] {
            if let Some(f) = row.get(ci) {
                sum += f.trim().parse::<i64>().unwrap_or(0);
            }
        }
    }
    let mut out = format!("{}\n", sum);
    let mut best: Option<&String> = None;
    for row in &rows[1..] {
        if let Some(first) = row.first() {
            match best {
                Some(b) if first.len() <= b.len() => {}
                _ => best = Some(first),
            }
        }
    }
    if let Some(b) = best {
        out.push_str(b);
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
