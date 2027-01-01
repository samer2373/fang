#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { int32_t dist, at; } Step;
static Step *heap;
static size_t len, cap;

static void push(Step s) {
    if (len == cap) {
        cap = cap ? cap * 2 : 64;
        heap = realloc(heap, cap * sizeof *heap);
        if (!heap) abort();
    }
    size_t i = len++;
    while (i && s.dist < heap[(i - 1) / 2].dist) {
        heap[i] = heap[(i - 1) / 2];
        i = (i - 1) / 2;
    }
    heap[i] = s;
}
static Step pop(void) {
    Step top = heap[0], last = heap[--len];
    size_t i = 0;
    while (1) {
        size_t k = 2 * i + 1;
        if (k >= len) break;
        if (k + 1 < len && heap[k + 1].dist < heap[k].dist) k++;
        if (last.dist <= heap[k].dist) break;
        heap[i] = heap[k];
        i = k;
    }
    heap[i] = last;
    return top;
}

int main(void) {
    const int64_t w = 2000;
    static const int dx[] = {1, -1, 0, 0}, dy[] = {0, 0, 1, -1};
    int32_t *cost = malloc(w * w * sizeof *cost), *dist = malloc(w * w * sizeof *dist);
    if (!cost || !dist) abort();
    int64_t s = 11;
    for (int64_t i = 0; i < w * w; i++) {
        s = (s * 1103515245 + 12345) % 2147483648;
        cost[i] = (int32_t)((s >> 8) % 9 + 1);
        dist[i] = INT32_MAX;
    }
    dist[0] = 0;
    push((Step){0, 0});
    while (len) {
        Step st = pop();
        if (st.dist > dist[st.at]) continue;
        int64_t x = st.at % w, y = st.at / w;
        for (int k = 0; k < 4; k++) {
            int64_t nx = x + dx[k], ny = y + dy[k];
            if (nx < 0 || ny < 0 || nx >= w || ny >= w) continue;
            int64_t to = ny * w + nx;
            int32_t d = st.dist + cost[to];
            if (d < dist[to]) {
                dist[to] = d;
                push((Step){d, (int32_t)to});
            }
        }
    }
    int32_t far = 0;
    int64_t sum = 0;
    for (int64_t i = 0; i < w * w; i++) {
        if (dist[i] > far) far = dist[i];
        sum += dist[i];
    }
    printf("%" PRId32 " %" PRId32 " %" PRId64 "\n", dist[w * w - 1], far, sum);
    free(heap);
    free(cost);
    free(dist);
}
