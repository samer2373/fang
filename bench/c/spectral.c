#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>
#include <math.h>

enum { THREADS = 1 };

enum { N = 3000 };
static double u[N], v[N], tmp[N];
static const double *src;
static double *dst;
static int transpose;

static void work(size_t id) {
    for (size_t i = id*N/THREADS; i < (id+1)*N/THREADS; i++) {
        double acc[8] = {0};
        for (size_t k = 0; k < N; k += 8)
            for (size_t lane = 0; lane < 8; lane++) {
                double j = (double)k + lane, d = i+j;
                acc[lane] += src[k+lane] / (d*(d+1)*0.5 + (transpose ? j : i) + 1);
            }
        double sum = 0;
        for (size_t j = 0; j < 8; j++) sum += acc[j];
        dst[i] = sum;
    }
}

static void apply(const double *a, double *out, int t) {
    src = a;
    dst = out;
    transpose = t;
    work(0);
}

int main(void) {
    for (size_t i = 0; i < N; i++) u[i] = 1;
    for (int k = 0; k < 10; k++) {
        apply(u, tmp, 0);
        apply(tmp, v, 1);
        apply(v, tmp, 0);
        apply(tmp, u, 1);
    }
    double uv = 0, vv = 0;
    for (size_t i = 0; i < N; i++) {
        uv += u[i]*v[i];
        vv += v[i]*v[i];
    }
    printf("%.9f\n", sqrt(uv/vv));
}
