use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut tok = input.split_ascii_whitespace();
    let h: usize = tok.next().unwrap().parse().unwrap();
    let w: usize = tok.next().unwrap().parse().unwrap();
    let n: usize = tok.next().unwrap().parse().unwrap();
    let mut grid: Vec<Vec<bool>> = Vec::with_capacity(h);
    for _ in 0..h {
        let s = tok.next().unwrap_or("");
        let row: Vec<bool> = (0..w).map(|c| s.as_bytes().get(c) == Some(&b'#')).collect();
        grid.push(row);
    }
    for _ in 0..n {
        let mut next = vec![vec![false; w]; h];
        for r in 0..h {
            for c in 0..w {
                let mut cnt = 0;
                for dr in -1i64..=1 {
                    for dc in -1i64..=1 {
                        if dr == 0 && dc == 0 {
                            continue;
                        }
                        let rr = (r as i64 + dr).rem_euclid(h as i64) as usize;
                        let cc = (c as i64 + dc).rem_euclid(w as i64) as usize;
                        if grid[rr][cc] {
                            cnt += 1;
                        }
                    }
                }
                next[r][c] = matches!((grid[r][c], cnt), (true, 2) | (_, 3));
            }
        }
        grid = next;
    }
    let mut out = String::new();
    for row in &grid {
        let line: String = row.iter().map(|&b| if b { '#' } else { '.' }).collect();
        out.push_str(&line);
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
