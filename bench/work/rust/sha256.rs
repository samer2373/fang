const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

fn compress(state: &mut [u32; 8], block: &[u8]) {
    let mut w = [0u32; 64];
    for (x, b) in w.iter_mut().zip(block.chunks_exact(4)) { *x = u32::from_be_bytes(b.try_into().unwrap()); }
    for i in 16..64 {
        let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ w[i - 15] >> 3;
        let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ w[i - 2] >> 10;
        w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
    }
    let mut s = *state;
    for i in 0..64 {
        let s1 = s[4].rotate_right(6) ^ s[4].rotate_right(11) ^ s[4].rotate_right(25);
        let ch = s[4] & s[5] ^ !s[4] & s[6];
        let t1 = s[7].wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
        let s0 = s[0].rotate_right(2) ^ s[0].rotate_right(13) ^ s[0].rotate_right(22);
        let maj = s[0] & s[1] ^ s[0] & s[2] ^ s[1] & s[2];
        s[7] = s[6];
        s[6] = s[5];
        s[5] = s[4];
        s[4] = s[3].wrapping_add(t1);
        s[3] = s[2];
        s[2] = s[1];
        s[1] = s[0];
        s[0] = t1.wrapping_add(s0).wrapping_add(maj);
    }
    for (a, b) in state.iter_mut().zip(s) { *a = a.wrapping_add(b); }
}
fn sha(data: &[u8]) -> String {
    let mut state = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    let blocks = data.chunks_exact(64);
    let mut end = blocks.remainder().to_vec();
    for b in blocks { compress(&mut state, b); }
    end.push(0x80);
    while end.len() % 64 != 56 { end.push(0); }
    end.extend_from_slice(&(data.len() as u64 * 8).to_be_bytes());
    for b in end.chunks_exact(64) { compress(&mut state, b); }
    state.iter().map(|x| format!("{x:08x}")).collect()
}
fn main() {
    println!("{}", sha(b"abc"));
    let mut s = 1i64;
    let mut data = vec![0u8; 50000000];
    for d in data.iter_mut() {
        s = (s * 1103515245 + 12345) % 2147483648;
        *d = (s >> 8) as u8;
    }
    println!("{}", sha(&data));
    println!("{}", sha(&data[..12345677]));
}
