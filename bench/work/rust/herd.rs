// Animals on a meadow. Each has genes that say where it goes; children get a copy with one change.
struct Random { s: i64 }
impl Random {
    fn next(&mut self, n: i64) -> i64 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) % n
    }
}
struct Animal { x: i64, y: i64, energy: i64, age: i64, genes: Vec<u8> }
const SIZE: i64 = 512;

fn child(parent: &mut Animal, r: &mut Random) -> Animal {
    parent.energy /= 2;
    let mut genes = parent.genes.clone();
    if r.next(8) == 0 && genes.len() < 40 {
        genes.push(r.next(4) as u8);
    } else {
        let gene = r.next(4) as u8;
        genes[r.next(parent.genes.len() as i64) as usize] = gene;
    }
    Animal { x: parent.x, y: parent.y, energy: parent.energy, age: 0, genes }
}

fn main() {
    let mut r = Random { s: 5 };
    let mut grass = vec![20i64; (SIZE * SIZE) as usize];
    let mut herd: Vec<Animal> = Vec::new();
    for _ in 0..20000 {
        let n = 8 + r.next(8);
        let genes = (0..n).map(|_| r.next(4) as u8).collect();
        herd.push(Animal { x: r.next(SIZE), y: r.next(SIZE), energy: 50, age: 0, genes });
    }
    let (mut born, mut died, mut most) = (0, 0, 0);
    for _ in 0..800 {
        for _ in 0..3000 {
            let at = (r.next(SIZE) * SIZE + r.next(SIZE)) as usize;
            grass[at] = (grass[at] + 20).min(60);
        }
        for i in 0..herd.len() {
            let a = &mut herd[i];
            match a.genes[a.age as usize % a.genes.len()] {
                0 => a.x = (a.x + 1) % SIZE,
                1 => a.x = (a.x + SIZE - 1) % SIZE,
                2 => a.y = (a.y + 1) % SIZE,
                _ => a.y = (a.y + SIZE - 1) % SIZE,
            }
            a.age += 1;
            let at = (a.y * SIZE + a.x) as usize;
            let bite = grass[at].min(10);
            grass[at] -= bite;
            a.energy += bite - 2;
            if a.energy > 100 {
                let c = child(a, &mut r);
                herd.push(c);
                born += 1;
            }
        }
        let before = herd.len();
        herd.retain(|a| a.energy > 0 && a.age < 300);
        died += before - herd.len();
        most = most.max(herd.len());
    }
    let mut h = 0i64;
    for a in &herd {
        h = (h * 31 + a.x * SIZE + a.y + a.energy) % 1000000007;
        for &g in &a.genes { h = (h * 31 + g as i64) % 1000000007; }
    }
    println!("{} {born} {died} {most} {h}", herd.len());
}
