// Separable blur over an RGB image; the edges repeat the last pixel.
const WEIGHTS: [u32; 9] = [1, 8, 28, 56, 70, 56, 28, 8, 1]; // together 256
struct Image { w: usize, h: usize, pixels: Vec<u8> }

fn across(src: &Image, dst: &mut Image) {
    let line = src.w * 3;
    let mut wide = vec![0u8; line + 24]; // one row with four pixels more on each side
    for (row, out) in src.pixels.chunks_exact(line).zip(dst.pixels.chunks_exact_mut(line)) {
        for k in 0..12 {
            wide[k] = row[k % 3];
            wide[line + 12 + k] = row[line - 3 + k % 3];
        }
        wide[12..12 + line].copy_from_slice(row);
        for i in 0..line {
            let mut sum = 128;
            for k in 0..9 { sum += WEIGHTS[k] * wide[i + k * 3] as u32; }
            out[i] = (sum >> 8) as u8;
        }
    }
}
fn down(src: &Image, dst: &mut Image) {
    let line = src.w * 3;
    let mut sums = vec![0u32; line];
    for (y, out) in dst.pixels.chunks_exact_mut(line).enumerate() {
        sums.fill(128);
        for (k, weight) in WEIGHTS.iter().enumerate() {
            let from = (y + k).saturating_sub(4).min(src.h - 1);
            let row = &src.pixels[from * line..(from + 1) * line];
            for (s, &p) in sums.iter_mut().zip(row) { *s += weight * p as u32; }
        }
        for (o, &s) in out.iter_mut().zip(&sums) { *o = (s >> 8) as u8; }
    }
}
fn main() {
    let (w, h) = (2400, 1600);
    let mut a = Image { w, h, pixels: vec![0; w * h * 3] };
    let mut b = Image { w, h, pixels: vec![0; w * h * 3] };
    let mut s = 21i64;
    for p in a.pixels.iter_mut() {
        s = (s * 1103515245 + 12345) % 2147483648;
        *p = (s >> 12) as u8;
    }
    for _ in 0..16 {
        across(&a, &mut b);
        down(&b, &mut a);
    }
    let hash = a.pixels.iter().fold(0i64, |h, &p| (h * 31 + p as i64) % 1000000007);
    println!("{} {} {hash}", a.pixels[0], a.pixels[a.pixels.len() / 2]);
}
