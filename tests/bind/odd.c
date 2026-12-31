#include "odd.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct odd_thing { char name[32]; };
static struct odd_key__ keys[3];
int odd_add(int a, int b) { return a + b; }
const char *odd_name(enum odd_plain p) { return p == ODD_NEGATIVE ? "negative" : p == ODD_NEXT ? "next" : 0; }
odd_point odd_middle(const odd_point *p, size_t n) { odd_point m = {0, 0}; for (size_t i = 0; i < n; i++) { m.x += p[i].x / n; m.y += p[i].y / n; } return m; }
void odd_move(odd_point *p, double by) { p->x += by; p->y += by; }
void odd_nothing(void) {}
odd_thing *odd_thing_new(const char *name) { if (!name) return 0; odd_thing *t = calloc(1, sizeof *t); strncpy(t->name, name, 31); return t; }
const char *odd_thing_name(const odd_thing *t) { return t ? t->name : 0; }
int odd_thing_find(const char *name, odd_thing **out) { *out = odd_thing_new(name); return *out != 0; }
void odd_thing_free(odd_thing *t) { free(t); }
odd_key odd_open(int which) { return which < 3 ? &keys[which] : 0; }
int odd_close(odd_key k) { return k ? (int)(k - keys) : -1; }
static int measure(const struct odd_box *b, void *p) { return b->more + (p != 0); }
double odd_box_fill(odd_box *b, int type, odd_big fn) {
    double was = b->corners[1].y + b->grid[1][2] + b->inner.b + b->bytes[2] + b->colour + type + (double)fn;
    b->title = "a title"; b->corners[0].x = 1.25; b->more = 200; b->any.whole = 0x1122334455667788; b->inner.a = -5; b->measure = measure; b->next = b; b->grid[0][1] = 0.5f; b->colour = ODD_PINK; return was;
}
size_t odd_box_size(void) { return sizeof(odd_box); }
void odd_each(odd_visit *v, void *data) { if (v) { v(1, "one", data); v(2, "two", data); } }
void odd_sort(int32_t *v, size_t n, odd_compare how) { if (how) qsort(v, n, 4, how); }
int odd_read(void *b, size_t n) { memset(b, 7, n); return (int)n; }
long long odd_sum(int n, ...) { va_list a; va_start(a, n); long long s = 0; while (n--) s += va_arg(a, long long); va_end(a); return s; }
int odd_vprint(char *to, size_t n, const char *f, va_list a) { return vsnprintf(to, n, f, a); }
int odd_print(char *to, size_t n, const char *f, ...) { va_list a; va_start(a, f); int r = odd_vprint(to, n, f, a); va_end(a); return r; }
int odd_bits(struct odd_bits *b, struct odd_tight *t) { return (b ? b->a : 0) + (t ? t->b : 0); }
int (*odd_chooser(int which))(int, int) { return which ? odd_add : 0; }
int8_t odd_small(int8_t a, uint16_t b, _Bool c) { return (int8_t)(a + b + c); }

double odd_pair_sum(const struct Odd_pair *p) { return p->x + p->y; }
int odd_pair_add(const struct odd_pair *p) { return p->x + p->y; }
void odd_two(int out[2]) { out[0] = 11; out[1] = 22; }
int odd_shifted_c(struct odd_shifted *s) { return s->i == 1 && s->a == 2 && s->b == 3 && s->c == 4; }
double odd_either_d(struct odd_either e) { return e.u.d; }
odd_quad odd_quadruple(odd_quad a) { return a * 4; }
enum odd_tiny odd_tiny_of(int x) { return x == 1 ? ODD_TB : ODD_TC; }
int odd_room_size__(const struct odd_room__ *r__) { return r__->size__ + r__->NEEDS_ROOM__; }
