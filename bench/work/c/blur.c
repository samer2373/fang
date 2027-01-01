// Separable blur over an RGB image; the edges repeat the last pixel.
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const uint32_t WEIGHTS[9] = {1, 8, 28, 56, 70, 56, 28, 8, 1}; // together 256
typedef struct { size_t w, h; uint8_t *pixels; } Image;

static void *alloc(size_t n) {
    void *p = calloc(n, 1);
    if (!p) abort();
    return p;
}
static void across(const Image *src, Image *dst) {
    size_t line = src->w * 3;
    uint8_t *restrict wide = alloc(line + 24); // one row with four pixels more on each side
    for (size_t y = 0; y < src->h; y++) {
        const uint8_t *row = src->pixels + y * line;
        uint8_t *restrict out = dst->pixels + y * line;
        for (size_t k = 0; k < 12; k++) {
            wide[k] = row[k % 3];
            wide[line + 12 + k] = row[line - 3 + k % 3];
        }
        memcpy(wide + 12, row, line);
        for (size_t i = 0; i < line; i++) {
            uint32_t sum = 128;
            for (size_t k = 0; k < 9; k++) sum += WEIGHTS[k] * wide[i + k * 3];
            out[i] = (uint8_t)(sum >> 8);
        }
    }
    free(wide);
}
static void down(const Image *src, Image *dst) {
    size_t line = src->w * 3;
    uint32_t *restrict sums = alloc(line * sizeof *sums);
    for (size_t y = 0; y < src->h; y++) {
        uint8_t *restrict out = dst->pixels + y * line;
        for (size_t i = 0; i < line; i++) sums[i] = 128;
        for (size_t k = 0; k < 9; k++) {
            size_t from = y + k < 4 ? 0 : y + k - 4;
            if (from > src->h - 1) from = src->h - 1;
            const uint8_t *row = src->pixels + from * line;
            uint32_t weight = WEIGHTS[k];
            for (size_t i = 0; i < line; i++) sums[i] += weight * row[i];
        }
        for (size_t i = 0; i < line; i++) out[i] = (uint8_t)(sums[i] >> 8);
    }
    free(sums);
}
int main(void) {
    const size_t w = 2400, h = 1600, n = w * h * 3;
    Image a = {w, h, alloc(n)}, b = {w, h, alloc(n)};
    int64_t s = 21, hash = 0;
    for (size_t i = 0; i < n; i++) {
        s = (s * 1103515245 + 12345) % 2147483648;
        a.pixels[i] = (uint8_t)(s >> 12);
    }
    for (int round = 0; round < 16; round++) {
        across(&a, &b);
        down(&b, &a);
    }
    for (size_t i = 0; i < n; i++) hash = (hash * 31 + a.pixels[i]) % 1000000007;
    printf("%d %d %" PRId64 "\n", a.pixels[0], a.pixels[n / 2], hash);
    free(a.pixels);
    free(b.pixels);
}
