#!/usr/bin/env python3
"""Packs the Python package with the library for one system: out/bloodyduck-VERSION-py3-none-SYSTEM.whl

build-wheel.py LIBRARY NAME [FOLDER]     NAME is macos-arm64, linux-x64 or linux-arm64

A wheel is a zip file, and this one works with every Python from 3.9 on. Needs only Python.
"""
import base64, hashlib, pathlib, re, sys, zipfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
TAGS = {"macos-arm64": "macosx_15_0_arm64", "linux-x64": "manylinux_2_28_x86_64", "linux-arm64": "manylinux_2_28_aarch64"}

library, name = pathlib.Path(sys.argv[1]), sys.argv[2]
folder = pathlib.Path(sys.argv[3] if len(sys.argv) > 3 else ROOT / "out")
version = re.search(r'version: "(.*?)"', (ROOT / "package.blood").read_text())[1]
tag = f"py3-none-{TAGS[name]}"
info = f"bloodyduck-{version}.dist-info"
files = {f"bloodyduck/{p.name}": p.read_bytes() for p in sorted((ROOT / "python/bloodyduck").glob("*.py"))}
files[f"bloodyduck/libbloodyduck.{'dylib' if name.startswith('macos') else 'so'}"] = library.read_bytes()
files["bloodyduck_extension.py"] = (ROOT / "extensions/bloodyduck_extension.py").read_bytes()
files[f"{info}/licenses/LICENSE"] = (ROOT / "LICENSE").read_bytes()
files[f"{info}/METADATA"] = f"""Metadata-Version: 2.4
Name: bloodyduck
Version: {version}
Summary: An analytical SQL database in your program, written in Blood
License-Expression: MIT
License-File: LICENSE
Project-URL: Homepage, https://kartikbazzad.github.io/bloodyduck/
Project-URL: Source, https://github.com/KartikBazzad/bloodyduck
Requires-Python: >=3.9
Description-Content-Type: text/markdown

{(ROOT / "python/README.md").read_text()}""".encode()
files[f"{info}/WHEEL"] = f"Wheel-Version: 1.0\nGenerator: bloodyduck\nRoot-Is-Purelib: false\nTag: {tag}\n".encode()
def line(n, b): return f"{n},sha256={base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip('=')},{len(b)}\n"
files[f"{info}/RECORD"] = ("".join(line(n, b) for n, b in files.items()) + f"{info}/RECORD,,\n").encode()
folder.mkdir(parents=True, exist_ok=True)
out = folder / f"bloodyduck-{version}-{tag}.whl"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n, b in files.items():
        i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
        i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, (0o755 if "lib" in n.rsplit("/", 1)[-1][:3] else 0o644) << 16
        z.writestr(i, b)
print(f"{out} ({out.stat().st_size / 1e6:.1f} MB)")
