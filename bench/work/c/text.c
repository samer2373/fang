#define _GNU_SOURCE
#include <ctype.h>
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

static const char LETTER[] =
    "Dear [title] [name],\n"
    "\n"
    "thank you for your order number [order]. We have sent [count] pieces of \"[item]\" to [city] today.\n"
    "If [item] is not what you expected, [name], write to us within [days] days and name the number [order].\n"
    "\n"
    "with kind regards, the people of [shop]\n";

// Replaces in `s`, which is freed.
static Buf replace(Buf s, const char *from, const char *to) {
    Buf out = {0};
    size_t nf = strlen(from), nt = strlen(to);
    const char *p = s.p, *end = s.p + s.len, *q;
    room(&out, s.len + 32);
    while ((q = memmem(p, end - p, from, nf))) {
        add(&out, p, q - p);
        add(&out, to, nt);
        p = q + nf;
    }
    add(&out, p, end - p);
    free(s.p);
    return out;
}
// Each word with a capital letter at its beginning.
static void title_case(const char *s, char *out) {
    char before = ' ';
    for (; *s; s++) {
        *out++ = before == ' ' ? toupper((unsigned char)*s) : *s;
        before = *s;
    }
    *out = 0;
}

int main(void) {
    static const char *names[] = {"anna maria berg", "li wei", "omar haddad", "jean luc petit", "eva lind", "tom de vries"};
    static const char *items[] = {"garden chair", "blue lamp", "set of knives", "wool blanket", "tea pot"};
    static const char *cities[] = {"lisbon", "new york", "den haag", "kyoto", "buenos aires"};
    size_t total = 0, longest = 0;
    int64_t h = 0;
    Buf page = {0};
    seed = 7;
    for (int64_t i = 0; i < 400000; i++) {
        char t[64];
        const char *item = items[next_random(5)];
        Buf s = {0};
        add(&s, LETTER, sizeof LETTER - 1);
        s = replace(s, "[title]", next_random(2) == 0 ? "Ms" : "Mr");
        title_case(names[next_random(6)], t);
        s = replace(s, "[name]", t);
        snprintf(t, sizeof t, "%" PRId64, i + 1000);
        s = replace(s, "[order]", t);
        snprintf(t, sizeof t, "%" PRId64, next_random(20) + 1);
        s = replace(s, "[count]", t);
        s = replace(s, "[item]", item);
        title_case(cities[next_random(5)], t);
        s = replace(s, "[city]", t);
        snprintf(t, sizeof t, "%" PRId64, next_random(30) + 7);
        s = replace(s, "[days]", t);
        s = replace(s, "[shop]", "Corner & Sons");
        while (s.len && isspace((unsigned char)s.p[s.len - 1])) s.len--;
        if (i % 100) put(&page, '\n');
        const char *p = s.p, *end = s.p + s.len;
        for (int line = 0;; line++) {
            const char *q = memchr(p, '\n', end - p);
            size_t n = (q ? q : end) - p;
            if (line == 2 && n > longest) longest = n;
            add(&page, p, n);
            if (!q) break;
            add(&page, "<br>", 4);
            p = q + 1;
        }
        free(s.p);
        if (i % 100 == 99) {
            total += page.len;
            for (size_t k = 0; k < page.len; k++) h = (h * 31 + (uint8_t)page.p[k]) % 1000000007;
            page.len = 0;
        }
    }
    printf("%zu %zu %" PRId64 "\n", total, longest, h);
    free(page.p);
}
