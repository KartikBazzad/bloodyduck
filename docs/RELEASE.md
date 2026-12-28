The first version with programs to download, for macOS 15 or newer on Apple silicon, and for Linux on x86-64
(with AVX2) and arm64. The Linux programs are static and run on any distribution.

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. It holds one program.

**What it does:** reads and writes Parquet and CSV, one file or thousands; speaks much of DuckDB's SQL; keeps
tables in one file, with transactions that survive a crash; and moves work that does not fit in memory to disk. The
[guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/GUIDE.md) starts from nothing, and the
[SQL reference](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md) says what is missing.

**A promise:** later versions will read the database files that this one writes. BloodyDuck is young, and Blood is
pre-alpha, so keep your original data.
