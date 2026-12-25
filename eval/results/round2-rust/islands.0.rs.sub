use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let grid: Vec<Vec<u8>> = input
        .lines()
        .map(|l| l.trim().as_bytes().to_vec())
        .filter(|r| !r.is_empty())
        .collect();
    let h = grid.len();

    let mut seen: Vec<Vec<bool>> = grid.iter().map(|row| vec![false; row.len()]).collect();
    let dirs: [(i64, i64); 4] = [(-1, 0), (1, 0), (0, -1), (0, 1)];
    let mut count: u64 = 0;
    let mut largest: u64 = 0;

    for r in 0..h {
        for c in 0..grid[r].len() {
            if grid[r][c] != b'#' || seen[r][c] {
                continue;
            }
            count += 1;
            let mut size: u64 = 0;
            let mut stack: Vec<(usize, usize)> = vec![(r, c)];
            seen[r][c] = true;
            while let Some((cr, cc)) = stack.pop() {
                size += 1;
                for &(dr, dc) in dirs.iter() {
                    let nr = cr as i64 + dr;
                    let nc = cc as i64 + dc;
                    if nr < 0 || nc < 0 {
                        continue;
                    }
                    let (nr, nc) = (nr as usize, nc as usize);
                    if nr >= h || nc >= grid[nr].len() {
                        continue;
                    }
                    if grid[nr][nc] == b'#' && !seen[nr][nc] {
                        seen[nr][nc] = true;
                        stack.push((nr, nc));
                    }
                }
            }
            if size > largest {
                largest = size;
            }
        }
    }

    let out = format!("{} {}\n", count, largest);
    io::stdout().write_all(out.as_bytes()).unwrap();
}
