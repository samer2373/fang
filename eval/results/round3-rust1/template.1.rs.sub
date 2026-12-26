use std::collections::HashMap;
use std::io::{self, Read, Write};

#[derive(Clone)]
enum Val {
    Text(String),
    List(Vec<HashMap<String, String>>),
}

struct Frame {
    fields: HashMap<String, String>,
    index: usize,
}

#[derive(Clone, Copy, PartialEq)]
enum Term {
    Else,
    End,
}

enum Node {
    Text(String),
    Var(String, Vec<String>),
    If(bool, String, Vec<Node>, Vec<Node>),
    Each(String, Vec<Node>, Vec<Node>),
}

enum T {
    Text(String),
    Var(String, Vec<String>),
    If(bool, String),
    Each(String),
    Else,
    End,
}

fn tag_token(tag: &str) -> T {
    if tag == "else" {
        return T::Else;
    }
    if tag == "end" {
        return T::End;
    }
    let parts: Vec<&str> = tag.split_whitespace().collect();
    if parts.first() == Some(&"if") {
        let neg = parts.get(1) == Some(&"not");
        let key = parts.last().copied().unwrap_or("").to_string();
        return T::If(neg, key);
    }
    if parts.first() == Some(&"each") {
        return T::Each(parts.get(1).copied().unwrap_or("").to_string());
    }
    let pieces: Vec<&str> = tag.split('|').collect();
    let key = pieces[0].trim().to_string();
    let filters: Vec<String> = pieces[1..].iter().map(|f| f.trim().to_string()).collect();
    T::Var(key, filters)
}

fn tokenize(s: &str) -> Vec<T> {
    let mut out = Vec::new();
    let mut rest = s;
    loop {
        match rest.find("{{") {
            None => {
                if !rest.is_empty() {
                    out.push(T::Text(rest.to_string()));
                }
                break;
            }
            Some(p) => {
                if p > 0 {
                    out.push(T::Text(rest[..p].to_string()));
                }
                let after = &rest[p + 2..];
                match after.find("}}") {
                    None => {
                        out.push(T::Text(rest[p..].to_string()));
                        break;
                    }
                    Some(q) => {
                        out.push(tag_token(after[..q].trim()));
                        rest = &after[q + 2..];
                    }
                }
            }
        }
    }
    out
}

fn parse(toks: &[T], pos: &mut usize) -> (Vec<Node>, Option<Term>) {
    let mut nodes = Vec::new();
    while *pos < toks.len() {
        match &toks[*pos] {
            T::Text(s) => {
                nodes.push(Node::Text(s.clone()));
                *pos += 1;
            }
            T::Var(k, f) => {
                nodes.push(Node::Var(k.clone(), f.clone()));
                *pos += 1;
            }
            T::If(neg, k) => {
                *pos += 1;
                let (then, term) = parse(toks, pos);
                let mut els = Vec::new();
                if term == Some(Term::Else) {
                    let (e, _) = parse(toks, pos);
                    els = e;
                }
                nodes.push(Node::If(*neg, k.clone(), then, els));
            }
            T::Each(k) => {
                *pos += 1;
                let (body, term) = parse(toks, pos);
                let mut els = Vec::new();
                if term == Some(Term::Else) {
                    let (e, _) = parse(toks, pos);
                    els = e;
                }
                nodes.push(Node::Each(k.clone(), body, els));
            }
            T::Else => {
                *pos += 1;
                return (nodes, Some(Term::Else));
            }
            T::End => {
                *pos += 1;
                return (nodes, Some(Term::End));
            }
        }
    }
    (nodes, None)
}

fn lookup(name: &str, frames: &[Frame], g: &HashMap<String, Val>) -> Option<Val> {
    for f in frames.iter().rev() {
        if let Some(v) = f.fields.get(name) {
            return Some(Val::Text(v.clone()));
        }
        if name == "index" {
            return Some(Val::Text(f.index.to_string()));
        }
    }
    g.get(name).cloned()
}

fn escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

fn render(nodes: &[Node], frames: &mut Vec<Frame>, g: &HashMap<String, Val>, out: &mut String) {
    for n in nodes {
        match n {
            Node::Text(s) => out.push_str(s),
            Node::Var(k, filters) => {
                let mut text = match lookup(k, frames, g) {
                    None => String::new(),
                    Some(Val::Text(s)) => s,
                    Some(Val::List(l)) => l.len().to_string(),
                };
                let mut raw = false;
                for f in filters {
                    let (name, arg) = match f.split_once(' ') {
                        Some((a, b)) => (a, b.trim()),
                        None => (f.as_str(), ""),
                    };
                    match name {
                        "upper" => text = text.to_ascii_uppercase(),
                        "or" => {
                            if text.is_empty() {
                                text = arg.to_string();
                            }
                        }
                        "cut" => {
                            let n: usize = arg.parse().unwrap_or(0);
                            text = text.chars().take(n).collect();
                        }
                        "raw" => raw = true,
                        _ => {}
                    }
                }
                if raw {
                    out.push_str(&text);
                } else {
                    out.push_str(&escape(&text));
                }
            }
            Node::If(neg, k, then, els) => {
                let mut cond = match lookup(k, frames, g) {
                    None => false,
                    Some(Val::Text(s)) => !s.is_empty(),
                    Some(Val::List(l)) => !l.is_empty(),
                };
                if *neg {
                    cond = !cond;
                }
                if cond {
                    render(then, frames, g, out);
                } else {
                    render(els, frames, g, out);
                }
            }
            Node::Each(k, body, els) => match lookup(k, frames, g) {
                Some(Val::List(items)) if !items.is_empty() => {
                    for (i, item) in items.into_iter().enumerate() {
                        frames.push(Frame { fields: item, index: i + 1 });
                        render(body, frames, g, out);
                        frames.pop();
                    }
                }
                _ => render(els, frames, g, out),
            },
        }
    }
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();

    let mut globals: HashMap<String, Val> = HashMap::new();
    let mut template: &str = "";
    let mut off = 0usize;
    for line in input.split_inclusive('\n') {
        let l = line.trim_end_matches(|c| c == '\r' || c == '\n');
        if l == "---" {
            template = &input[off + line.len()..];
            break;
        }
        off += line.len();
        if l.trim().is_empty() {
            continue;
        }
        let colon = match l.find(':') {
            Some(c) => c,
            None => continue,
        };
        let key_raw = l[..colon].trim();
        let value = l[colon + 1..].trim();
        if let Some(k) = key_raw.strip_suffix("[]") {
            let items: Vec<HashMap<String, String>> = if value.is_empty() {
                Vec::new()
            } else {
                value
                    .split('|')
                    .map(|it| {
                        let mut m = HashMap::new();
                        for f in it.split(';') {
                            if let Some(eq) = f.find('=') {
                                m.insert(f[..eq].trim().to_string(), f[eq + 1..].trim().to_string());
                            }
                        }
                        m
                    })
                    .collect()
            };
            globals.insert(k.trim().to_string(), Val::List(items));
        } else {
            globals.insert(key_raw.to_string(), Val::Text(value.to_string()));
        }
    }

    let toks = tokenize(template);
    let mut pos = 0;
    let (nodes, _) = parse(&toks, &mut pos);
    let mut out = String::new();
    let mut frames: Vec<Frame> = Vec::new();
    render(&nodes, &mut frames, &globals, &mut out);
    // the sample output ends with one more newline than the rendered template
    out.push('\n');
    let stdout = io::stdout();
    let mut w = io::BufWriter::new(stdout.lock());
    w.write_all(out.as_bytes()).unwrap();
}
