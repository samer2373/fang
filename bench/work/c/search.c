// Many words at once in a long text (Aho and Corasick).
#include <inttypes.h>
#include <stdbool.h>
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

typedef struct { char s[12]; int len; } Word;
typedef struct {
    int32_t (*next)[256];
    int32_t *word; // the word that ends here, or -1
    int32_t *more; // the next shorter state in which a word ends, or 0
    int32_t len;
} Finder;

static void *ints(size_t n) {
    int32_t *p = calloc(n, sizeof *p);
    if (!p) abort();
    return p;
}
static Finder finder(const Word *words, int count) {
    size_t most = 1;
    for (int i = 0; i < count; i++) most += words[i].len;
    Finder f = {ints(most * 256), ints(most), ints(most), 1};
    f.word[0] = -1;
    for (int n = 0; n < count; n++) {
        int32_t at = 0;
        for (int k = 0; k < words[n].len; k++) {
            int32_t *p = &f.next[at][(uint8_t)words[n].s[k]];
            if (!*p) {
                f.word[f.len] = -1;
                *p = f.len++;
            }
            at = *p;
        }
        f.word[at] = n;
    }
    int32_t *fall = ints(f.len), *queue = ints(f.len), head = 0, tail = 0;
    for (int c = 0; c < 256; c++) if (f.next[0][c]) queue[tail++] = f.next[0][c];
    while (head < tail) {
        int32_t at = queue[head++], g = fall[at];
        f.more[at] = f.word[g] >= 0 ? g : f.more[g];
        for (int c = 0; c < 256; c++) {
            int32_t to = f.next[at][c];
            if (to) {
                fall[to] = f.next[g][c];
                queue[tail++] = to;
            } else {
                f.next[at][c] = f.next[g][c];
            }
        }
    }
    free(fall);
    free(queue);
    return f;
}
static Word word_of(int least, int more) {
    Word w = {.len = (int)next_random(more) + least};
    for (int k = 0; k < w.len; k++) w.s[k] = (char)('a' + next_random(26));
    return w;
}

int main(void) {
    static Word vocabulary[20000], words[400];
    static int64_t hits[400];
    int count = 0;
    seed = 2027;
    for (int i = 0; i < 20000; i++) vocabulary[i] = word_of(2, 9);
    while (count < 400) {
        Word w = next_random(4) == 0 ? word_of(2, 2) : vocabulary[next_random(20000)];
        bool known = false;
        for (int i = 0; i < count && !known; i++) known = words[i].len == w.len && !memcmp(words[i].s, w.s, w.len);
        if (!known) words[count++] = w;
    }
    Buf text = {0};
    while (text.len < 60000000) {
        const Word *w = &vocabulary[next_random(20000)];
        add(&text, w->s, w->len);
        put(&text, next_random(10) == 0 ? '\n' : ' ');
    }
    Finder f = finder(words, count);
    int64_t lines = 0, total = 0;
    bool in_line = false;
    int32_t at = 0;
    for (size_t i = 0; i < text.len; i++) {
        uint8_t c = (uint8_t)text.p[i];
        if (c == '\n') {
            lines += in_line;
            in_line = false;
        }
        at = f.next[at][c];
        for (int32_t s = f.word[at] >= 0 ? at : f.more[at]; s; s = f.more[s]) {
            hits[f.word[s]]++;
            in_line = true;
        }
    }
    int top = 0;
    for (int i = 0; i < count; i++) {
        total += hits[i];
        if (hits[i] > hits[top]) top = i;
    }
    printf("%" PRId32 " %" PRId64 " %" PRId64 " %.*s %" PRId64 "\n", f.len, total, lines, words[top].len, words[top].s, hits[top]);
    free(f.next);
    free(f.word);
    free(f.more);
    free(text.p);
}
