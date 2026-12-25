#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

static uint64_t next(uint64_t *state) {
    uint64_t z = (*state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

typedef struct { uint64_t key, value; } Entry;

int main(void) {
    const size_t mask = (1 << 21) - 1;
    Entry *table = calloc(mask + 1, sizeof *table);
    if (!table) return 1;
    uint64_t state = 1, keys = 0, sum = 0;
    for (size_t i = 0; i < 5000000; i++) {
        uint64_t key = next(&state) % 1000000;
        size_t pos = (key * 0x9e3779b97f4a7c15ULL) >> 43;
        while (table[pos].value && table[pos].key != key)
            pos = (pos + 1) & mask;
        if (!table[pos].value) {
            table[pos].key = key;
            keys++;
        }
        table[pos].value++;
    }
    for (size_t i = 0; i <= mask; i++)
        sum += table[i].value * table[i].value;
    printf("%" PRIu64 "\n%" PRIu64 "\n", keys, sum);
    free(table);
}
