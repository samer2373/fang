#include <inttypes.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { N = 1400 };
static int64_t s;
static double next_float(void) {
    s = (s * 1103515245 + 12345) % 2147483648;
    return (double)(s >> 8) / 4194304.0 - 1.0;
}
// a = L * U in place, with rows swapped; false if the matrix is singular.
static bool factor(double (*a)[N], int *order) {
    for (int i = 0; i < N; i++) order[i] = i;
    for (int k = 0; k < N; k++) {
        int p = k;
        for (int i = k + 1; i < N; i++) if (fabs(a[i][k]) > fabs(a[p][k])) p = i;
        if (a[p][k] == 0) return false;
        if (p != k) {
            for (int j = 0; j < N; j++) {
                double t = a[k][j];
                a[k][j] = a[p][j];
                a[p][j] = t;
            }
            int t = order[k];
            order[k] = order[p];
            order[p] = t;
        }
        const double *restrict pivot = a[k];
        for (int i = k + 1; i < N; i++) {
            double *restrict row = a[i];
            double f = row[k] /= pivot[k];
            for (int j = k + 1; j < N; j++) row[j] -= f * pivot[j];
        }
    }
    return true;
}
static void solve(double (*lu)[N], const int *order, const double *b, double *x) {
    for (int i = 0; i < N; i++) {
        double t = b[order[i]];
        for (int j = 0; j < i; j++) t -= lu[i][j] * x[j];
        x[i] = t;
    }
    for (int i = N - 1; i >= 0; i--) {
        double t = x[i];
        for (int j = i + 1; j < N; j++) t -= lu[i][j] * x[j];
        x[i] = t / lu[i][i];
    }
}
int main(void) {
    double (*a)[N] = malloc(sizeof(double[N][N])), (*lu)[N] = malloc(sizeof(double[N][N]));
    double b[N], x[N], total = 0, worst = 0;
    int order[N];
    if (!a || !lu) abort();
    s = 8;
    for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) a[i][j] = next_float();
    for (int i = 0; i < N; i++) b[i] = next_float();
    memcpy(lu, a, sizeof(double[N][N]));
    if (!factor(lu, order)) {
        puts("singular");
        return 0;
    }
    for (int round = 0; round < 20; round++) {
        solve(lu, order, b, x);
        for (int i = 0; i < N; i++) {
            double t = -b[i];
            for (int j = 0; j < N; j++) t += a[i][j] * x[j];
            worst = fmax(worst, fabs(t));
        }
        for (int i = 0; i < N; i++) total += x[i];
        b[round] += 1.0;
    }
    printf("%.6f %s\n", total, worst < 0.00000001 ? "true" : "false");
    free(a);
    free(lu);
}
