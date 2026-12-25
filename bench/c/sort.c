#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

static uint64_t next(uint64_t *state) {
    uint64_t z = (*state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

enum { N = 10000000, RADIX = 2048 };

int main(void) {
    uint64_t *a = malloc(N * sizeof *a), *b = malloc(N * sizeof *b);
    if (!a || !b) return 1;
    uint64_t state = 42, sum = 0;
    for (size_t i = 0; i < N; i++) a[i] = next(&state);
    // Six stable LSD passes, with nine significant bits in the last.
    for (int shift = 0; shift < 64; shift += 11) {
        size_t offset[RADIX] = {0}, pos = 0;
        for (size_t i = 0; i < N; i++)
            offset[(a[i] >> shift) & (RADIX-1)]++;
        for (size_t i = 0; i < RADIX; i++) {
            size_t count = offset[i];
            offset[i] = pos;
            pos += count;
        }
        for (size_t i = 0; i < N; i++)
            b[offset[(a[i] >> shift) & (RADIX-1)]++] = a[i];
        uint64_t *tmp = a;
        a = b;
        b = tmp;
    }
    for (size_t i = 0; i < N; i++) {
        if (i && a[i] < a[i-1]) return 1;
        sum += a[i] ^ i;
    }
    printf("%" PRIu64 "\n", sum);
    free(a);
    free(b);
}
