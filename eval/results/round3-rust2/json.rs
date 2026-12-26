use std::collections::BTreeMap;
use std::io::{self, Read, Write};

enum Json {
    Null,
    Bool(bool),
    Num(i128),
    Str(String),
    Arr(Vec<Json>),
    Obj(BTreeMap<String, Json>),
}

enum Step {
    Key(String),
    Idx(i128),
}

fn skip_ws(b: &[u8], p: &mut usize) {
    while *p < b.len() && matches!(b[*p], b' ' | b'\t' | b'\r' | b'\n') {
        *p += 1;
    }
}

fn parse_string(b: &[u8], p: &mut usize) -> String {
    *p += 1; // opening quote
    let mut out: Vec<u8> = Vec::new();
    while *p < b.len() && b[*p] != b'"' {
        if b[*p] == b'\\' {
            let c = b[*p + 1];
            *p += 2;
            match c {
                b'n' => out.push(b'\n'),
                b't' => out.push(b'\t'),
                b'r' => out.push(b'\r'),
                b'b' => out.push(8),
                b'f' => out.push(12),
                b'u' => {
                    let hex = std::str::from_utf8(&b[*p..*p + 4]).unwrap_or("0");
                    *p += 4;
                    let code = u32::from_str_radix(hex, 16).unwrap_or(63);
                    let ch = char::from_u32(code).unwrap_or('?');
                    let mut buf = [0u8; 4];
                    out.extend_from_slice(ch.encode_utf8(&mut buf).as_bytes());
                }
                other => out.push(other),
            }
        } else {
            out.push(b[*p]);
            *p += 1;
        }
    }
    *p += 1; // closing quote
    String::from_utf8_lossy(&out).into_owned()
}

fn parse_value(b: &[u8], p: &mut usize) -> Json {
    skip_ws(b, p);
    match b[*p] {
        b'{' => {
            *p += 1;
            let mut map = BTreeMap::new();
            loop {
                skip_ws(b, p);
                if b[*p] == b'}' {
                    *p += 1;
                    break;
                }
                let key = parse_string(b, p);
                skip_ws(b, p);
                *p += 1; // ':'
                let v = parse_value(b, p);
                map.insert(key, v);
                skip_ws(b, p);
                if b[*p] == b',' {
                    *p += 1;
                }
            }
            Json::Obj(map)
        }
        b'[' => {
            *p += 1;
            let mut items = Vec::new();
            loop {
                skip_ws(b, p);
                if b[*p] == b']' {
                    *p += 1;
                    break;
                }
                items.push(parse_value(b, p));
                skip_ws(b, p);
                if b[*p] == b',' {
                    *p += 1;
                }
            }
            Json::Arr(items)
        }
        b'"' => Json::Str(parse_string(b, p)),
        b't' => {
            *p += 4;
            Json::Bool(true)
        }
        b'f' => {
            *p += 5;
            Json::Bool(false)
        }
        b'n' => {
            *p += 4;
            Json::Null
        }
        _ => {
            let neg = b[*p] == b'-';
            if neg {
                *p += 1;
            }
            let mut n: i128 = 0;
            while *p < b.len() && b[*p].is_ascii_digit() {
                n = n * 10 + (b[*p] - b'0') as i128;
                *p += 1;
            }
            Json::Num(if neg { -n } else { n })
        }
    }
}

fn parse_path(s: &str) -> Vec<Step> {
    let b = s.as_bytes();
    let mut steps = Vec::new();
    let mut p = 0usize;
    while p < b.len() {
        if b[p] == b'.' {
            p += 1;
            let st = p;
            while p < b.len() && (b[p].is_ascii_alphanumeric() || b[p] == b'_') {
                p += 1;
            }
            steps.push(Step::Key(s[st..p].to_string()));
        } else if b[p] == b'[' {
            p += 1;
            let st = p;
            while p < b.len() && b[p] != b']' {
                p += 1;
            }
            let n: i128 = s[st..p].trim().parse().unwrap_or(0);
            steps.push(Step::Idx(n));
            p += 1;
        } else {
            p += 1;
        }
    }
    steps
}

fn resolve<'a>(root: &'a Json, steps: &[Step]) -> Option<&'a Json> {
    let mut cur = root;
    for st in steps {
        cur = match (st, cur) {
            (Step::Key(k), Json::Obj(m)) => m.get(k)?,
            (Step::Idx(i), Json::Arr(a)) => {
                let len = a.len() as i128;
                let idx = if *i < 0 { len + *i } else { *i };
                if idx < 0 || idx >= len {
                    return None;
                }
                &a[idx as usize]
            }
            _ => return None,
        };
    }
    Some(cur)
}

fn write_str(s: &str, out: &mut String) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\t' => out.push_str("\\t"),
            c => out.push(c),
        }
    }
    out.push('"');
}

fn write_json(v: &Json, out: &mut String) {
    match v {
        Json::Null => out.push_str("null"),
        Json::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        Json::Num(n) => out.push_str(&n.to_string()),
        Json::Str(s) => write_str(s, out),
        Json::Arr(a) => {
            out.push('[');
            for (i, x) in a.iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                write_json(x, out);
            }
            out.push(']');
        }
        Json::Obj(m) => {
            out.push('{');
            for (i, (k, x)) in m.iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                write_str(k, out);
                out.push(':');
                write_json(x, out);
            }
            out.push('}');
        }
    }
}

fn sum_nums(v: &Json) -> i128 {
    match v {
        Json::Num(n) => *n,
        Json::Arr(a) => a.iter().map(sum_nums).sum(),
        Json::Obj(m) => m.values().map(sum_nums).sum(),
        _ => 0,
    }
}

fn type_name(v: &Json) -> &'static str {
    match v {
        Json::Null => "null",
        Json::Bool(_) => "bool",
        Json::Num(_) => "number",
        Json::Str(_) => "string",
        Json::Arr(_) => "array",
        Json::Obj(_) => "object",
    }
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut lines = input.split('\n').map(|l| l.trim_end_matches('\r'));
    let first = lines.next().unwrap_or("");
    let mut p = 0usize;
    let doc = parse_value(first.as_bytes(), &mut p);
    let mut out = String::new();
    for line in lines {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let (cmd, rest) = match line.find(' ') {
            Some(i) => (&line[..i], line[i + 1..].trim()),
            None => (line, ""),
        };
        let steps = parse_path(rest);
        let found = resolve(&doc, &steps);
        let text = match (cmd, found) {
            (_, None) => "missing".to_string(),
            ("get", Some(v)) => {
                let mut s = String::new();
                write_json(v, &mut s);
                s
            }
            ("type", Some(v)) => type_name(v).to_string(),
            ("len", Some(v)) => match v {
                Json::Str(s) => s.chars().count().to_string(),
                Json::Arr(a) => a.len().to_string(),
                Json::Obj(m) => m.len().to_string(),
                _ => "none".to_string(),
            },
            ("sum", Some(v)) => sum_nums(v).to_string(),
            _ => "missing".to_string(),
        };
        out.push_str(&text);
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
