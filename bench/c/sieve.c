#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const size_t n = 100000000;
    unsigned char *marked = calloc(n+1, 1);
    if (!marked) return 1;
    size_t next[10001], primes = 1;
    for (size_t p = 3; p*p <= n; p += 2) next[p] = p*p;
    // Carry the first unmarked multiple forward to the next block.
    for (size_t lo = 3; lo <= n; lo += 32768) {
        size_t hi = lo+32768 < n+1 ? lo+32768 : n+1;
        for (size_t p = 3; p*p < hi; p += 2) {
            if (marked[p]) continue;
            size_t j = next[p];
            for (; j < hi; j += 2*p) marked[j] = 1;
            next[p] = j;
        }
        for (size_t i = lo; i < hi; i += 2) primes += !marked[i];
    }
    printf("%zu\n", primes);
    free(marked);
}
