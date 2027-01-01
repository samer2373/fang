#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { float x, y; } V2; typedef struct { unsigned char r,g,b,a; } Color;
typedef struct Box { int n; double *v; } Box;
V2 add(V2 a, V2 b) { return (V2){a.x+b.x, a.y+b.y}; }
unsigned pack(Color c) { return c.r<<24|c.g<<16|c.b<<8|c.a; }
Box *box_new(int n) { if (n < 0) return 0; Box *b = malloc(sizeof *b); b->n=n; b->v=calloc(n,8); return b; }
void box_add(Box *b, const double *xs, int n) { for (int i=0;i<n&&i<b->n;i++) b->v[i]+=xs[i]; }
double box_sum(Box *b) { double s=0; for (int i=0;i<b->n;i++) s+=b->v[i]; return s; }
void box_free(Box *b) { free(b->v); free(b); }
int make(Box **out) { *out = box_new(3); return 7; }
void fill(int *xs, long n) { for (long i=0;i<n;i++) xs[i]=i*i; }
const char *greet(const char *who) { static char b[99]; snprintf(b,99,"hello %s",who); return b; }
const char *same(const char *who) { return who; }
const char *maybe(int y) { return y ? "yes" : 0; }
void say(const char *s) { printf("C says %s\n", s); }
void move(V2 *v, float d) { v->x += d; }
double apply(double (*f)(double), double x) { return f(x)+f(x+1); }
typedef struct { _Bool a; long long b; char c; double d; short e; } Gaps; typedef enum { ONE, TWO, THREE } Count; typedef struct { char a; Count k; long long n; } Counted;
Gaps gaps(Gaps g) { return (Gaps){!g.a, g.b+1, g.c+1, g.d*2, g.e+1}; }
void *gaps_at(void) { static Gaps g[2] = {{1,2,3,4.5,5},{0,-2,-3,-4.5,-5}}; return g; }
long long gaps_sum(Gaps *g, long long n) { long long s=0; for (long long i=0;i<n;i++) s+=g[i].a*1000+g[i].b*100+g[i].c*10+g[i].e; return s; }
int after(Count c) { return c+1; }
void *counted_at(void) { static Counted c={7,THREE,9}; return &c; }
