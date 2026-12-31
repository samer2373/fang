/* What headers of C contain, the odd parts included: for tests/bind_test.py */
#ifndef ODD_H
#define ODD_H
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>
#ifdef __cplusplus
extern "C" {
#endif
#if defined(__GNUC__) && !defined(_WIN32)
#define ODD_API __attribute__((visibility("default")))
#else
#define ODD_API
#endif
#define ODD_VERSION "2.5" "-beta"
#define ODD_FLAG(n) (1u << (n))
#define ODD_BLUE ODD_FLAG(5)
#define ODD_MASK (ODD_BLUE | 0x0FUL)
#define ODD_RATIO 1.5e-3f
#define ODD_LETTER 'x'
#define ODD_ALL ((uint32_t)-1)
#define ODD_LOW (-0x7fffffff - 1)
#define ODD_FULL (~0U)
#define ODD_WRAP (-1U)
#define ODD_HALF (UINT64_MAX / 2)
#define ODD_TOP (1 << 31)
#define ODD_WHOLE UINT64_MAX
#define ODD_ONE (-1 > 0U)
#define ODD_ESCAPE "\033[0m\x41"
#define ODD_ELSEWHERE some_name_nobody_knows
#define ODD_NEEDS__ 12
#define ODD_HUGE 0xFFFFFFFFFFFFFFF0ULL
#define ODD_CALL(x) odd_add(x, 1)

typedef struct odd_thing odd_thing;          /* nobody says what is in it */
typedef struct odd_key__ { int unused; } *odd_key;
typedef enum { ODD_RED, ODD_GREEN = 7, ODD_PINK, ODD_LAST = ODD_PINK + (sizeof(int) << 2) } odd_colour;
enum odd_plain { ODD_NEGATIVE = -3, ODD_NEXT };
typedef struct { double x, y; } odd_point;
typedef struct odd_box {
    const char *title;
    odd_point corners[2];
    unsigned char bytes[3], more;
    union { int64_t whole; float parts[2]; char raw[12]; } any;
    struct { short a; int64_t b; } inner;
    int (*measure)(const struct odd_box *, void *);
    struct odd_box *next;
    float grid[2][3];
    odd_colour colour;
} odd_box;
struct odd_bits { unsigned a : 3, b : 29; int c; };
struct odd_tight { char a; int b; } __attribute__((packed));
typedef int (*odd_compare)(const void *, const void *);
struct odd_room__ { int size__; int NEEDS_ROOM__; };
typedef void odd_visit(int i, const char *name, void *data);
typedef unsigned long long odd_big;

ODD_API int odd_add(int a, int b);
extern ODD_API const char *odd_name(enum odd_plain) ;
ODD_API odd_point odd_middle(const odd_point *points, size_t count);
ODD_API void odd_move(odd_point *p, double by), odd_nothing(void);
ODD_API odd_thing *odd_thing_new(const char *name);
ODD_API const char *odd_thing_name(const odd_thing *);
ODD_API int odd_thing_find(const char *name, odd_thing **out);
ODD_API void odd_thing_free(odd_thing *t);
ODD_API odd_key odd_open(int which);
ODD_API int odd_close(odd_key key);
ODD_API double odd_box_fill(odd_box *box, int type, odd_big fn);
ODD_API size_t odd_box_size(void);
ODD_API void odd_each(odd_visit *visit, void *data);
ODD_API void odd_sort(int32_t *values, size_t count, odd_compare how);
ODD_API int odd_read(void *buffer, size_t size);
ODD_API long long odd_sum(int count, ...);
ODD_API int odd_print(char *to, size_t size, const char *format, ...);
ODD_API int odd_vprint(char *to, size_t size, const char *format, va_list args);
ODD_API int odd_bits(struct odd_bits *b, struct odd_tight *t);
ODD_API int (*odd_chooser(int which))(int, int);
struct Odd_pair { double x, y; };
struct odd_pair { int x, y; };
typedef short odd_wide __attribute__((aligned(4)));
struct odd_shifted { int i; char a; odd_wide b; short c; };
struct odd_either { int64_t tag; union { double d; float f; } u; };
typedef int odd_quad __attribute__((mode(DI)));
enum __attribute__((packed)) odd_tiny { ODD_TA, ODD_TB, ODD_TC };
ODD_API double odd_pair_sum(const struct Odd_pair *p);
ODD_API int odd_pair_add(const struct odd_pair *p);
ODD_API void odd_two(int out[2]);
ODD_API int odd_shifted_c(struct odd_shifted *s);
ODD_API double odd_either_d(struct odd_either e);
ODD_API odd_quad odd_quadruple(odd_quad a);
ODD_API enum odd_tiny odd_tiny_of(int x);
ODD_API int odd_room_size__(const struct odd_room__ *r__);
ODD_API int8_t odd_small(int8_t a, uint16_t b, _Bool c);
static inline int odd_twice(int x) { return x * 2; }
#ifdef __cplusplus
}
#endif
#endif
