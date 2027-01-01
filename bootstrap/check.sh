#!/bin/sh
# Is bootstrap/fang.c what it says: the compiler's source, translated by itself? Nobody can read six megabytes of C, but everybody can make them again.
#   bootstrap/check.sh            with the compiler of version 1.0.0, made by clang from the file that was here then
#   bootstrap/check.sh FANG       with a compiler of your own choice, such as one from a release, or one you built long ago
# The other compiler translates the source that the file was made from, the result translates it once more, and that must be bootstrap/fang.c byte by byte.
# Something hidden in the file, and not in the source, would have to be in the other compiler, too. Needs git with the history, and clang.
set -eu
cd "$(dirname "$0")/.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
made=$(git log -1 --format=%H -- bootstrap/fang.c)
git show "$made:bootstrap/fang.c" | cmp - bootstrap/fang.c || { echo "bootstrap/fang.c is not the one that was committed" >&2; exit 1; }
if [ $# -gt 0 ]; then
    other=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
else
    mkdir "$T/first" && git archive v1.0.0 | tar xf - -C "$T/first" && cp build.sh "$T/first/" && SEED_ONLY=1 "$T/first/build.sh" > /dev/null && other=$T/first/fang
fi
mkdir "$T/src" && git archive "$made" | tar xf - -C "$T/src" && cd "$T/src"
"$other" build --dev src/main.fang -o "$T/a"
"$T/a" emit-c src/main.fang > "$T/fang.c"
cmp "$T/fang.c" bootstrap/fang.c || { echo "bootstrap/fang.c is NOT what the source of $made gives" >&2; exit 1; }
echo "ok: bootstrap/fang.c is the source of $(echo "$made" | cut -c1-12), translated; $(sha256sum bootstrap/fang.c 2> /dev/null || shasum -a 256 bootstrap/fang.c)"
