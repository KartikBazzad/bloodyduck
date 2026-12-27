#!/bin/sh
# Builds the engine for the browser: site/bloodyduck.wasm
set -e
cd "$(dirname "$0")/.."
BLOOD_WASM_LD="$PWD/tools/wasm-ld" blood build bloodyduck --target wasm32-unknown-unknown --emit cdylib -o site/bloodyduck.wasm
chmod 644 site/bloodyduck.wasm
