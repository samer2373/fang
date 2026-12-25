use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let grid: Vec<Vec<u8>> = input
        .lines()
        .map(|l| l.trim().as_bytes().to_vec())
        .filter(|r| !r.is_empty())
        .collect();
    let h = grid.len() as i64;

    let mut out = String::new();
    for r in 0..grid.len() {
        for c in 0..grid[r].len() {
            if grid[r][c] == b'*' {
                out.push('*');
                continue;
            }
            let mut cnt: u8 = 0;
            for dr in -1i64..=1 {
                for dc in -1i64..=1 {
                    if dr == 0 && dc == 0 {
                        continue;
                    }
                    let nr = r as i64 + dr;
                    let nc = c as i64 + dc;
                    if nr < 0 || nr >= h {
                        continue;
                    }
                    let row = &grid[nr as usize];
                    if nc < 0 || nc >= row.len() as i64 {
                        continue;
                    }
                    if row[nc as usize] == b'*' {
                        cnt += 1;
                    }
                }
            }
            if cnt == 0 {
                out.push('.');
            } else {
                out.push((b'0' + cnt) as char);
            }
        }
        out.push('\n');
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
