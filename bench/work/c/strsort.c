#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int64_t seed;
static int64_t next_random(int64_t n) {
    seed = (seed * 1103515245 + 12345) % 2147483648;
    return (seed >> 8) % n;
}
typedef struct { char *p; size_t len, cap; } Buf;
static void room(Buf *b, size_t more) {
    if (b->len + more <= b->cap) return;
    b->cap = b->cap * 2 > b->len + more ? b->cap * 2 : b->len + more + 16;
    b->p = realloc(b->p, b->cap);
    if (!b->p) abort();
}
static void put(Buf *b, char c) { room(b, 1); b->p[b->len++] = c; }
static void add(Buf *b, const char *s, size_t n) { room(b, n); memcpy(b->p + b->len, s, n); b->len += n; }

static int compare(const void *a, const void *b) { return strcmp(*(char *const *)a, *(char *const *)b); }

int main(void) {
    enum { COUNT = 1000000 };
    static const char *places[] = {"north/", "south/", "east/hill/", "west/river/", ""};
    char **names = malloc(COUNT * sizeof *names);
    if (!names) abort();
    seed = 1234;
    for (size_t i = 0; i < COUNT; i++) {
        char b[32];
        size_t n = strlen(strcpy(b, places[next_random(5)]));
        int64_t more = next_random(12) + 3;
        for (int64_t k = 0; k < more; k++) b[n++] = (char)('a' + next_random(k < 2 ? 26 : 6));
        names[i] = malloc(n + 1);
        if (!names[i]) abort();
        memcpy(names[i], b, n);
        names[i][n] = 0;
    }
    qsort(names, COUNT, sizeof *names, compare);
    const char **unique = malloc(COUNT * sizeof *unique);
    if (!unique) abort();
    size_t len = 0;
    for (size_t i = 0; i < COUNT; i++) if (!len || strcmp(unique[len - 1], names[i])) unique[len++] = names[i];
    Buf all = {0};
    for (size_t i = 0; i < len; i++) {
        if (i) put(&all, ',');
        add(&all, unique[i], strlen(unique[i]));
    }
    int64_t h = 0;
    for (size_t i = 0; i < all.len; i++) h = (h * 31 + (uint8_t)all.p[i]) % 1000000007;
    printf("%d %zu %zu %" PRId64 "\n", COUNT, len, all.len, h);
    printf("%s %s %s\n", unique[0], unique[len / 2], unique[len - 1]);
    for (size_t i = 0; i < COUNT; i++) free(names[i]);
    free(names);
    free(unique);
    free(all.p);
}
