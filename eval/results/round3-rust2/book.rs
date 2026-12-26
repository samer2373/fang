use std::collections::{BTreeMap, HashMap, VecDeque};
use std::io::{self, BufRead, Write};

struct Order {
    id: String,
    qty: i64,
}

struct Book {
    // price -> orders at that price in time priority (front = earliest)
    bids: BTreeMap<i64, VecDeque<Order>>,
    asks: BTreeMap<i64, VecDeque<Order>>,
    // resting order id -> (is_bid, price)
    index: HashMap<String, (bool, i64)>,
}

fn crosses(price: i64, limit: Option<i64>, is_buy: bool) -> bool {
    match limit {
        None => true,
        Some(p) => {
            if is_buy {
                price <= p
            } else {
                price >= p
            }
        }
    }
}

impl Book {
    fn new() -> Book {
        Book {
            bids: BTreeMap::new(),
            asks: BTreeMap::new(),
            index: HashMap::new(),
        }
    }

    fn submit(&mut self, is_buy: bool, id: &str, qty: i64, limit: Option<i64>, all: bool, out: &mut String) {
        if self.index.contains_key(id) {
            out.push_str(&format!("duplicate {}\n", id));
            return;
        }
        if all {
            let mut avail: i64 = 0;
            let book = if is_buy { &self.asks } else { &self.bids };
            for (&price, level) in book.iter() {
                if crosses(price, limit, is_buy) {
                    for o in level.iter() {
                        avail += o.qty;
                    }
                }
            }
            if avail < qty {
                out.push_str(&format!("killed {}\n", id));
                return;
            }
        }
        let mut rem = qty;
        while rem > 0 {
            let best: Option<i64> = if is_buy {
                self.asks.keys().next().copied().filter(|&p| crosses(p, limit, true))
            } else {
                self.bids.keys().next_back().copied().filter(|&p| crosses(p, limit, false))
            };
            let price = match best {
                Some(p) => p,
                None => break,
            };
            let book = if is_buy { &mut self.asks } else { &mut self.bids };
            let level = book.get_mut(&price).unwrap();
            let front = level.front_mut().unwrap();
            let t = rem.min(front.qty);
            out.push_str(&format!("trade {} {} {} {}\n", id, front.id, t, price));
            front.qty -= t;
            rem -= t;
            if front.qty == 0 {
                let done = level.pop_front().unwrap();
                self.index.remove(&done.id);
            }
            if level.is_empty() {
                book.remove(&price);
            }
        }
        if rem > 0 {
            match limit {
                None => out.push_str(&format!("unfilled {} {}\n", id, rem)),
                Some(p) => {
                    let book = if is_buy { &mut self.bids } else { &mut self.asks };
                    book.entry(p)
                        .or_insert_with(VecDeque::new)
                        .push_back(Order { id: id.to_string(), qty: rem });
                    self.index.insert(id.to_string(), (is_buy, p));
                }
            }
        }
    }

    fn cancel(&mut self, id: &str, out: &mut String) {
        match self.index.remove(id) {
            None => out.push_str(&format!("unknown {}\n", id)),
            Some((is_bid, price)) => {
                let book = if is_bid { &mut self.bids } else { &mut self.asks };
                let level = book.get_mut(&price).unwrap();
                let pos = level.iter().position(|o| o.id.as_str() == id).unwrap();
                let o = level.remove(pos).unwrap();
                if level.is_empty() {
                    book.remove(&price);
                }
                out.push_str(&format!("cancelled {} {}\n", id, o.qty));
            }
        }
    }

    fn change(&mut self, id: &str, newqty: i64, out: &mut String) {
        match self.index.get(id).copied() {
            None => out.push_str(&format!("unknown {}\n", id)),
            Some((is_bid, price)) => {
                let book = if is_bid { &mut self.bids } else { &mut self.asks };
                let level = book.get_mut(&price).unwrap();
                let pos = level.iter().position(|o| o.id.as_str() == id).unwrap();
                if newqty > level[pos].qty {
                    let mut o = level.remove(pos).unwrap();
                    o.qty = newqty;
                    level.push_back(o);
                } else {
                    level[pos].qty = newqty;
                }
            }
        }
    }

    fn show(&self, out: &mut String) {
        out.push_str("bids");
        for (price, level) in self.bids.iter().rev() {
            let total: i64 = level.iter().map(|o| o.qty).sum();
            out.push_str(&format!(" {}x{}", price, total));
        }
        out.push('\n');
        out.push_str("asks");
        for (price, level) in self.asks.iter() {
            let total: i64 = level.iter().map(|o| o.qty).sum();
            out.push_str(&format!(" {}x{}", price, total));
        }
        out.push('\n');
    }
}

fn main() {
    let stdin = io::stdin();
    let mut book = Book::new();
    let mut out = String::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let t: Vec<&str> = line.split_whitespace().collect();
        if t.is_empty() {
            continue;
        }
        match t[0] {
            "buy" | "sell" => {
                let is_buy = t[0] == "buy";
                let id = t[1];
                let qty: i64 = t[2].parse().unwrap();
                let limit: Option<i64> = if t[3] == "market" {
                    None
                } else {
                    Some(t[3].parse().unwrap())
                };
                let all = t.get(4).map_or(false, |s| *s == "all");
                book.submit(is_buy, id, qty, limit, all, &mut out);
            }
            "cancel" => book.cancel(t[1], &mut out),
            "change" => {
                let qty: i64 = t[2].parse().unwrap();
                book.change(t[1], qty, &mut out);
            }
            "show" => book.show(&mut out),
            _ => {}
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
