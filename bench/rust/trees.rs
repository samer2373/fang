type Node = [usize; 2];
fn build(a: &mut Vec<Node>, d: usize) -> usize {
    let node = if d == 0 {
        [0; 2]
    } else {
        [build(a, d - 1), build(a, d - 1)]
    };
    a.push(node);
    a.len()
}
fn count(a: &[Node], i: usize) -> usize {
    let [l, r] = a[i - 1];
    if l == 0 {
        1
    } else {
        1 + count(a, l) + count(a, r)
    }
}
fn main() {
    let mut a = Vec::with_capacity(1 << 19);
    let mut n = 0;
    for _ in 0..200 {
        let root = build(&mut a, 18);
        n += count(&a, root);
        a.clear()
    }
    println!("{n}")
}
