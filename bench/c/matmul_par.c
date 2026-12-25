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
    run();
    double sum = 0;
    for (size_t i = 0; i < N*N; i++) sum += c[i];
    printf("%.0f\n%.0f\n", sum, c[123*N+456]);
}
