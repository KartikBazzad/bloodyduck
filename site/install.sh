#!/bin/sh
# Installs BloodyDuck for macOS or Linux:
#   curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
# It downloads the newest release from GitHub, checks its hash, and puts one program in ~/.local/bin.
# BLOODYDUCK_DIR names another folder, and BLOODYDUCK_VERSION another version, such as 0.2.0.
set -eu

fail() { echo "install.sh: $*" >&2; exit 1; }

# Everything is in a function, so that nothing runs if the download of this file breaks off.
main() {
    from="${BLOODYDUCK_FROM:-https://github.com/KartikBazzad/bloodyduck/releases}"
    dir="${BLOODYDUCK_DIR:-$HOME/.local/bin}"

    case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) name=macos-arm64 ;;
    # Rosetta makes an Apple silicon Mac look like an Intel one.
    Darwin-x86_64) [ "$(sysctl -n sysctl.proc_translated 2>/dev/null)" = 1 ] || fail "Macs with Intel processors are not supported"
        name=macos-arm64 ;;
    Linux-x86_64 | Linux-amd64) name=linux-x64
        grep -qw avx2 /proc/cpuinfo 2>/dev/null || fail "this processor is too old: BloodyDuck needs AVX2 (Intel Haswell, AMD Zen, or newer)" ;;
    Linux-aarch64 | Linux-arm64) name=linux-arm64 ;;
    *) fail "there is no BloodyDuck for $(uname -s) on $(uname -m)" ;;
    esac

    if [ -n "${BLOODYDUCK_VERSION:-}" ]; then url="$from/download/v${BLOODYDUCK_VERSION#v}"; else url="$from/latest/download"; fi
    if command -v curl >/dev/null; then get() { curl -fsSL -o "$2" "$1"; }
    elif command -v wget >/dev/null; then get() { wget -qO "$2" "$1"; }
    else fail "curl or wget is needed"; fi

    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    file="bloodyduck-$name.tar.gz"
    echo "Downloading $url/$file"
    get "$url/$file" "$tmp/$file" || fail "the download failed"
    get "$url/SHA256SUMS" "$tmp/SHA256SUMS" || fail "the download of the hashes failed"
    want="$(awk -v f="$file" '$2 == f || $2 == "*" f { print $1 }' "$tmp/SHA256SUMS")"
    if command -v sha256sum >/dev/null; then got="$(sha256sum "$tmp/$file")"; else got="$(shasum -a 256 "$tmp/$file")"; fi
    [ -n "$want" ] && [ "${got%% *}" = "$want" ] || fail "the file does not match its hash, so nothing was installed"

    tar -xzf "$tmp/$file" -C "$tmp"
    "$tmp/bloodyduck/bloodyduck" -version >/dev/null || fail "the program does not run on this system"
    mkdir -p "$dir"
    # A new file and a rename, so that a BloodyDuck that is running is not disturbed.
    cp "$tmp/bloodyduck/bloodyduck" "$dir/.bloodyduck.new"
    chmod 755 "$dir/.bloodyduck.new"
    mv -f "$dir/.bloodyduck.new" "$dir/bloodyduck"
    echo "Installed $("$dir/bloodyduck" -version) in $dir"
    case ":$PATH:" in
    *":$dir:"*) echo "Start it with: bloodyduck" ;;
    *) echo "Start it with: $dir/bloodyduck"
       echo "To type only bloodyduck, add this line to your shell's settings: export PATH=\"$dir:\$PATH\"" ;;
    esac
}

main
