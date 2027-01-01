// Numbers of any size: limbs of 32 bits, the lowest first, without zeros at the top.
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint32_t *p; size_t len; } Num;

static Num num(size_t room) {
    Num n = {calloc(room + 1, sizeof(uint32_t)), 0};
    if (!n.p) abort();
    return n;
}
static void trim(Num *a) { while (a->len && a->p[a->len - 1] == 0) a->len--; }
static Num add(Num a, Num b) {
    if (a.len < b.len) return add(b, a);
    Num out = num(a.len + 1);
    uint64_t carry = 0;
    for (size_t i = 0; i < a.len; i++) {
        uint64_t t = (uint64_t)a.p[i] + (i < b.len ? b.p[i] : 0) + carry;
        out.p[i] = (uint32_t)t;
        carry = t >> 32;
    }
    out.len = a.len;
    if (carry) out.p[out.len++] = (uint32_t)carry;
    return out;
}
static Num sub(Num a, Num b) {
    Num out = num(a.len);
    int64_t borrow = 0;
    for (size_t i = 0; i < a.len; i++) {
        int64_t t = (int64_t)a.p[i] - (i < b.len ? b.p[i] : 0) - borrow;
        out.p[i] = (uint32_t)t;
        borrow = t < 0;
    }
    out.len = a.len;
    trim(&out);
    return out;
}
static Num mul(Num a, Num b) {
    Num out = num(a.len + b.len);
    for (size_t i = 0; i < a.len; i++) {
        uint64_t x = a.p[i], carry = 0;
        for (size_t j = 0; j < b.len; j++) {
            uint64_t t = x * b.p[j] + out.p[i + j] + carry;
            out.p[i + j] = (uint32_t)t;
            carry = t >> 32;
        }
        out.p[i + b.len] = (uint32_t)carry;
    }
    out.len = a.len + b.len;
    trim(&out);
    return out;
}
static void mul_small(Num *a, uint32_t n) {
    uint64_t carry = 0;
    for (size_t i = 0; i < a->len; i++) {
        uint64_t t = (uint64_t)a->p[i] * n + carry;
        a->p[i] = (uint32_t)t;
        carry = t >> 32;
    }
    if (carry) {
        a->p = realloc(a->p, (a->len + 1) * sizeof(uint32_t));
        if (!a->p) abort();
        a->p[a->len++] = (uint32_t)carry;
    }
}
// Uses `a` up.
static char *decimal(Num a) {
    uint32_t *parts = malloc((a.len * 2 + 1) * sizeof(uint32_t));
    size_t n = 0;
    while (a.len) {
        uint64_t r = 0;
        for (size_t i = a.len; i-- > 0;) {
            uint64_t t = r << 32 | a.p[i];
            a.p[i] = (uint32_t)(t / 1000000000);
            r = t % 1000000000;
        }
        trim(&a);
        parts[n++] = (uint32_t)r;
    }
    char *out = malloc(n * 9 + 11), *p = out;
    p += sprintf(p, "%" PRIu32, n ? parts[--n] : 0);
    while (n) p += sprintf(p, "%09" PRIu32, parts[--n]);
    free(parts);
    free(a.p);
    return out;
}
static Num fib(uint64_t n) {
    Num a = num(0), b = num(1); // F(k), F(k + 1)
    b.p[b.len++] = 1;
    for (int bit = 62; bit >= 0; bit--) {
        Num twice = add(b, b), rest = sub(twice, a), aa = mul(a, a), bb = mul(b, b);
        Num c = mul(a, rest), d = add(aa, bb);
        free(twice.p);
        free(rest.p);
        free(aa.p);
        free(bb.p);
        free(a.p);
        free(b.p);
        if (n >> bit & 1) {
            b = add(c, d);
            a = d;
            free(c.p);
        } else {
            a = c;
            b = d;
        }
    }
    free(b.p);
    return a;
}
static void show(const char *name, char *s) {
    int64_t h = 0;
    size_t n = strlen(s);
    for (size_t i = 0; i < n; i++) h = (h * 31 + s[i]) % 1000000007;
    printf("%s: %zu digits, %.20s...%s, %" PRId64 "\n", name, n, s, s + n - 20, h);
    free(s);
}
int main(void) {
    show("fib(600000)", decimal(fib(600000)));
    Num f = num(1);
    f.p[f.len++] = 1;
    for (uint32_t i = 2; i <= 12000; i++) mul_small(&f, i);
    show("12000!", decimal(f));
}
