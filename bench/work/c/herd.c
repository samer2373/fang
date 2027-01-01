// Animals on a meadow. Each has genes that say where it goes; children get a copy with one change.
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int64_t seed;
static int64_t next_random(int64_t n) {
    seed = (seed * 1103515245 + 12345) % 2147483648;
    return (seed >> 8) % n;
}
typedef struct { int64_t x, y, energy, age; uint8_t *genes; int64_t len; } Animal;
enum { SIZE = 512 };
static Animal *herd;
static size_t len, cap;

static void push(Animal a) {
    if (len == cap) {
        cap = cap ? cap * 2 : 64;
        herd = realloc(herd, cap * sizeof *herd);
        if (!herd) abort();
    }
    herd[len++] = a;
}
static uint8_t *genes(size_t n) {
    uint8_t *p = malloc(n);
    if (!p) abort();
    return p;
}
static Animal child(Animal *parent) {
    parent->energy /= 2;
    Animal c = *parent;
    c.age = 0;
    c.genes = genes(c.len + 1);
    memcpy(c.genes, parent->genes, c.len);
    if (next_random(8) == 0 && c.len < 40) {
        c.genes[c.len++] = (uint8_t)next_random(4);
    } else {
        uint8_t gene = (uint8_t)next_random(4);
        c.genes[next_random(c.len)] = gene;
    }
    return c;
}

int main(void) {
    static int64_t grass[SIZE * SIZE];
    int64_t born = 0, died = 0, h = 0;
    size_t most = 0;
    seed = 5;
    for (int i = 0; i < SIZE * SIZE; i++) grass[i] = 20;
    for (int i = 0; i < 20000; i++) {
        Animal a = {.energy = 50, .len = 8 + next_random(8)};
        a.genes = genes(a.len);
        for (int64_t k = 0; k < a.len; k++) a.genes[k] = (uint8_t)next_random(4);
        a.x = next_random(SIZE);
        a.y = next_random(SIZE);
        push(a);
    }
    for (int step = 0; step < 800; step++) {
        for (int i = 0; i < 3000; i++) {
            int64_t at = next_random(SIZE) * SIZE;
            at += next_random(SIZE);
            grass[at] = grass[at] + 20 < 60 ? grass[at] + 20 : 60;
        }
        size_t now = len;
        for (size_t i = 0; i < now; i++) {
            Animal *a = &herd[i];
            switch (a->genes[a->age % a->len]) {
            case 0: a->x = (a->x + 1) % SIZE; break;
            case 1: a->x = (a->x + SIZE - 1) % SIZE; break;
            case 2: a->y = (a->y + 1) % SIZE; break;
            default: a->y = (a->y + SIZE - 1) % SIZE;
            }
            a->age++;
            int64_t *g = &grass[a->y * SIZE + a->x], bite = *g < 10 ? *g : 10;
            *g -= bite;
            a->energy += bite - 2;
            if (a->energy > 100) {
                push(child(a));
                born++;
            }
        }
        size_t kept = 0;
        for (size_t i = 0; i < len; i++) {
            if (herd[i].energy > 0 && herd[i].age < 300) herd[kept++] = herd[i];
            else free(herd[i].genes);
        }
        died += (int64_t)(len - kept);
        len = kept;
        if (len > most) most = len;
    }
    for (size_t i = 0; i < len; i++) {
        h = (h * 31 + herd[i].x * SIZE + herd[i].y + herd[i].energy) % 1000000007;
        for (int64_t k = 0; k < herd[i].len; k++) h = (h * 31 + herd[i].genes[k]) % 1000000007;
        free(herd[i].genes);
    }
    printf("%zu %" PRId64 " %" PRId64 " %zu %" PRId64 "\n", len, born, died, most, h);
    free(herd);
}
