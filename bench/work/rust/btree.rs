// An ordered map from i64 to i64: a B-tree whose nodes lie in one Vec.
const ORDER: usize = 8; // a node has at most 2 * ORDER - 1 keys
#[derive(Default)]
struct Node { n: usize, leaf: bool, keys: [i64; 15], vals: [i64; 15], kids: [i32; 16] }
struct Tree { nodes: Vec<Node>, root: usize, len: usize }

impl Node {
    // The first place in the node whose key is not below `key`.
    fn place(&self, key: i64) -> usize {
        let mut i = 0;
        while i < self.n && self.keys[i] < key { i += 1; }
        i
    }
}
impl Tree {
    fn new() -> Tree { Tree { nodes: vec![Node { leaf: true, ..Default::default() }], root: 0, len: 0 } }
    fn get(&self, key: i64) -> Option<i64> {
        let mut at = self.root;
        loop {
            let node = &self.nodes[at];
            let i = node.place(key);
            if i < node.n && node.keys[i] == key { return Some(node.vals[i]); }
            if node.leaf { return None; }
            at = node.kids[i] as usize;
        }
    }
    // Splits the full child `i` of `at`; its middle key moves up.
    fn split(&mut self, at: usize, i: usize) {
        let new = self.nodes.len() as i32;
        let kid = self.nodes[at].kids[i] as usize;
        let left = &mut self.nodes[kid];
        let mut right = Node { n: ORDER - 1, leaf: left.leaf, ..Default::default() };
        right.keys[..ORDER - 1].copy_from_slice(&left.keys[ORDER..]);
        right.vals[..ORDER - 1].copy_from_slice(&left.vals[ORDER..]);
        right.kids[..ORDER].copy_from_slice(&left.kids[ORDER..]);
        left.n = ORDER - 1;
        let (key, val) = (left.keys[ORDER - 1], left.vals[ORDER - 1]);
        let node = &mut self.nodes[at];
        let n = node.n;
        node.keys.copy_within(i..n, i + 1);
        node.vals.copy_within(i..n, i + 1);
        node.kids.copy_within(i + 1..n + 1, i + 2);
        node.keys[i] = key;
        node.vals[i] = val;
        node.kids[i + 1] = new;
        node.n += 1;
        self.nodes.push(right);
    }
    fn set(&mut self, key: i64, val: i64) {
        if self.nodes[self.root].n == 2 * ORDER - 1 {
            let mut top = Node::default();
            top.kids[0] = self.root as i32;
            self.nodes.push(top);
            self.root = self.nodes.len() - 1;
            self.split(self.root, 0);
        }
        let mut at = self.root;
        loop {
            let node = &mut self.nodes[at];
            let mut i = node.place(key);
            if i < node.n && node.keys[i] == key {
                node.vals[i] = val;
                return;
            }
            if node.leaf {
                let n = node.n;
                node.keys.copy_within(i..n, i + 1);
                node.vals.copy_within(i..n, i + 1);
                node.keys[i] = key;
                node.vals[i] = val;
                node.n += 1;
                self.len += 1;
                return;
            }
            let kid = node.kids[i] as usize;
            if self.nodes[kid].n == 2 * ORDER - 1 {
                self.split(at, i);
                let node = &mut self.nodes[at];
                if node.keys[i] == key {
                    node.vals[i] = val;
                    return;
                }
                if node.keys[i] < key { i += 1; }
            }
            at = self.nodes[at].kids[i] as usize;
        }
    }
    // How many keys lie in lo..hi, and the sum of their values.
    fn range(&self, at: usize, lo: i64, hi: i64) -> (i64, i64) {
        let node = &self.nodes[at];
        let (mut count, mut sum) = (0, 0);
        let mut i = node.place(lo);
        loop {
            if !node.leaf {
                let (c, s) = self.range(node.kids[i] as usize, lo, hi);
                count += c;
                sum += s;
            }
            if i >= node.n || node.keys[i] >= hi { return (count, sum); }
            count += 1;
            sum += node.vals[i];
            i += 1;
        }
    }
}

fn main() {
    let mut t = Tree::new();
    let mut s = 3i64;
    for i in 0..1000000 {
        s = (s * 1103515245 + 12345) % 2147483648;
        t.set((s >> 8) % 4000000, i);
    }
    let (mut found, mut sum) = (0, 0);
    for _ in 0..1000000 {
        s = (s * 1103515245 + 12345) % 2147483648;
        if let Some(v) = t.get((s >> 8) % 4000000) {
            found += 1;
            sum += v;
        }
    }
    println!("{} {} {found} {sum}", t.len, t.nodes.len());
    let (mut count, mut sum) = (0, 0);
    for i in 0..2000 {
        let (c, v) = t.range(t.root, i * 1900, i * 1900 + 20000);
        count += c;
        sum += v;
    }
    println!("{count} {sum}");
}
