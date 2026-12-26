use std::collections::HashMap;
use std::io::{self, Read, Write};

type Item = HashMap<String, String>;

enum Data {
    Text(String),
    List(Vec<Item>),
}

enum Tok {
    Text(String),
    Tag(String),
}

enum Filter {
    Upper,
    Or(String),
    Cut(usize),
    Raw,
    Ignore,
}

enum Node {
    Text(String),
    Print {
        key: String,
        filters: Vec<Filter>,
    },
    If {
        neg: bool,
        key: String,
        then: Vec<Node>,
        els: Vec<Node>,
    },
    Each {
        key: String,
        body: Vec<Node>,
        els: Vec<Node>,
    },
}

enum Val<'a> {
    Text(String),
    List(&'a Vec<Item>),
}

struct Frame<'a> {
    item: &'a Item,
    index: usize,
}

fn tokenize(t: &str) -> Vec<Tok> {
    let mut toks = Vec::new();
    let mut rest = t;
    loop {
        match rest.find("{{") {
            None => {
                if !rest.is_empty() {
                    toks.push(Tok::Text(rest.to_string()));
                }
                break;
            }
            Some(i) => {
                if i > 0 {
                    toks.push(Tok::Text(rest[..i].to_string()));
                }
                let after = &rest[i + 2..];
                match after.find("}}") {
                    None => {
                        toks.push(Tok::Text(rest[i..].to_string()));
                        break;
                    }
                    Some(j) => {
                        toks.push(Tok::Tag(after[..j].to_string()));
                        rest = &after[j + 2..];
                    }
                }
            }
        }
    }
    toks
}

fn parse_filter(f: &str) -> Filter {
    if f == "upper" {
        Filter::Upper
    } else if f == "raw" {
        Filter::Raw
    } else if f == "or" {
        Filter::Or(String::new())
    } else if let Some(t) = f.strip_prefix("or ") {
        Filter::Or(t.trim().to_string())
    } else if let Some(n) = f.strip_prefix("cut ") {
        Filter::Cut(n.trim().parse().unwrap_or(0))
    } else {
        Filter::Ignore
    }
}

// Parses nodes until an `else` or `end` tag (consumed) or the end of input.
fn parse_nodes(toks: &[Tok], pos: &mut usize) -> (Vec<Node>, String) {
    let mut nodes = Vec::new();
    while *pos < toks.len() {
        let idx = *pos;
        *pos += 1;
        match &toks[idx] {
            Tok::Text(s) => nodes.push(Node::Text(s.clone())),
            Tok::Tag(raw) => {
                let c = raw.trim();
                if c == "else" || c == "end" {
                    return (nodes, c.to_string());
                }
                if let Some(rest) = c.strip_prefix("if ") {
                    let rest = rest.trim();
                    let (neg, key) = match rest.strip_prefix("not ") {
                        Some(k) => (true, k.trim()),
                        None => (false, rest),
                    };
                    let (then, term) = parse_nodes(toks, pos);
                    let els = if term == "else" {
                        parse_nodes(toks, pos).0
                    } else {
                        Vec::new()
                    };
                    nodes.push(Node::If {
                        neg,
                        key: key.to_string(),
                        then,
                        els,
                    });
                } else if let Some(rest) = c.strip_prefix("each ") {
                    let key = rest.trim().to_string();
                    let (body, term) = parse_nodes(toks, pos);
                    let els = if term == "else" {
                        parse_nodes(toks, pos).0
                    } else {
                        Vec::new()
                    };
                    nodes.push(Node::Each { key, body, els });
                } else {
                    let mut parts = c.split('|');
                    let key = parts.next().unwrap_or("").trim().to_string();
                    let filters: Vec<Filter> = parts.map(|f| parse_filter(f.trim())).collect();
                    nodes.push(Node::Print { key, filters });
                }
            }
        }
    }
    (nodes, String::new())
}

fn lookup<'a>(name: &str, frames: &[Frame<'a>], data: &'a HashMap<String, Data>) -> Option<Val<'a>> {
    for f in frames.iter().rev() {
        if let Some(v) = f.item.get(name) {
            return Some(Val::Text(v.clone()));
        }
        if name == "index" {
            return Some(Val::Text(f.index.to_string()));
        }
    }
    match data.get(name) {
        Some(Data::Text(s)) => Some(Val::Text(s.clone())),
        Some(Data::List(l)) => Some(Val::List(l)),
        None => None,
    }
}

fn escape_into(s: &str, out: &mut String) {
    for ch in s.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            c => out.push(c),
        }
    }
}

fn render<'a>(nodes: &[Node], frames: &mut Vec<Frame<'a>>, data: &'a HashMap<String, Data>, out: &mut String) {
    for node in nodes {
        match node {
            Node::Text(s) => out.push_str(s),
            Node::Print { key, filters } => {
                let raw = filters.iter().any(|f| matches!(f, Filter::Raw));
                let mut s = match lookup(key, frames, data) {
                    Some(Val::Text(t)) => t,
                    Some(Val::List(l)) => l.len().to_string(),
                    None => String::new(),
                };
                for f in filters {
                    s = match f {
                        Filter::Upper => s.to_ascii_uppercase(),
                        Filter::Or(t) => {
                            if s.is_empty() {
                                t.clone()
                            } else {
                                s
                            }
                        }
                        Filter::Cut(n) => s.chars().take(*n).collect(),
                        Filter::Raw | Filter::Ignore => s,
                    };
                }
                if raw {
                    out.push_str(&s);
                } else {
                    escape_into(&s, out);
                }
            }
            Node::If { neg, key, then, els } => {
                let truth = match lookup(key, frames, data) {
                    Some(Val::Text(t)) => !t.is_empty(),
                    Some(Val::List(l)) => !l.is_empty(),
                    None => false,
                };
                let cond = truth != *neg;
                if cond {
                    render(then, frames, data, out);
                } else {
                    render(els, frames, data, out);
                }
            }
            Node::Each { key, body, els } => match lookup(key, frames, data) {
                Some(Val::List(l)) if !l.is_empty() => {
                    for (i, item) in l.iter().enumerate() {
                        frames.push(Frame { item, index: i + 1 });
                        render(body, frames, data, out);
                        frames.pop();
                    }
                }
                _ => render(els, frames, data, out),
            },
        }
    }
}

fn parse_data_line(line: &str, data: &mut HashMap<String, Data>) {
    if let Some(p) = line.find("[]:") {
        let key = line[..p].trim().to_string();
        let rest = line[p + 3..].trim();
        let items: Vec<Item> = if rest.is_empty() {
            Vec::new()
        } else {
            rest.split('|')
                .map(|it| {
                    let mut m = HashMap::new();
                    for field in it.trim().split(';') {
                        if let Some((k, v)) = field.split_once('=') {
                            m.insert(k.trim().to_string(), v.trim().to_string());
                        }
                    }
                    m
                })
                .collect()
        };
        data.insert(key, Data::List(items));
    } else if let Some(p) = line.find(':') {
        let key = line[..p].trim().to_string();
        let value = line[p + 1..].trim().to_string();
        data.insert(key, Data::Text(value));
    }
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();

    let mut data: HashMap<String, Data> = HashMap::new();
    let mut template_start = input.len();
    let mut offset = 0usize;
    for line in input.split_inclusive('\n') {
        let l = line.trim_end_matches('\n').trim_end_matches('\r');
        if l == "---" {
            template_start = offset + line.len();
            break;
        }
        if !l.trim().is_empty() {
            parse_data_line(l, &mut data);
        }
        offset += line.len();
    }
    let template = &input[template_start..];

    let toks = tokenize(template);
    let mut pos = 0usize;
    let mut nodes = Vec::new();
    while pos < toks.len() {
        let (mut more, _) = parse_nodes(&toks, &mut pos);
        nodes.append(&mut more);
    }

    let mut frames: Vec<Frame> = Vec::new();
    let mut out = String::new();
    render(&nodes, &mut frames, &data, &mut out);
    out.push('\n');
    io::stdout().write_all(out.as_bytes()).unwrap();
}
