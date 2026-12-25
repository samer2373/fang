#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

enum { THREADS = 1 };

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
    work(0);
    uint64_t total = 0;
    for (size_t i = 0; i < THREADS; i++) total += sums[i];
    printf("%" PRIu64 "\n", total);
}
