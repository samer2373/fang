// An ordered map from int64_t to int64_t: a B-tree whose nodes lie in one array.
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { ORDER = 8, FULL = 2 * ORDER - 1 };
typedef struct { int64_t n; bool leaf; int64_t keys[FULL], vals[FULL]; int32_t kids[2 * ORDER]; } Node;
static Node *nodes;
static size_t count, cap, root, len;

static size_t node(bool leaf) {
    if (count == cap) {
        cap = cap ? cap * 2 : 16;
        nodes = realloc(nodes, cap * sizeof *nodes);
        if (!nodes) abort();
    }
    nodes[count] = (Node){.leaf = leaf};
    return count++;
}
// The first place in the node whose key is not below `key`.
static int64_t place(const Node *x, int64_t key) {
    int64_t i = 0;
    while (i < x->n && x->keys[i] < key) i++;
    return i;
}
static bool get(int64_t key, int64_t *val) {
    const Node *x = &nodes[root];
    while (true) {
        int64_t i = place(x, key);
        if (i < x->n && x->keys[i] == key) {
            *val = x->vals[i];
            return true;
        }
        if (x->leaf) return false;
        x = &nodes[x->kids[i]];
    }
}
// Splits the full child `i` of `at`; its middle key moves up.
static void split(size_t at, int64_t i) {
    size_t new = node(nodes[nodes[at].kids[i]].leaf);
    Node *x = &nodes[at], *left = &nodes[x->kids[i]], *right = &nodes[new];
    right->n = left->n = ORDER - 1;
    memcpy(right->keys, left->keys + ORDER, (ORDER - 1) * sizeof(int64_t));
    memcpy(right->vals, left->vals + ORDER, (ORDER - 1) * sizeof(int64_t));
    memcpy(right->kids, left->kids + ORDER, ORDER * sizeof(int32_t));
    memmove(x->keys + i + 1, x->keys + i, (x->n - i) * sizeof(int64_t));
    memmove(x->vals + i + 1, x->vals + i, (x->n - i) * sizeof(int64_t));
    memmove(x->kids + i + 2, x->kids + i + 1, (x->n - i) * sizeof(int32_t));
    x->keys[i] = left->keys[ORDER - 1];
    x->vals[i] = left->vals[ORDER - 1];
    x->kids[i + 1] = (int32_t)new;
    x->n++;
}
static void set(int64_t key, int64_t val) {
    if (nodes[root].n == FULL) {
        size_t top = node(false);
        nodes[top].kids[0] = (int32_t)root;
        root = top;
        split(root, 0);
    }
    size_t at = root;
    while (true) {
        Node *x = &nodes[at];
        int64_t i = place(x, key);
        if (i < x->n && x->keys[i] == key) {
            x->vals[i] = val;
            return;
        }
        if (x->leaf) {
            memmove(x->keys + i + 1, x->keys + i, (x->n - i) * sizeof(int64_t));
            memmove(x->vals + i + 1, x->vals + i, (x->n - i) * sizeof(int64_t));
            x->keys[i] = key;
            x->vals[i] = val;
            x->n++;
            len++;
            return;
        }
        if (nodes[x->kids[i]].n == FULL) {
            split(at, i);
            x = &nodes[at];
            if (x->keys[i] == key) {
                x->vals[i] = val;
                return;
            }
            if (x->keys[i] < key) i++;
        }
        at = x->kids[i];
    }
}
// Adds how many keys lie in lo..hi, and their values.
static void range(const Node *x, int64_t lo, int64_t hi, int64_t *found, int64_t *sum) {
    for (int64_t i = place(x, lo);; i++) {
        if (!x->leaf) range(&nodes[x->kids[i]], lo, hi, found, sum);
        if (i >= x->n || x->keys[i] >= hi) return;
        ++*found;
        *sum += x->vals[i];
    }
}

int main(void) {
    int64_t s = 3, found = 0, sum = 0, v;
    root = node(true);
    for (int64_t i = 0; i < 1000000; i++) {
        s = (s * 1103515245 + 12345) % 2147483648;
        set((s >> 8) % 4000000, i);
    }
    for (int64_t i = 0; i < 1000000; i++) {
        s = (s * 1103515245 + 12345) % 2147483648;
        if (get((s >> 8) % 4000000, &v)) {
            found++;
            sum += v;
        }
    }
    printf("%zu %zu %" PRId64 " %" PRId64 "\n", len, count, found, sum);
    found = sum = 0;
    for (int64_t i = 0; i < 2000; i++) range(&nodes[root], i * 1900, i * 1900 + 20000, &found, &sum);
    printf("%" PRId64 " %" PRId64 "\n", found, sum);
    free(nodes);
}
