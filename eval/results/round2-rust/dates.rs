use std::io::{self, Read, Write};

// Days since 1970-01-01 for a proleptic Gregorian date.
fn days_from_civil(y: i64, m: i64, d: i64) -> i64 {
    let y = if m <= 2 { y - 1 } else { y };
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let mp = if m > 2 { m - 3 } else { m + 9 };
    let doy = (153 * mp + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146097 + doe - 719468
}

fn parse_date(s: &str) -> i64 {
    let p: Vec<i64> = s.split('-').map(|x| x.parse::<i64>().unwrap()).collect();
    days_from_civil(p[0], p[1], p[2])
}

fn main() {
    let names = [
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ];
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut out = String::new();
    for line in input.lines() {
        let toks: Vec<&str> = line.split_whitespace().collect();
        if toks.len() < 2 {
            continue;
        }
        let d1 = parse_date(toks[0]);
        let d2 = parse_date(toks[1]);
        // 1970-01-01 (day 0) was a Thursday, which is index 4 in `names`.
        let wd = (d2 + 4).rem_euclid(7) as usize;
        out.push_str(&format!("{} {}\n", d2 - d1, names[wd]));
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
