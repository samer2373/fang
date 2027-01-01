// A network with one hidden layer, trained one example at a time. Weights of a layer lie in one array, a row for each input.
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int64_t s;
static float next_float(void) {
    s = (s * 1103515245 + 12345) % 2147483648;
    return (float)(s >> 8) / 4194304.0f - 1.0f;
}
static float *floats(size_t n) {
    float *p = calloc(n, sizeof *p);
    if (!p) abort();
    return p;
}
typedef struct { size_t ins, outs; float *weights, *bias; } Layer;

static Layer layer(size_t ins, size_t outs) {
    Layer l = {ins, outs, floats(ins * outs), floats(outs)};
    for (size_t i = 0; i < ins * outs; i++) l.weights[i] = next_float() * 0.1f;
    return l;
}
static void forward(const Layer *l, const float *x, float *restrict out) {
    memcpy(out, l->bias, l->outs * sizeof *out);
    for (size_t i = 0; i < l->ins; i++) {
        const float *row = l->weights + i * l->outs;
        for (size_t j = 0; j < l->outs; j++) out[j] += x[i] * row[j];
    }
}
// `err` is what each output should change by; `out` gets the same for the inputs.
static void back(const Layer *l, const float *err, float *restrict out) {
    for (size_t i = 0; i < l->ins; i++) {
        const float *row = l->weights + i * l->outs;
        float sum = 0;
        for (size_t j = 0; j < l->outs; j++) sum += row[j] * err[j];
        out[i] = sum;
    }
}
static void learn(Layer *l, const float *x, const float *restrict err, float rate) {
    for (size_t i = 0; i < l->ins; i++) {
        float *restrict row = l->weights + i * l->outs;
        float v = x[i] * rate;
        for (size_t j = 0; j < l->outs; j++) row[j] += v * err[j];
    }
    for (size_t j = 0; j < l->outs; j++) l->bias[j] += err[j] * rate;
}
static size_t best(const float *x, size_t n) {
    size_t at = 0;
    for (size_t i = 0; i < n; i++) if (x[i] > x[at]) at = i;
    return at;
}

int main(void) {
    enum { INS = 128, HIDDEN = 96, OUTS = 10, COUNT = 2000 };
    s = 31;
    Layer teacher = layer(INS, OUTS);
    float *data = floats(COUNT * INS), out[OUTS], mid[HIDDEN], err[OUTS], mid_err[HIDDEN];
    static size_t labels[COUNT];
    for (size_t i = 0; i < COUNT * INS; i++) data[i] = next_float();
    for (size_t n = 0; n < COUNT; n++) {
        forward(&teacher, data + n * INS, out);
        labels[n] = best(out, OUTS);
    }
    Layer first = layer(INS, HIDDEN), second = layer(HIDDEN, OUTS);
    float loss = 0;
    int right = 0;
    for (int epoch = 0; epoch < 90; epoch++) {
        loss = 0;
        right = 0;
        for (size_t n = 0; n < COUNT; n++) {
            const float *x = data + n * INS;
            forward(&first, x, mid);
            for (size_t j = 0; j < HIDDEN; j++) mid[j] = mid[j] > 0 ? mid[j] : 0;
            forward(&second, mid, out);
            if (best(out, OUTS) == labels[n]) right++;
            for (size_t j = 0; j < OUTS; j++) {
                err[j] = (j == labels[n] ? 1.0f : 0.0f) - out[j];
                loss += err[j] * err[j];
            }
            back(&second, err, mid_err);
            learn(&second, mid, err, 0.01f);
            for (size_t j = 0; j < HIDDEN; j++) if (mid[j] <= 0) mid_err[j] = 0;
            learn(&first, x, mid_err, 0.01f);
        }
    }
    printf("%.5f %d\n", loss / (float)COUNT, right);
    Layer all[] = {teacher, first, second};
    for (int i = 0; i < 3; i++) {
        free(all[i].weights);
        free(all[i].bias);
    }
    free(data);
}
