#!/bin/sh
# Builds Fang from the C seed, then has it rebuild itself until the output stops changing.
# Needs: Linux x86-64 and clang. Result: ./fang
set -e
cd "$(dirname "$0")"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
CC=${FANG_CC:-clang}
echo "1/4 seed: $CC bootstrap/fang.c"
$CC -x c -O1 -std=gnu11 -w -nostdlib -static -fwrapv -fno-math-errno -fno-stack-protector -fno-strict-aliasing \
    -march=x86-64-v2 -DFANG_STRICT bootstrap/fang.c -o "$T/seed"
echo "2/4 the seed compiles the current source with the native backend"
"$T/seed" build --dev src/main.fang -o "$T/a"
echo "3/4 that compiler compiles itself (native, then optimized)"
"$T/a" build --dev src/main.fang -o "$T/b"
"$T/b" build --release src/main.fang -o "$T/c"
echo "4/4 checking the fixed point"
"$T/b" build --dev src/main.fang -o "$T/d"
"$T/c" build --dev src/main.fang -o "$T/e"
cmp "$T/b" "$T/d" && cmp "$T/b" "$T/e"
mv "$T/c" ./fang
echo "ok: ./fang ($(wc -c < fang) bytes)"
