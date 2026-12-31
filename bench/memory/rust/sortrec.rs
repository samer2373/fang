struct Person { name: String, city: &'static str, age: i32, pay: f64 }
fn main() {
    let cities = ["Oslo", "Rome", "Paris", "Lima", "Cairo", "Quito", "Delhi"];
    let mut people: Vec<Person> = vec![]; let mut s = 99i64;
    for _ in 0..500000 {
        s = (s * 1103515245 + 12345) % 2147483648;
        people.push(Person { name: format!("p{}", s / 64 % 100000), city: cities[(s / 128 % 7) as usize], age: (s / 1024 % 80) as i32, pay: (s / 4096 % 10000) as f64 / 4.0 });
    }
    people.sort_by(|a, b| a.city.cmp(b.city).then(b.age.cmp(&a.age)).then_with(|| a.name.cmp(&b.name)));
    println!("{} {} {}", people[0].name, people[250000].name, people[499999].name);
    people.sort_by(|a, b| a.pay.total_cmp(&b.pay).then_with(|| a.name.cmp(&b.name)));
    println!("{} {} {}", people[0].name, people[250000].name, people[499999].name);
}
