#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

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

#pragma STDC FP_CONTRACT OFF
static uint64_t sums[THREADS];

static void work(size_t id) {
    uint64_t total = 0;
    for (size_t y = id; y < 2000; y += THREADS) {
        double cy = 2.0*y/2000 - 1;
        for (size_t x = 0; x < 2000; x++) {
            double cx = 2.0*x/2000 - 1.5;
            double r = 0, i = 0, rr = 0, ii = 0;
            size_t n = 0;
            while (n < 200 && rr + ii <= 4) {
                i = 2*r*i + cy;
                r = rr - ii + cx;
                rr = r*r;
                ii = i*i;
                n++;
            }
            total += n;
        }
    }
    sums[id] = total;
}

int main(void) {
    run();
    uint64_t total = 0;
    for (size_t i = 0; i < THREADS; i++) total += sums[i];
    printf("%" PRIu64 "\n", total);
}
