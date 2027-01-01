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

// Packed: for each step the number of plain bytes, those bytes, the length of the match (0 at the end), its distance in two bytes.
enum { WINDOW = 65535, SHORTEST = 4 };

static uint32_t read4(const char *p) {
    uint32_t x;
    memcpy(&x, p, 4);
    return x;
}
static void put_number(Buf *out, size_t n) {
    for (; n >= 128; n >>= 7) put(out, (char)(n & 127 | 128));
    put(out, (char)n);
}
static Buf pack(const char *src, size_t len) {
    Buf out = {0};
    int32_t *last = malloc((1 << 16) * sizeof *last);
    if (!last) abort();
    memset(last, -1, (1 << 16) * sizeof *last);
    size_t i = 0, plain = 0; // plain: where the bytes begin that are not written yet
    while (i + SHORTEST <= len) {
        uint32_t x = read4(src + i), h = x * 2654435761u >> 16;
        int32_t at = last[h];
        last[h] = (int32_t)i;
        if (at < 0 || i - at > WINDOW || read4(src + at) != x) {
            i++;
            continue;
        }
        size_t n = SHORTEST;
        while (i + n < len && src[at + n] == src[i + n]) n++;
        put_number(&out, i - plain);
        add(&out, src + plain, i - plain);
        put_number(&out, n);
        put(&out, (char)(i - at));
        put(&out, (char)((i - at) >> 8));
        i += n;
        plain = i;
    }
    put_number(&out, len - plain);
    add(&out, src + plain, len - plain);
    put_number(&out, 0);
    free(last);
    return out;
}
static size_t number(const unsigned char **p) {
    size_t n = 0;
    for (int shift = 0;; shift += 7) {
        size_t b = *(*p)++;
        n |= (b & 127) << shift;
        if (b < 128) return n;
    }
}
static Buf unpack(const char *src) {
    Buf out = {0};
    const unsigned char *p = (const unsigned char *)src;
    while (1) {
        size_t n = number(&p);
        add(&out, (const char *)p, n);
        p += n;
        if (!(n = number(&p))) return out;
        size_t far = p[0] | p[1] << 8;
        p += 2;
        room(&out, n);
        char *to = out.p + out.len, *from = to - far;
        for (size_t k = 0; k < n; k++) to[k] = from[k];
        out.len += n;
    }
}

int main(void) {
    static char words[3000][10];
    static int lens[3000];
    seed = 99;
    for (int i = 0; i < 3000; i++) {
        lens[i] = (int)next_random(8) + 2;
        for (int k = 0; k < lens[i]; k++) words[i][k] = (char)('a' + next_random(26));
    }
    Buf text = {0};
    while (text.len < 24000000) {
        int64_t a = next_random(3000);
        a = a * next_random(3000) / 3000;
        add(&text, words[a], lens[a]);
        put(&text, next_random(12) == 0 ? '\n' : ' ');
    }
    Buf small = pack(text.p, text.len), back = unpack(small.p);
    int64_t h = 0;
    for (size_t i = 0; i < small.len; i++) h = (h * 31 + (uint8_t)small.p[i]) % 1000000007;
    int same = back.len == text.len && !memcmp(back.p, text.p, text.len);
    printf("%zu %zu %s %" PRId64 "\n", text.len, small.len, same ? "true" : "false", h);
    free(text.p);
    free(small.p);
    free(back.p);
}
