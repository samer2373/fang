use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut it = input.split_whitespace().map(|t| t.parse::<i64>().unwrap());
    let h = it.next().unwrap_or(0) as usize;
    let w = it.next().unwrap_or(0) as usize;
    let mut g = vec![vec![0i64; w]; h];
    for r in 0..h {
        for c in 0..w {
            g[r][c] = it.next().unwrap_or(0);
        }
    }

    let mut res: Vec<String> = Vec::new();
    if h > 0 && w > 0 {
        let mut top: i64 = 0;
        let mut bottom: i64 = h as i64 - 1;
        let mut left: i64 = 0;
        let mut right: i64 = w as i64 - 1;
        while top <= bottom && left <= right {
            // top row, left to right
            for c in left..=right {
                res.push(g[top as usize][c as usize].to_string());
            }
            top += 1;
            // right column, top to bottom
            for r in top..=bottom {
                res.push(g[r as usize][right as usize].to_string());
            }
            right -= 1;
            // bottom row, right to left
            if top <= bottom {
                for c in (left..=right).rev() {
                    res.push(g[bottom as usize][c as usize].to_string());
                }
                bottom -= 1;
            }
            // left column, bottom to top
            if left <= right {
                for r in (top..=bottom).rev() {
                    res.push(g[r as usize][left as usize].to_string());
                }
                left += 1;
            }
        }
    }

    let mut out = res.join(" ");
    out.push('\n');
    io::stdout().write_all(out.as_bytes()).unwrap();
}
