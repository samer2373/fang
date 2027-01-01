#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { double re, im; } Complex;

// `turns` holds e^(-2 pi i k / n) for k below n / 2.
static void fft(Complex *restrict a, const Complex *restrict turns, size_t n, bool back) {
    for (size_t i = 1, j = 0; i < n; i++) {
        size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j |= bit;
        if (i < j) {
            Complex t = a[i];
            a[i] = a[j];
            a[j] = t;
        }
    }
    for (size_t len = 2; len <= n; len *= 2) {
        size_t half = len / 2, step = n / len;
        for (size_t from = 0; from < n; from += len) {
            for (size_t k = 0; k < half; k++) {
                Complex t = turns[k * step], x = a[from + k], y = a[from + k + half];
                double im = back ? -t.im : t.im;
                double re2 = y.re * t.re - y.im * im;
                double im2 = y.re * im + y.im * t.re;
                a[from + k] = (Complex){x.re + re2, x.im + im2};
                a[from + k + half] = (Complex){x.re - re2, x.im - im2};
            }
        }
    }
    if (back) {
        for (size_t i = 0; i < n; i++) {
            a[i].re /= (double)n;
            a[i].im /= (double)n;
        }
    }
}
int main(void) {
    const size_t n = 1 << 20;
    Complex *turns = malloc(n / 2 * sizeof *turns), *signal = malloc(n * sizeof *signal), *a = malloc(n * sizeof *a);
    if (!turns || !signal || !a) abort();
    for (size_t k = 0; k < n / 2; k++) {
        double t = -2.0 * M_PI * (double)k / (double)n;
        turns[k] = (Complex){cos(t), sin(t)};
    }
    int64_t s = 17;
    for (size_t i = 0; i < n; i++) {
        s = (s * 1103515245 + 12345) % 2147483648;
        signal[i] = (Complex){(double)(s >> 8) / 8388608.0 - 0.5, 0.0};
    }
    memcpy(a, signal, n * sizeof *a);
    for (int round = 0; round < 3; round++) {
        fft(a, turns, n, false);
        if (round == 0) {
            double power = 0;
            for (size_t i = 0; i < n; i++) power += a[i].re * a[i].re + a[i].im * a[i].im;
            printf("%.6f %.6f %.6f %.6f\n", a[1].re, a[1].im, a[n / 3].re, power / (double)n);
        }
        fft(a, turns, n, true);
    }
    double worst = 0;
    for (size_t i = 0; i < n; i++) worst = fmax(worst, fabs(a[i].re - signal[i].re));
    puts(worst < 0.000000000001 ? "true" : "false");
    free(turns);
    free(signal);
    free(a);
}
