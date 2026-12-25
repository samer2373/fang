#[derive(Clone, Copy)]
struct Body {
    x: f64,
    y: f64,
    z: f64,
    vx: f64,
    vy: f64,
    vz: f64,
    mass: f64,
}

fn energy(a: &[Body; 5]) -> f64 {
    let mut e = 0.0;
    for i in 0..5 {
        let p = a[i];
        e += 0.5 * p.mass * (p.vx * p.vx + p.vy * p.vy + p.vz * p.vz);
        for j in i + 1..5 {
            let dx = a[i].x - a[j].x;
            let dy = a[i].y - a[j].y;
            let dz = a[i].z - a[j].z;
            let d2 = dx * dx + dy * dy + dz * dz;
            e -= p.mass * a[j].mass / d2.sqrt();
        }
    }
    return e;
}

fn main() {
    let mut a = [
        Body {
            x: 0.0,
            y: 0.0,
            z: 0.0,
            vx: 0.0,
            vy: 0.0,
            vz: 0.0,
            mass: 1.0,
        },
        Body {
            x: 4.84143144246472090,
            y: -1.16032004402742839,
            z: -0.103622044471123109,
            vx: 0.00166007664274403694,
            vy: 0.00769901118419740425,
            vz: -0.0000690460016972063023,
            mass: 0.000954791938424326609,
        },
        Body {
            x: 8.34336671824457987,
            y: 4.12479856412430479,
            z: -0.403523417114321381,
            vx: -0.00276742510726862411,
            vy: 0.00499852801234917238,
            vz: 0.0000230417297573763929,
            mass: 0.000285885980666130812,
        },
        Body {
            x: 12.8943695621391310,
            y: -15.1111514016986312,
            z: -0.223307578892655734,
            vx: 0.00296460137564761618,
            vy: 0.00237847173959480950,
            vz: -0.0000296589568540237556,
            mass: 0.0000436624404335156298,
        },
        Body {
            x: 15.3796971148509165,
            y: -25.9193146099879641,
            z: 0.179258772950371181,
            vx: 0.00268067772490389322,
            vy: 0.00162824170038242295,
            vz: -0.0000951592254519715870,
            mass: 0.0000515138902046611451,
        },
    ];
    let solar = 4.0 * 3.141592653589793 * 3.141592653589793;
    for i in 0..5 {
        a[i].mass *= solar;
        a[i].vx *= 365.24;
        a[i].vy *= 365.24;
        a[i].vz *= 365.24;
    }
    for i in 1..5 {
        a[0].vx -= a[i].vx * a[i].mass;
        a[0].vy -= a[i].vy * a[i].mass;
        a[0].vz -= a[i].vz * a[i].mass;
    }
    a[0].vx /= solar;
    a[0].vy /= solar;
    a[0].vz /= solar;
    println!("{:.9}", energy(&a));
    for _ in 0..20000000 {
        for i in 0..5 {
            for j in i + 1..5 {
                let dx = a[i].x - a[j].x;
                let dy = a[i].y - a[j].y;
                let dz = a[i].z - a[j].z;
                let d2 = dx * dx + dy * dy + dz * dz;
                let mag = 0.01 / (d2 * d2.sqrt());
                let mi = a[i].mass * mag;
                let mj = a[j].mass * mag;
                a[i].vx -= dx * mj;
                a[i].vy -= dy * mj;
                a[i].vz -= dz * mj;
                a[j].vx += dx * mi;
                a[j].vy += dy * mi;
                a[j].vz += dz * mi;
            }
        }
        for i in 0..5 {
            a[i].x += 0.01 * a[i].vx;
            a[i].y += 0.01 * a[i].vy;
            a[i].z += 0.01 * a[i].vz;
        }
    }
    println!("{:.9}", energy(&a));
}
