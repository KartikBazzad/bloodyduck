#!/bin/sh
# Builds BloodyDuck for Linux, on Linux or macOS: bin/bloodyduck-linux-x64 and bin/bloodyduck-linux-arm64.
# Needs Blood, clang 16 or newer, and zig 0.17. Usage: tools/build-linux.sh [x64] [arm64]
set -e
cd "$(dirname "$0")/.."
mkdir -p bin
for arch in ${@:-x64 arm64}; do
    out="bin/bloodyduck-linux-$arch"
    LINUX_ARCH="$arch" BLOOD_CC="$PWD/tools/linux-cc" blood build bloodyduck.main --target "linux-$arch" -o "$out"
    file "$out" | grep -q "static" || { echo "$out needs libraries from the system it runs on:"; file "$out"; exit 1; }
done
