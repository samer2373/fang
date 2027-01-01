#include <inttypes.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

enum { COUNT = 1000 };
static int64_t out[COUNT];
static atomic_int next_item;

static int64_t next_random(int64_t *s, int64_t n) {
    *s = (*s * 1103515245 + 12345) % 2147483648;
    return (*s >> 8) % n;
}
// The most value that fits into a knapsack; the size of the problem depends very much on `seed`.
static int64_t knapsack(int64_t seed) {
    int64_t s = seed * 7919 + 1;
    for (int i = 0; i < 5; i++) next_random(&s, 2);
    int64_t d = next_random(&s, 100), room = 500 + d * d * d / 8;
    int64_t *best = calloc(room + 1, sizeof *best);
    if (!best) abort();
    for (int item = 0; item < 100; item++) {
        int64_t weight = next_random(&s, room / 10) + 1, value = next_random(&s, 1000) + weight;
        for (int64_t k = room; k >= weight; k--) {
            int64_t with = best[k - weight] + value;
            if (with > best[k]) best[k] = with;
        }
    }
    int64_t result = best[room];
    free(best);
    return result;
}
static void *work(void *unused) {
    (void)unused;
    for (int i; (i = atomic_fetch_add_explicit(&next_item, 1, memory_order_relaxed)) < COUNT;) out[i] = knapsack(i);
    return NULL;
}
int main(void) {
    long n = sysconf(_SC_NPROCESSORS_ONLN);
    pthread_t threads[256];
    if (n < 1) n = 1;
    if (n > 256) n = 256;
    for (long i = 0; i < n; i++) if (pthread_create(&threads[i], NULL, work, NULL)) abort();
    for (long i = 0; i < n; i++) pthread_join(threads[i], NULL);
    int64_t h = 0, most = out[0], least = out[0];
    for (int i = 0; i < COUNT; i++) {
        h = (h * 31 + out[i]) % 1000000007;
        if (out[i] > most) most = out[i];
        if (out[i] < least) least = out[i];
    }
    printf("%" PRId64 " %" PRId64 " %" PRId64 "\n", most, least, h);
}
