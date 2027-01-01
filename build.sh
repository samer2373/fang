#!/bin/sh
# Builds Fang from the C seed, then has it rebuild itself until the output stops changing. Result: ./fang
# (bootstrap/check.sh shows that the seed is made from the source and nothing else.)
# Needs clang (Linux: apt install clang; macOS: xcode-select --install) or zig (FANG_CC="zig cc").
set -e
cd "$(dirname "$0")"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
CC=${FANG_CC:-clang}
FLAGS="-x c -O1 -std=gnu11 -w -fwrapv -fno-math-errno -fno-stack-protector -fno-strict-aliasing -fno-sanitize=undefined -ffp-contract=off"
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) FLAGS="$FLAGS -nostdlib -static -march=x86-64-v2"; NATIVE=1 ;;
    Linux-aarch64) FLAGS="$FLAGS -nostdlib -static -mno-outline-atomics" ;;
    Linux-*) FLAGS="$FLAGS -nostdlib -static" ;;
esac
echo "1/4 seed: $CC bootstrap/fang.c"
$CC $FLAGS bootstrap/fang.c -o "$T/seed"
[ -z "$SEED_ONLY" ] || { mv "$T/seed" ./fang; exit 0; }     # for bootstrap/check.sh
if [ -n "$NATIVE" ]; then
    echo "2/4 the seed compiles the current source with the native backend"
    "$T/seed" build --dev src/main.fang -o "$T/a"
    echo "3/4 that compiler compiles itself (native, then optimized)"
    "$T/a" build --dev src/main.fang -o "$T/b"
    "$T/b" build --release src/main.fang -o "$T/c"
    echo "4/4 checking the fixed point"
    "$T/b" build --dev src/main.fang -o "$T/d"
    "$T/c" build --dev src/main.fang -o "$T/e"
    cmp "$T/b" "$T/d" && cmp "$T/b" "$T/e"
else
    echo "2/4 the seed translates the current source"
    "$T/seed" emit-c src/main.fang > "$T/a.c"
    $CC $FLAGS "$T/a.c" -o "$T/b"
    echo "3/4 that compiler compiles itself, optimized"
    "$T/b" build --release src/main.fang -o "$T/c"
    echo "4/4 checking the fixed point"
    "$T/b" emit-c src/main.fang > "$T/b.c"
    "$T/c" emit-c src/main.fang > "$T/c.c"
    cmp "$T/b.c" "$T/c.c"
fi
mv "$T/c" ./fang
echo "ok: ./fang ($(wc -c < fang | tr -d ' ') bytes)"
