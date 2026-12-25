use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let line = input.lines().next().unwrap_or("").trim();

    // Each stack entry is (repeat count of the open group, text collected inside it).
    let mut stack: Vec<(usize, String)> = vec![(1, String::new())];
    let mut num: usize = 0;
    for c in line.chars() {
        if c.is_ascii_digit() {
            num = num * 10 + (c as u8 - b'0') as usize;
        } else if c == '[' {
            stack.push((num, String::new()));
            num = 0;
        } else if c == ']' {
            let (rep, buf) = stack.pop().unwrap();
            let expanded = buf.repeat(rep);
            stack.last_mut().unwrap().1.push_str(&expanded);
        } else {
            stack.last_mut().unwrap().1.push(c);
        }
    }
    let result = &stack[0].1;
    let mut out = String::new();
    out.push_str(result);
    out.push('\n');
    io::stdout().write_all(out.as_bytes()).unwrap();
}
