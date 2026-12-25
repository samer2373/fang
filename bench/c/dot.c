#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

enum { THREADS = 1 };

enum { N = 10000000 };
static double a[N], b[N], sums[THREADS];

static void work(size_t id) {
    double acc[8] = {0};
    for (size_t pass = 0; pass < 50; pass++)
        for (size_t i = id*N/THREADS; i < (id+1)*N/THREADS; i += 8)
            for (size_t j = 0; j < 8; j++)
                acc[j] += a[i+j]*b[i+j];
    double total = 0;
    for (size_t i = 0; i < 8; i++) total += acc[i];
    sums[id] = total;
}

int main(void) {
    for (size_t i = 0; i < N; i++) {
        a[i] = i*0.5;
        b[i] = 1.0/(i+1);
    }
    work(0);
    double total = 0;
    for (size_t i = 0; i < THREADS; i++) total += sums[i];
    printf("%.9f\n", total);
}
