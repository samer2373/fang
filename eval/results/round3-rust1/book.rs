use std::collections::{BTreeMap, HashMap, VecDeque};
use std::io::{self, BufRead, Write};

struct Order {
    id: String,
    qty: i64,
}

struct Book {
    // price -> orders at that price in time order (front = earliest)
    bids: BTreeMap<i64, VecDeque<Order>>,
    asks: BTreeMap<i64, VecDeque<Order>>,
    // resting order id -> (is_buy, price)
    index: HashMap<String, (bool, i64)>,
}

impl Book {
    fn side_mut(&mut self, is_buy: bool) -> &mut BTreeMap<i64, VecDeque<Order>> {
        if is_buy {
            &mut self.bids
        } else {
            &mut self.asks
        }
    }
}

// Does a resting price level qualify for an incoming order?
fn acceptable(level_price: i64, is_buy: bool, limit: Option<i64>) -> bool {
    match limit {
        None => true,
        Some(p) => {
            if is_buy {
                level_price <= p
            } else {
                level_price >= p
            }
        }
    }
}

fn available(book: &Book, is_buy: bool, limit: Option<i64>) -> i64 {
    let opp = if is_buy { &book.asks } else { &book.bids };
    let mut total = 0i64;
    for (p, lvl) in opp.iter() {
        if acceptable(*p, is_buy, limit) {
            for o in lvl.iter() {
                total += o.qty;
            }
        }
    }
    total
}

fn submit(
    book: &mut Book,
    is_buy: bool,
    id: &str,
    qty: i64,
    price: Option<i64>,
    all: bool,
    out: &mut String,
) {
    if book.index.contains_key(id) {
        out.push_str(&format!("duplicate {}\n", id));
        return;
    }
    if all && available(book, is_buy, price) < qty {
        out.push_str(&format!("killed {}\n", id));
        return;
    }
    let mut rem = qty;
    while rem > 0 {
        let opp = if is_buy { &mut book.asks } else { &mut book.bids };
        let best = if is_buy {
            opp.keys().next().copied()
        } else {
            opp.keys().next_back().copied()
        };
        let best = match best {
            Some(b) => b,
            None => break,
        };
        if !acceptable(best, is_buy, price) {
            break;
        }
        let level = opp.get_mut(&best).unwrap();
        let front = level.front_mut().unwrap();
        let q = rem.min(front.qty);
        out.push_str(&format!("trade {} {} {} {}\n", id, front.id, q, best));
        front.qty -= q;
        rem -= q;
        if front.qty == 0 {
            let done = level.pop_front().unwrap();
            book.index.remove(&done.id);
        }
        if level.is_empty() {
            opp.remove(&best);
        }
    }
    if rem > 0 {
        match price {
            Some(p) => {
                let side = book.side_mut(is_buy);
                side.entry(p)
                    .or_insert_with(VecDeque::new)
                    .push_back(Order { id: id.to_string(), qty: rem });
                book.index.insert(id.to_string(), (is_buy, p));
            }
            None => {
                out.push_str(&format!("unfilled {} {}\n", id, rem));
            }
        }
    }
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut w = io::BufWriter::new(stdout.lock());
    let mut book = Book {
        bids: BTreeMap::new(),
        asks: BTreeMap::new(),
        index: HashMap::new(),
    };
    let mut out = String::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let parts: Vec<&str> = line.split_whitespace().collect();
        if parts.is_empty() {
            continue;
        }
        match parts[0] {
            "buy" | "sell" => {
                let is_buy = parts[0] == "buy";
                let id = parts[1];
                let qty: i64 = parts[2].parse().unwrap();
                let price: Option<i64> = if parts[3] == "market" {
                    None
                } else {
                    Some(parts[3].parse().unwrap())
                };
                let all = parts.get(4).map_or(false, |s| *s == "all");
                submit(&mut book, is_buy, id, qty, price, all, &mut out);
            }
            "cancel" => {
                let id = parts[1];
                match book.index.remove(id) {
                    Some((is_buy, price)) => {
                        let side = book.side_mut(is_buy);
                        let level = side.get_mut(&price).unwrap();
                        let pos = level.iter().position(|o| o.id == id).unwrap();
                        let o = level.remove(pos).unwrap();
                        if level.is_empty() {
                            side.remove(&price);
                        }
                        out.push_str(&format!("cancelled {} {}\n", id, o.qty));
                    }
                    None => out.push_str(&format!("unknown {}\n", id)),
                }
            }
            "change" => {
                let id = parts[1];
                let newq: i64 = parts[2].parse().unwrap();
                match book.index.get(id).copied() {
                    Some((is_buy, price)) => {
                        let side = book.side_mut(is_buy);
                        let level = side.get_mut(&price).unwrap();
                        let pos = level.iter().position(|o| o.id == id).unwrap();
                        let oldq = level[pos].qty;
                        if newq <= 0 {
                            level.remove(pos);
                            if level.is_empty() {
                                side.remove(&price);
                            }
                            book.index.remove(id);
                        } else if newq > oldq {
                            let mut o = level.remove(pos).unwrap();
                            o.qty = newq;
                            level.push_back(o);
                        } else {
                            level[pos].qty = newq;
                        }
                    }
                    None => out.push_str(&format!("unknown {}\n", id)),
                }
            }
            "show" => {
                out.push_str("bids");
                for (p, lvl) in book.bids.iter().rev() {
                    let total: i64 = lvl.iter().map(|o| o.qty).sum();
                    out.push_str(&format!(" {}x{}", p, total));
                }
                out.push('\n');
                out.push_str("asks");
                for (p, lvl) in book.asks.iter() {
                    let total: i64 = lvl.iter().map(|o| o.qty).sum();
                    out.push_str(&format!(" {}x{}", p, total));
                }
                out.push('\n');
            }
            _ => {}
        }
    }
    w.write_all(out.as_bytes()).unwrap();
}
