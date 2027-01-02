#!/bin/sh
# Installs the Fang compiler, one file, into ~/.local/bin (or $FANG_DIR), after comparing its checksum.
#   curl -fsSL https://samer2373.github.io/fang/install.sh | sh
# Who built a file, and from which commit, GitHub says: gh attestation verify fang-linux-x64.tar.gz -R samer2373/fang
# FANG_VERSION=v1.3.0 picks a version. Windows: take the zip from https://github.com/samer2373/fang/releases
set -eu
main() {
    case "$(uname -s)-$(uname -m)" in
        Linux-x86_64) t=linux-x64 ;;
        Linux-aarch64 | Linux-arm64) t=linux-arm64 ;;
        Darwin-arm64) t=macos-arm64 ;;
        Darwin-x86_64) t=macos-x64 ;;
        *) echo "there is no ready-made Fang for $(uname -s) on $(uname -m); ./build.sh in the source makes one" >&2; exit 1 ;;
    esac
    dir=${FANG_DIR:-$HOME/.local/bin}
    from=https://github.com/samer2373/fang/releases/${FANG_VERSION:+download/}${FANG_VERSION:-latest/download}
    from=${FANG_FROM:-$from}
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL --proto-redir =https "$from/fang-$t.tar.gz" -o "$tmp/fang-$t.tar.gz"
    curl -fsSL --proto-redir =https "$from/SHA256SUMS" -o "$tmp/sums"
    (cd "$tmp" && grep "  fang-$t.tar.gz\$" sums > one && if command -v sha256sum > /dev/null; then sha256sum -c one > /dev/null; else shasum -a 256 -c one > /dev/null; fi) ||
        { echo "the checksum of fang-$t.tar.gz is wrong; nothing was installed" >&2; exit 1; }
    tar xzf "$tmp/fang-$t.tar.gz" -C "$tmp"
    mkdir -p "$dir"
    mv "$tmp/fang/fang" "$dir/fang.new" && chmod 755 "$dir/fang.new" && mv "$dir/fang.new" "$dir/fang"
    echo "$("$dir/fang" version) is now $dir/fang"
    case ":$PATH:" in *":$dir:"*) ;; *) echo "add it to your PATH: export PATH=\"$dir:\$PATH\"" ;; esac
    [ "$t" = linux-x64 ] || command -v clang > /dev/null || command -v zig > /dev/null || echo "it needs clang or zig to build programs here"
}
main
