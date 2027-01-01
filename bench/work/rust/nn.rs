// A network with one hidden layer, trained one example at a time. Weights of a layer lie in one Vec, a row for each input.
struct Random { s: i64 }
impl Random {
    fn float(&mut self) -> f32 {
        self.s = (self.s * 1103515245 + 12345) % 2147483648;
        (self.s >> 8) as f32 / 4194304.0 - 1.0
    }
}
struct Layer { outs: usize, weights: Vec<f32>, bias: Vec<f32> }

impl Layer {
    fn new(ins: usize, outs: usize, r: &mut Random) -> Layer {
        Layer { outs, weights: (0..ins * outs).map(|_| r.float() * 0.1).collect(), bias: vec![0.0; outs] }
    }
    fn forward(&self, x: &[f32], out: &mut [f32]) {
        out.copy_from_slice(&self.bias);
        for (row, v) in self.weights.chunks_exact(self.outs).zip(x) {
            for (o, w) in out.iter_mut().zip(row) { *o += v * w; }
        }
    }
    // `err` is what each output should change by; `out` gets the same for the inputs.
    fn back(&self, err: &[f32], out: &mut [f32]) {
        for (row, o) in self.weights.chunks_exact(self.outs).zip(out) {
            let mut sum = 0.0;
            for (w, e) in row.iter().zip(err) { sum += w * e; }
            *o = sum;
        }
    }
    fn learn(&mut self, x: &[f32], err: &[f32], rate: f32) {
        for (row, x) in self.weights.chunks_exact_mut(self.outs).zip(x) {
            let v = x * rate;
            for (w, e) in row.iter_mut().zip(err) { *w += v * e; }
        }
        for (b, e) in self.bias.iter_mut().zip(err) { *b += e * rate; }
    }
}
fn best(x: &[f32]) -> usize {
    let mut at = 0;
    for i in 0..x.len() { if x[i] > x[at] { at = i; } }
    at
}

fn main() {
    let (ins, hidden, outs, count) = (128, 96, 10, 2000);
    let mut r = Random { s: 31 };
    let teacher = Layer::new(ins, outs, &mut r);
    let data: Vec<f32> = (0..count * ins).map(|_| r.float()).collect();
    let mut out = vec![0.0; outs];
    let labels: Vec<usize> = data
        .chunks_exact(ins)
        .map(|x| {
            teacher.forward(x, &mut out);
            best(&out)
        })
        .collect();
    let mut first = Layer::new(ins, hidden, &mut r);
    let mut second = Layer::new(hidden, outs, &mut r);
    let mut mid = vec![0.0f32; hidden];
    let mut err = vec![0.0; outs];
    let mut mid_err = vec![0.0; hidden];
    let mut loss = 0.0f32;
    let mut right = 0;
    for _ in 0..90 {
        loss = 0.0;
        right = 0;
        for (x, &label) in data.chunks_exact(ins).zip(&labels) {
            first.forward(x, &mut mid);
            for m in mid.iter_mut() { *m = m.max(0.0); }
            second.forward(&mid, &mut out);
            if best(&out) == label { right += 1; }
            for j in 0..outs {
                let want = if j == label { 1.0 } else { 0.0 };
                err[j] = want - out[j];
                loss += err[j] * err[j];
            }
            second.back(&err, &mut mid_err);
            second.learn(&mid, &err, 0.01);
            for (e, &m) in mid_err.iter_mut().zip(&mid) { if m <= 0.0 { *e = 0.0; } }
            first.learn(x, &mid_err, 0.01);
        }
    }
    println!("{:.5} {right}", loss / count as f32);
}
