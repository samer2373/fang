#include <ctype.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { enum { T_NUM, T_NAME, T_SIGN, T_END } kind; int64_t num; const char *p; size_t len; } Token;
typedef enum { PUSH, LOAD, STORE, GET, PUT, MAKE, ADD, SUB, MUL, DIV, REM, LESS, EQUAL, JUMP, JUMP_IF_NOT, PRINT, HALT } Kind;
typedef struct { Kind kind; int64_t arg; } Op;
typedef struct Expr { enum { E_NUM, E_VAR, E_AT, E_BINARY } kind; Kind op; int64_t n; struct Expr *a, *b; } Expr;
typedef struct Stmt Stmt;
typedef struct { Stmt *p; size_t len, cap; } Body;
struct Stmt { enum { S_SET, S_PUT, S_ARRAY, S_WHILE, S_IF, S_PRINT } kind; int64_t slot; Expr *a, *b; Body yes, no; };
typedef struct { Op *p; size_t len, cap; } Code;

static Token *toks;
static size_t ntoks, captoks, at;
static Token names[64];
static int64_t nnames;

static _Noreturn void wrong(const char *what) {
    fprintf(stderr, "expected %s at token %zu\n", what, at);
    exit(1);
}
static void *grow(void *p, size_t len, size_t *cap, size_t size) {
    if (len < *cap) return p;
    *cap = *cap ? *cap * 2 : 8;
    p = realloc(p, *cap * size);
    if (!p) abort();
    return p;
}
static void token(Token t) {
    toks = grow(toks, ntoks, &captoks, sizeof *toks);
    toks[ntoks++] = t;
}
static void tokens(const char *s) {
    while (*s) {
        const char *from = s;
        if (isspace((unsigned char)*s)) {
            s++;
        } else if (isdigit((unsigned char)*s)) {
            char *end;
            int64_t n = strtoll(s, &end, 10);
            s = end;
            token((Token){.kind = T_NUM, .num = n});
        } else if (isalpha((unsigned char)*s)) {
            while (isalnum((unsigned char)*s)) s++;
            token((Token){.kind = T_NAME, .p = from, .len = s - from});
        } else {
            s += s[0] == '=' && s[1] == '=' ? 2 : 1;
            token((Token){.kind = T_SIGN, .p = from, .len = s - from});
        }
    }
    token((Token){.kind = T_END});
}
static bool is(Token t, int kind, const char *s) { return (int)t.kind == kind && t.len == strlen(s) && !memcmp(t.p, s, t.len); }
static bool accept(const char *s) {
    bool yes = is(toks[at], T_SIGN, s);
    at += yes;
    return yes;
}
static void expect(const char *s) { if (!accept(s)) wrong(s); }
static int64_t slot(Token t) {
    for (int64_t i = 0; i < nnames; i++) if (names[i].len == t.len && !memcmp(names[i].p, t.p, t.len)) return i;
    if (nnames == 64) wrong("fewer names");
    names[nnames] = t;
    return nnames++;
}
static Expr *expr(void);
static Expr *node(Expr e) {
    Expr *p = malloc(sizeof *p);
    if (!p) abort();
    *p = e;
    return p;
}
static Expr *atom(void) {
    Token t = toks[at++];
    if (t.kind == T_NUM) return node((Expr){.kind = E_NUM, .n = t.num});
    if (t.kind == T_NAME) {
        int64_t v = slot(t);
        if (!accept("[")) return node((Expr){.kind = E_VAR, .n = v});
        Expr *i = expr();
        expect("]");
        return node((Expr){.kind = E_AT, .n = v, .a = i});
    }
    if (!is(t, T_SIGN, "(")) wrong("a value");
    Expr *e = expr();
    expect(")");
    return e;
}
static Expr *binary(Kind op, Expr *a, Expr *b) { return node((Expr){.kind = E_BINARY, .op = op, .a = a, .b = b}); }
static Expr *product(void) {
    Expr *e = atom();
    while (true) {
        Kind op;
        if (accept("*")) op = MUL; else if (accept("/")) op = DIV; else if (accept("%")) op = REM; else return e;
        e = binary(op, e, atom());
    }
}
static Expr *sum(void) {
    Expr *e = product();
    while (true) {
        Kind op;
        if (accept("+")) op = ADD; else if (accept("-")) op = SUB; else return e;
        e = binary(op, e, product());
    }
}
static Expr *expr(void) {
    Expr *e = sum();
    Kind op;
    if (accept("<")) op = LESS; else if (accept("==")) op = EQUAL; else return e;
    return binary(op, e, sum());
}
static Stmt stmt(void);
static void add(Body *b, Stmt s) {
    b->p = grow(b->p, b->len, &b->cap, sizeof *b->p);
    b->p[b->len++] = s;
}
static Body block(void) {
    Body b = {0};
    expect("{");
    while (!accept("}")) add(&b, stmt());
    return b;
}
static Stmt stmt(void) {
    Token t = toks[at++];
    Stmt s = {0};
    if (t.kind != T_NAME) wrong("a statement");
    if (is(t, T_NAME, "while")) {
        s.kind = S_WHILE;
        s.a = expr();
        s.yes = block();
        return s;
    }
    if (is(t, T_NAME, "if")) {
        s.kind = S_IF;
        s.a = expr();
        s.yes = block();
        if (is(toks[at], T_NAME, "else")) {
            at++;
            s.no = block();
        }
        return s;
    }
    if (is(t, T_NAME, "print")) {
        s.kind = S_PRINT;
        s.a = expr();
    } else if (is(t, T_NAME, "array")) {
        s.kind = S_ARRAY;
        if (toks[at].kind != T_NAME) wrong("a name");
        s.slot = slot(toks[at++]);
        s.a = expr();
    } else {
        s.slot = slot(t);
        if (accept("[")) {
            s.kind = S_PUT;
            s.a = expr();
            expect("]");
            expect("=");
            s.b = expr();
        } else {
            expect("=");
            s.kind = S_SET;
            s.a = expr();
        }
    }
    expect(";");
    return s;
}

static size_t op(Code *c, Kind kind, int64_t arg) {
    c->p = grow(c->p, c->len, &c->cap, sizeof *c->p);
    c->p[c->len] = (Op){kind, arg};
    return c->len++;
}
static void emit_expr(Code *c, const Expr *e) {
    switch (e->kind) {
    case E_NUM: op(c, PUSH, e->n); break;
    case E_VAR: op(c, LOAD, e->n); break;
    case E_AT: emit_expr(c, e->a); op(c, GET, e->n); break;
    case E_BINARY: emit_expr(c, e->a); emit_expr(c, e->b); op(c, e->op, 0);
    }
}
static void emit(Code *c, const Body *b) {
    for (size_t i = 0; i < b->len; i++) {
        const Stmt *s = &b->p[i];
        size_t top = c->len, skip, end;
        emit_expr(c, s->a);
        switch (s->kind) {
        case S_SET: op(c, STORE, s->slot); break;
        case S_PUT: emit_expr(c, s->b); op(c, PUT, s->slot); break;
        case S_ARRAY: op(c, MAKE, s->slot); break;
        case S_PRINT: op(c, PRINT, 0); break;
        case S_WHILE:
            skip = op(c, HALT, 0);
            emit(c, &s->yes);
            op(c, JUMP, top);
            c->p[skip] = (Op){JUMP_IF_NOT, c->len};
            break;
        case S_IF:
            skip = op(c, HALT, 0);
            emit(c, &s->yes);
            end = op(c, HALT, 0);
            c->p[skip] = (Op){JUMP_IF_NOT, c->len};
            emit(c, &s->no);
            c->p[end] = (Op){JUMP, c->len};
        }
    }
}

static void run(const Op *code) {
    int64_t vars[64] = {0}, stack[256] = {0};
    int64_t *arrays[64] = {0};
    size_t sp = 0, pc = 0;
    while (true) {
        Op o = code[pc++];
        switch (o.kind) {
        case PUSH: stack[sp++] = o.arg; break;
        case LOAD: stack[sp++] = vars[o.arg]; break;
        case STORE: vars[o.arg] = stack[--sp]; break;
        case GET: stack[sp - 1] = arrays[o.arg][stack[sp - 1]]; break;
        case PUT: sp -= 2; arrays[o.arg][stack[sp]] = stack[sp + 1]; break;
        case MAKE:
            free(arrays[o.arg]);
            arrays[o.arg] = calloc(stack[--sp], sizeof(int64_t));
            break;
        case ADD: sp--; stack[sp - 1] += stack[sp]; break;
        case SUB: sp--; stack[sp - 1] -= stack[sp]; break;
        case MUL: sp--; stack[sp - 1] *= stack[sp]; break;
        case DIV: sp--; stack[sp - 1] /= stack[sp]; break;
        case REM: sp--; stack[sp - 1] %= stack[sp]; break;
        case LESS: sp--; stack[sp - 1] = stack[sp - 1] < stack[sp]; break;
        case EQUAL: sp--; stack[sp - 1] = stack[sp - 1] == stack[sp]; break;
        case JUMP: pc = o.arg; break;
        case JUMP_IF_NOT: if (stack[--sp] == 0) pc = o.arg; break;
        case PRINT: printf("%" PRId64 "\n", stack[--sp]); break;
        case HALT:
            for (int i = 0; i < 64; i++) free(arrays[i]);
            return;
        }
    }
}

static const char SOURCE[] =
    "n = 3000000;\n"
    "array composite n;\n"
    "i = 2; count = 0;\n"
    "while i < n {\n"
    "    if composite[i] == 0 {\n"
    "        count = count + 1;\n"
    "        j = i * i;\n"
    "        while j < n { composite[j] = 1; j = j + i; }\n"
    "    }\n"
    "    i = i + 1;\n"
    "}\n"
    "print count;\n"
    "k = 1; best = 0; longest = 0;\n"
    "while k < 200000 {\n"
    "    x = k; steps = 0;\n"
    "    while 1 < x {\n"
    "        if x % 2 == 0 { x = x / 2; } else { x = 3 * x + 1; }\n"
    "        steps = steps + 1;\n"
    "    }\n"
    "    if longest < steps { longest = steps; best = k; }\n"
    "    k = k + 1;\n"
    "}\n"
    "print best; print longest;\n";

int main(void) {
    tokens(SOURCE);
    Body program = {0};
    while (toks[at].kind != T_END) add(&program, stmt());
    Code code = {0};
    emit(&code, &program);
    op(&code, HALT, 0);
    printf("%zu\n", code.len);
    run(code.p);
}
