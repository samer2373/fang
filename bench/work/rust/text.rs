struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}

const LETTER: &str = r#"Dear [title] [name],

thank you for your order number [order]. We have sent [count] pieces of "[item]" to [city] today.
If [item] is not what you expected, [name], write to us within [days] days and name the number [order].

with kind regards, the people of [shop]
"#;

// Each word with a capital letter at its beginning.
fn title_case(s: &str) -> String {
    let mut out = String::new();
    for (i, w) in s.split(' ').enumerate() {
        if i > 0 { out.push(' '); }
        if !w.is_empty() {
            out.push_str(&w[..1].to_ascii_uppercase());
            out.push_str(&w[1..]);
        }
    }
    out
}

fn main() {
    let names = ["anna maria berg", "li wei", "omar haddad", "jean luc petit", "eva lind", "tom de vries"];
    let items = ["garden chair", "blue lamp", "set of knives", "wool blanket", "tea pot"];
    let cities = ["lisbon", "new york", "den haag", "kyoto", "buenos aires"];
    let mut r = Random { s: 7 };
    let (mut total, mut h, mut longest) = (0, 0i64, 0);
    let mut page: Vec<String> = Vec::new();
    for i in 0..400000 {
        let item = items[r.next(5) as usize];
        let letter = LETTER
            .replace("[title]", if r.next(2) == 0 { "Ms" } else { "Mr" })
            .replace("[name]", &title_case(names[r.next(6) as usize]))
            .replace("[order]", &(i + 1000).to_string())
            .replace("[count]", &(r.next(20) + 1).to_string())
            .replace("[item]", item)
            .replace("[city]", &title_case(cities[r.next(5) as usize]))
            .replace("[days]", &(r.next(30) + 7).to_string())
            .replace("[shop]", "Corner & Sons");
        let lines: Vec<&str> = letter.trim().split('\n').collect();
        longest = longest.max(lines[2].len());
        page.push(lines.join("<br>"));
        if page.len() == 100 {
            let all = page.join("\n");
            total += all.len();
            h = all.bytes().fold(h, |h, c| (h * 31 + c as i64) % 1000000007);
            page.clear();
        }
    }
    println!("{total} {longest} {h}");
}
