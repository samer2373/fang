struct Random { s: i64 }
impl Random {
    fn float(&mut self) -> f64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) as f64 / 4194304.0 - 1.0
    }
}
// a = L * U in place, with rows swapped; gives the order of the rows, or None if the matrix is singular.
fn factor(a: &mut [f64], n: usize) -> Option<Vec<usize>> {
    let mut order: Vec<usize> = (0..n).collect();
    for k in 0..n {
        let mut p = k;
        for i in k + 1..n { if a[i * n + k].abs() > a[p * n + k].abs() { p = i; } }
        if a[p * n + k] == 0.0 { return None; }
        if p != k {
            for j in 0..n { a.swap(k * n + j, p * n + j); }
            order.swap(k, p);
        }
        let (top, rest) = a.split_at_mut((k + 1) * n);
        let pivot = &top[k * n..];
        for row in rest.chunks_exact_mut(n) {
            let f = row[k] / pivot[k];
            row[k] = f;
            for (x, y) in row[k + 1..].iter_mut().zip(&pivot[k + 1..]) { *x -= f * y; }
        }
    }
    Some(order)
}
fn solve(lu: &[f64], order: &[usize], b: &[f64]) -> Vec<f64> {
    let n = b.len();
    let mut x = vec![0.0; n];
    for i in 0..n {
        let mut s = b[order[i]];
        for (l, x) in lu[i * n..i * n + i].iter().zip(&x) { s -= l * x; }
        x[i] = s;
    }
    for i in (0..n).rev() {
        let row = &lu[i * n..(i + 1) * n];
        let mut s = x[i];
        for (u, x) in row[i + 1..].iter().zip(&x[i + 1..]) { s -= u * x; }
        x[i] = s / row[i];
    }
    x
}
fn main() {
    let n = 1400;
    let mut r = Random { s: 8 };
    let a: Vec<f64> = (0..n * n).map(|_| r.float()).collect();
    let mut b: Vec<f64> = (0..n).map(|_| r.float()).collect();
    let mut lu = a.clone();
    let Some(order) = factor(&mut lu, n) else {
        println!("singular");
        return;
    };
    let (mut total, mut worst) = (0.0, 0.0f64);
    for round in 0..20 {
        let x = solve(&lu, &order, &b);
        for (row, b) in a.chunks_exact(n).zip(&b) {
            let mut s = -b;
            for (a, x) in row.iter().zip(&x) { s += a * x; }
            worst = worst.max(s.abs());
        }
        for v in &x { total += v; }
        b[round] += 1.0;
    }
    println!("{total:.6} {}", worst < 0.00000001);
}
