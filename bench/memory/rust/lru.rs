use std::collections::HashMap;
#[derive(Default)] struct Node { key: i64, value: String, prev: usize, next: usize }
struct Lru { at: HashMap<i64, usize>, nodes: Vec<Node>, cap: usize }
impl Lru {
    fn unlink(&mut self, i: usize) { let (p, n) = (self.nodes[i].prev, self.nodes[i].next); self.nodes[p].next = n; self.nodes[n].prev = p; }
    fn front(&mut self, i: usize) { let n = self.nodes[0].next; self.nodes[i].prev = 0; self.nodes[i].next = n; self.nodes[n].prev = i; self.nodes[0].next = i; }
    fn get(&mut self, key: i64) -> Option<&str> { let i = *self.at.get(&key)?; self.unlink(i); self.front(i); Some(&self.nodes[i].value) }
    fn put(&mut self, key: i64, value: String) {
        let mut i = self.nodes.len();
        if i > self.cap { i = self.nodes[0].prev; self.unlink(i); let k = self.nodes[i].key; self.at.remove(&k); self.nodes[i].key = key; self.nodes[i].value = value; }
        else { self.nodes.push(Node { key, value, prev: 0, next: 0 }); }
        self.at.insert(key, i); self.front(i);
    }
}
fn main() {
    let mut c = Lru { at: HashMap::new(), nodes: vec![Node::default()], cap: 50000 };
    let (mut s, mut hits, mut sum) = (12345i64, 0, 0);
    for i in 0..3000000 {
        s = (s * 1103515245 + 12345) % 2147483648;
        let a = s / 7 % 100000; let key = a * a / 60000;
        if let Some(v) = c.get(key) { hits += 1; sum += v.len(); } else { c.put(key, format!("value of {key} made at {i}")); }
    }
    println!("{hits} {sum} {}", c.nodes.len());
}
