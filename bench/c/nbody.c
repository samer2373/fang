#include <math.h>
#include <stdio.h>

typedef struct { double x, y, z, vx, vy, vz, mass; } Body;

static double energy(const Body a[5]) {
    double e = 0.0;
    for (int i = 0; i < 5; i++) {
        Body p = a[i];
        e += 0.5*p.mass*(p.vx*p.vx + p.vy*p.vy + p.vz*p.vz);
        for (int j = i+1; j < 5; j++) {
            double dx = a[i].x - a[j].x;
            double dy = a[i].y - a[j].y;
            double dz = a[i].z - a[j].z;
            double d2 = dx*dx + dy*dy + dz*dz;
            e -= p.mass*a[j].mass / sqrt(d2);
        }
    }
    return e;
}

int main(void) {
    Body a[5] = {
        {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0},
        {4.84143144246472090, -1.16032004402742839, -0.103622044471123109, 0.00166007664274403694, 0.00769901118419740425, -0.0000690460016972063023, 0.000954791938424326609},
        {8.34336671824457987, 4.12479856412430479, -0.403523417114321381, -0.00276742510726862411, 0.00499852801234917238, 0.0000230417297573763929, 0.000285885980666130812},
        {12.8943695621391310, -15.1111514016986312, -0.223307578892655734, 0.00296460137564761618, 0.00237847173959480950, -0.0000296589568540237556, 0.0000436624404335156298},
        {15.3796971148509165, -25.9193146099879641, 0.179258772950371181, 0.00268067772490389322, 0.00162824170038242295, -0.0000951592254519715870, 0.0000515138902046611451}
    };
    double solar = 4.0 * 3.141592653589793 * 3.141592653589793;
    for (int i = 0; i < 5; i++) {
        a[i].mass *= solar;
        a[i].vx *= 365.24;
        a[i].vy *= 365.24;
        a[i].vz *= 365.24;
    }
    for (int i = 1; i < 5; i++) {
        a[0].vx -= a[i].vx * a[i].mass;
        a[0].vy -= a[i].vy * a[i].mass;
        a[0].vz -= a[i].vz * a[i].mass;
    }
    a[0].vx /= solar;
    a[0].vy /= solar;
    a[0].vz /= solar;
    printf("%.9f\n", energy(a));
    for (int step = 0; step < 20000000; step++) {
        for (int i = 0; i < 5; i++) {
            for (int j = i+1; j < 5; j++) {
                double dx = a[i].x - a[j].x;
                double dy = a[i].y - a[j].y;
                double dz = a[i].z - a[j].z;
                double d2 = dx*dx + dy*dy + dz*dz;
                double mag = 0.01 / (d2 * sqrt(d2));
                double mi = a[i].mass * mag;
                double mj = a[j].mass * mag;
                a[i].vx -= dx * mj;
                a[i].vy -= dy * mj;
                a[i].vz -= dz * mj;
                a[j].vx += dx * mi;
                a[j].vy += dy * mi;
                a[j].vz += dz * mi;
            }
        }
        for (int i = 0; i < 5; i++) {
            a[i].x += 0.01 * a[i].vx;
            a[i].y += 0.01 * a[i].vy;
            a[i].z += 0.01 * a[i].vz;
        }
    }
    printf("%.9f\n", energy(a));
}
