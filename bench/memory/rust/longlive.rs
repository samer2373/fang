use std::collections::HashMap;
struct Order { item: i64, qty: i64 }
#[allow(dead_code)] struct Customer { id: i64, name: String, orders: Vec<Order>, vip: bool }
fn main() {
    let mut all: HashMap<i64, Customer> = HashMap::new();
    for i in 0..200000 { all.insert(i * 13, Customer { id: i, name: format!("customer {i}"), orders: vec![], vip: i % 10 == 0 }); }
    let mut s = 77i64;
    for round in 0..1500000 {
        s = (s * 1103515245 + 12345) % 2147483648;
        let c = all.get_mut(&(s / 32 % 200000 * 13)).unwrap();
        if c.orders.len() >= 6 { c.orders = vec![] }
        c.orders.push(Order { item: round, qty: s / 64 % 9 });
    }
    let mut sum = 0; for c in all.values() { for o in &c.orders { sum += o.qty * c.name.len() as i64 + o.item % 7 } }
    println!("{} {sum}", all.len());
}
