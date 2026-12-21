#!/bin/sh
# Build JunWan666/dufs v1.1.0 static musl binaries on the Linux build server.
# Usage: build-dufs.sh [src-dir] [out-dir]
set -eu

SRC=${1:-"$HOME/ImageBuilder/dufs-src"}
OUT=${2:-"$HOME/ImageBuilder/artifacts/bin"}
export PATH="$HOME/.cargo/bin:$PATH"

rustup target add x86_64-unknown-linux-musl aarch64-unknown-linux-musl >/dev/null

cd "$SRC"
git fetch --tags --quiet origin
git checkout --quiet v1.1.0

cargo zigbuild --release --target x86_64-unknown-linux-musl
cargo zigbuild --release --target aarch64-unknown-linux-musl

mkdir -p "$OUT"
cp target/x86_64-unknown-linux-musl/release/dufs "$OUT/dufs-x86_64"
cp target/aarch64-unknown-linux-musl/release/dufs "$OUT/dufs-aarch64"
chmod 0755 "$OUT/dufs-x86_64" "$OUT/dufs-aarch64"
file "$OUT/dufs-x86_64" "$OUT/dufs-aarch64"

