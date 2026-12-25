#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

enum { THREADS = 1 };

enum { N = 1000 };
static double a[N*N], b[N*N], c[N*N];

static void work(size_t id) {
    for (size_t i = id*N/THREADS; i < (id+1)*N/THREADS; i++)
        for (size_t k = 0; k < N; k++) {
            double x = a[i*N+k];
            for (size_t j = 0; j < N; j++)
                c[i*N+j] += x*b[k*N+j];
        }
}

int main(void) {
    for (size_t i = 0; i < N; i++)
        for (size_t j = 0; j < N; j++) {
            a[i*N+j] = i*j % 7 + 1;
            b[i*N+j] = (i+j) % 5 - 2.0;
        }
    work(0);
    double sum = 0;
    for (size_t i = 0; i < N*N; i++) sum += c[i];
    printf("%.0f\n%.0f\n", sum, c[123*N+456]);
}
