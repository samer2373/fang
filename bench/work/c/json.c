#include <ctype.h>
#include <inttypes.h>
#include <stdarg.h>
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
static void adds(Buf *b, const char *s) { add(b, s, strlen(s)); }
static void addf(Buf *b, const char *how, ...) {
    char t[128];
    va_list v;
    va_start(v, how);
    int n = vsnprintf(t, sizeof t, how, v);
    va_end(v);
    add(b, t, n);
}

typedef struct { const char *p; size_t len; bool own; } Text;
typedef struct Field Field;
typedef struct Value {
    enum { NUL, BOOL, INT, NUM, STR, ARR, OBJ } kind;
    union {
        bool b;
        int64_t i;
        double x;
        Text s;
        struct { struct Value *p; size_t len; } arr;
        struct { Field *p; size_t len; } obj;
    };
} Value;
struct Field { Text key; Value value; };

typedef struct { const char *s; size_t len, at; const char *wrong; } Reader;

static bool fail(Reader *r, const char *what) {
    r->wrong = what;
    return false;
}
static char peek(Reader *r) { return r->at < r->len ? r->s[r->at] : 0; }
static void space(Reader *r) { while (r->at < r->len && isspace((unsigned char)r->s[r->at])) r->at++; }
static bool word(Reader *r, const char *w) {
    size_t n = strlen(w);
    if (r->len - r->at < n || memcmp(r->s + r->at, w, n)) return fail(r, "unknown word");
    r->at += n;
    return true;
}
static bool escaped(Reader *r, size_t from, Text *t) {
    Buf out = {0};
    add(&out, r->s + from, r->at - from);
    while (r->at < r->len) {
        char c = r->s[r->at++];
        if (c == '"') {
            *t = (Text){out.p, out.len, true};
            return true;
        }
        if (c == '\\') {
            c = peek(r);
            r->at++;
            switch (c) {
            case '"': case '\\': case '/': break;
            case 'n': c = '\n'; break;
            case 't': c = '\t'; break;
            case 'r': c = '\r'; break;
            default: free(out.p); return fail(r, "unknown escape");
            }
        }
        put(&out, c);
    }
    free(out.p);
    return fail(r, "text without an end");
}
static bool string(Reader *r, Text *t) {
    size_t from = ++r->at;
    for (; r->at < r->len; r->at++) {
        char c = r->s[r->at];
        if (c == '"') {
            *t = (Text){r->s + from, r->at++ - from, false};
            return true;
        }
        if (c == '\\') return escaped(r, from, t);
    }
    return fail(r, "text without an end");
}
static bool number(Reader *r, Value *v) {
    bool minus = peek(r) == '-';
    if (minus) r->at++;
    if (!isdigit((unsigned char)peek(r))) return fail(r, "expected a value");
    int64_t n = 0;
    for (; isdigit((unsigned char)peek(r)); r->at++) n = n * 10 + (r->s[r->at] - '0');
    if (peek(r) != '.') {
        v->kind = INT;
        v->i = minus ? -n : n;
        return true;
    }
    r->at++;
    int64_t scale = 1;
    for (; isdigit((unsigned char)peek(r)); r->at++) {
        n = n * 10 + (r->s[r->at] - '0');
        scale *= 10;
    }
    double x = (double)n / (double)scale;
    v->kind = NUM;
    v->x = minus ? -x : x;
    return true;
}
static void release(Value *v) {
    if (v->kind == STR && v->s.own) free((char *)v->s.p);
    if (v->kind == ARR) {
        for (size_t i = 0; i < v->arr.len; i++) release(&v->arr.p[i]);
        free(v->arr.p);
    }
    if (v->kind == OBJ) {
        for (size_t i = 0; i < v->obj.len; i++) {
            if (v->obj.p[i].key.own) free((char *)v->obj.p[i].key.p);
            release(&v->obj.p[i].value);
        }
        free(v->obj.p);
    }
}
static bool value(Reader *r, Value *v) {
    space(r);
    size_t cap = 0;
    switch (peek(r)) {
    case '{':
        v->kind = OBJ;
        v->obj.p = NULL;
        v->obj.len = 0;
        r->at++;
        space(r);
        if (peek(r) == '}') return r->at++, true;
        while (true) {
            if (v->obj.len == cap) {
                cap = cap ? cap * 2 : 4;
                v->obj.p = realloc(v->obj.p, cap * sizeof(Field));
            }
            Field *f = &v->obj.p[v->obj.len];
            space(r);
            if (peek(r) != '"') return fail(r, "expected a name");
            if (!string(r, &f->key)) return false;
            f->value.kind = NUL;
            v->obj.len++;
            space(r);
            if (peek(r) != ':') return fail(r, "expected `:`");
            r->at++;
            if (!value(r, &f->value)) return false;
            space(r);
            char c = peek(r);
            r->at++;
            if (c == '}') return true;
            if (c != ',') return fail(r, "expected `,`");
        }
    case '[':
        v->kind = ARR;
        v->arr.p = NULL;
        v->arr.len = 0;
        r->at++;
        space(r);
        if (peek(r) == ']') return r->at++, true;
        while (true) {
            if (v->arr.len == cap) {
                cap = cap ? cap * 2 : 4;
                v->arr.p = realloc(v->arr.p, cap * sizeof(Value));
            }
            Value *x = &v->arr.p[v->arr.len++];
            x->kind = NUL;
            if (!value(r, x)) return false;
            space(r);
            char c = peek(r);
            r->at++;
            if (c == ']') return true;
            if (c != ',') return fail(r, "expected `,`");
        }
    case '"': {
        Text t;
        if (!string(r, &t)) return false;
        v->kind = STR;
        v->s = t;
        return true;
    }
    case 't': v->kind = BOOL; v->b = true; return word(r, "true");
    case 'f': v->kind = BOOL; v->b = false; return word(r, "false");
    case 'n': v->kind = NUL; return word(r, "null");
    default: return number(r, v);
    }
}

static void write_text(Buf *out, Text s) {
    put(out, '"');
    for (size_t i = 0; i < s.len; i++) {
        switch (s.p[i]) {
        case '"': adds(out, "\\\""); break;
        case '\\': adds(out, "\\\\"); break;
        case '\n': adds(out, "\\n"); break;
        case '\t': adds(out, "\\t"); break;
        case '\r': adds(out, "\\r"); break;
        default: put(out, s.p[i]);
        }
    }
    put(out, '"');
}
static void write_value(Buf *out, const Value *v) {
    switch (v->kind) {
    case NUL: adds(out, "null"); break;
    case BOOL: adds(out, v->b ? "true" : "false"); break;
    case INT: addf(out, "%" PRId64, v->i); break;
    case NUM: addf(out, "%.2f", v->x); break;
    case STR: write_text(out, v->s); break;
    case ARR:
        put(out, '[');
        for (size_t i = 0; i < v->arr.len; i++) {
            if (i) put(out, ',');
            write_value(out, &v->arr.p[i]);
        }
        put(out, ']');
        break;
    case OBJ:
        put(out, '{');
        for (size_t i = 0; i < v->obj.len; i++) {
            if (i) put(out, ',');
            write_text(out, v->obj.p[i].key);
            put(out, ':');
            write_value(out, &v->obj.p[i].value);
        }
        put(out, '}');
    }
}
static const Value *field(const Value *v, const char *key) {
    size_t n = strlen(key);
    if (v->kind == OBJ)
        for (size_t i = 0; i < v->obj.len; i++) {
            const Field *f = &v->obj.p[i];
            if (f->key.len == n && !memcmp(f->key.p, key, n)) return &f->value;
        }
    return NULL;
}

static Buf make(int64_t n) {
    static const char *tags[] = {"red", "green", "blue", "round", "flat", "heavy"};
    seed = 42;
    Buf out = {0};
    put(&out, '[');
    for (int64_t i = 0; i < n; i++) {
        if (i) adds(&out, ",\n");
        addf(&out, "{\"id\": %" PRId64 ", \"name\": \"user %" PRId64 "\", ", i, next_random(100000));
        addf(&out, "\"active\": %s, ", next_random(2) == 0 ? "true" : "false");
        addf(&out, "\"score\": %" PRId64, next_random(1000));
        addf(&out, ".%02" PRId64 ", \"tags\": [", next_random(100));
        int64_t count = next_random(5);
        for (int64_t k = 0; k < count; k++) {
            if (k) adds(&out, ", ");
            addf(&out, "\"%s\"", tags[next_random(6)]);
        }
        addf(&out, "], \"address\": {\"street\": \"%" PRId64 " Long Road\", ", next_random(300));
        addf(&out, "\"zip\": %" PRId64 "}, \"note\": ", next_random(90000) + 10000);
        if (next_random(4) == 0) addf(&out, "\"said \\\"no\\\"\\nand left %" PRId64 "\"}", next_random(50));
        else adds(&out, "null}");
    }
    put(&out, ']');
    return out;
}

int main(void) {
    Buf text = make(300000);
    Reader r = {text.p, text.len, 0, NULL};
    Value root = {.kind = NUL};
    if (!value(&r, &root)) {
        fprintf(stderr, "%s at byte %zu\n", r.wrong, r.at);
        return 1;
    }
    if (root.kind != ARR) return 1;
    int64_t active = 0, zips = 0;
    size_t tags = 0;
    double score = 0;
    for (size_t i = 0; i < root.arr.len; i++) {
        const Value *row = &root.arr.p[i], *v;
        if ((v = field(row, "active")) && v->kind == BOOL && v->b) active++;
        if ((v = field(row, "score")) && v->kind == NUM) score += v->x;
        if ((v = field(row, "tags")) && v->kind == ARR) tags += v->arr.len;
        if ((v = field(row, "address")) && (v = field(v, "zip")) && v->kind == INT) zips += v->i;
    }
    Buf out = {0};
    write_value(&out, &root);
    int64_t h = 0;
    for (size_t i = 0; i < out.len; i++) h = (h * 31 + (uint8_t)out.p[i]) % 1000000007;
    printf("%zu %zu %" PRId64 " %.2f %zu %" PRId64 "\n", text.len, root.arr.len, active, score, tags, zips);
    printf("%zu %" PRId64 "\n", out.len, h);
    release(&root);
    free(out.p);
    free(text.p);
}
