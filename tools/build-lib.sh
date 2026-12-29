#!/bin/sh
# Builds BloodyDuck as a library for C and other languages. lib/bloodyduck.h says how to use it.
#   tools/build-lib.sh                        for this machine: bin/libbloodyduck.dylib or bin/libbloodyduck.so
#   tools/build-lib.sh linux-x64 linux-arm64  for Linux, also on macOS: bin/linux-x64/libbloodyduck.so and so on
# Needs Blood and clang 16 or newer, and zig 0.17 for Linux.
set -e
cd "$(dirname "$0")/.."
mkdir -p bin
version="$(sed -n 's/^ *version: "\(.*\)"/\1/p' package.blood)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
flags="-O2 -std=gnu11 -Wall -Wextra -fPIC -fvisibility=hidden -DBDUCK_VERSION=\"$version\" -Ilib"
# Only the functions of the header can be seen from outside.
names="$(sed -n 's/^BDUCK_API .*\(bduck_[a-z0-9_]*\)(.*/\1/p' lib/bloodyduck.h)"

macos() {
    blood build bloodyduck --emit staticlib -o "$tmp/libengine.a"
    for n in $names; do echo "_$n"; done > "$tmp/names"
    clang $flags -mmacosx-version-min=15.0 -dynamiclib -Wl,-dead_strip -Wl,-exported_symbols_list,"$tmp/names" \
        -install_name @rpath/libbloodyduck.dylib lib/bloodyduck.c lib/given.c "$tmp/libengine.a" -o bin/libbloodyduck.dylib
    strip -x bin/libbloodyduck.dylib
    codesign -s - -f bin/libbloodyduck.dylib 2> /dev/null
}

# linux ARCH OUT. It works with glibc 2.28 and newer, that is, with systems from 2018 on.
linux() {
    LINUX_ARCH="$1" BLOOD_CC="$PWD/tools/linux-cc" blood build bloodyduck --emit staticlib --target "linux-$1" -o "$tmp/libengine-$1.a"
    { echo "{ global:"; for n in $names; do echo "$n;"; done; echo "local: *; };"; } > "$tmp/names"
    case "$1" in x64) cpu=x86_64 ;; arm64) cpu=aarch64 ;; *) echo "there is no build for linux-$1" >&2; exit 1 ;; esac
    mkdir -p "$(dirname "$2")"
    zig cc -target "$cpu-linux-gnu.2.28" $flags -s -shared -Wl,-z,defs -Wl,--gc-sections -Wl,--version-script="$tmp/names" -Wl,-soname,libbloodyduck.so \
        lib/bloodyduck.c lib/given.c "$tmp/libengine-$1.a" -lm -lpthread -ldl -o "$2"
}

if [ $# -gt 0 ]; then
    for t in "$@"; do linux "${t#linux-}" "bin/$t/libbloodyduck.so"; done
elif [ "$(uname)" = Darwin ]; then macos
else case "$(uname -m)" in x86_64) linux x64 bin/libbloodyduck.so ;; *) linux arm64 bin/libbloodyduck.so ;; esac
fi
