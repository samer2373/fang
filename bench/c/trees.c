#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

typedef struct Node { struct Node *left, *right; } Node;

static Node *build(Node **cursor, int64_t d) {
    Node *root = (*cursor)++;
    root->left = d ? build(cursor, d-1) : NULL;
    root->right = d ? build(cursor, d-1) : NULL;
    return root;
}

static size_t count(const Node *n) {
    return n->left ? 1 + count(n->left) + count(n->right) : 1;
}

int main(void) {
    Node *arena = malloc(((1 << 19) - 1) * sizeof *arena);
    if (!arena) return 1;
    size_t total = 0;
    for (int i = 0; i < 200; i++) {
        Node *cursor = arena;
        total += count(build(&cursor, 18));
    }
    printf("%zu\n", total);
    free(arena);
}
