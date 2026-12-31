use std::fmt::Write;
fn main() {
    let mut html = String::from("<table>\n"); let mut b = String::new();
    for i in 0..400000i64 {
        html += &format!("<tr><td>{i}</td><td>{}</td><td>row {i}</td></tr>\n", i * 7 % 1000);
        b.push_str("line "); write!(b, "{i}").unwrap(); b.push('\n');
    }
    html += "</table>";
    let up = html.replace("<td>", "<th>").to_uppercase();
    println!("{} {} {} {}", html.len(), b.len(), up.len(), up.find("ROW 399999").unwrap());
}
