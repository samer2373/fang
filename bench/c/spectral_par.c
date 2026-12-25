#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>
#include <math.h>

#include <pthread.h>
enum { THREADS = 16 };
static void work(size_t id);

static void *worker(void *arg) {
    work(*(size_t *)arg);
    return NULL;
}

static void run(void) {
    pthread_t threads[THREADS];
    size_t ids[THREADS];
    for (size_t i = 1; i < THREADS; i++) {
        ids[i] = i;
        if (pthread_create(&threads[i], NULL, worker, &ids[i])) abort();
    }
    work(0);
    for (size_t i = 1; i < THREADS; i++)
        if (pthread_join(threads[i], NULL)) abort();
}

enum { N = 3000 };
static double u[N], v[N], tmp[N];
static pthread_barrier_t phase;

static void apply(size_t id, const double *src, double *dst, int transpose) {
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
    pthread_barrier_wait(&phase);
}

static void work(size_t id) {
    for (int k = 0; k < 10; k++) {
        apply(id, u, tmp, 0);
        apply(id, tmp, v, 1);
        apply(id, v, tmp, 0);
        apply(id, tmp, u, 1);
    }
}

int main(void) {
    for (size_t i = 0; i < N; i++) u[i] = 1;
    if (pthread_barrier_init(&phase, NULL, THREADS)) return 1;
    run();
    pthread_barrier_destroy(&phase);
    double uv = 0, vv = 0;
    for (size_t i = 0; i < N; i++) {
        uv += u[i]*v[i];
        vv += v[i]*v[i];
    }
    printf("%.9f\n", sqrt(uv/vv));
}
