The SQL that people type every day now runs. In a list of 82 common statements, 47 work, up from 7 in 0.1.

**New**
- Subqueries that read the row they are in, `LATERAL` joins, and `WITH RECURSIVE`.
- `ROLLUP`, `CUBE` and `GROUPING SETS`; `PIVOT` and `UNPIVOT`.
- `ASOF` joins, which match by the nearest time.
- Views, default values, `ALTER TABLE`, and `RETURNING`.
- `SUMMARIZE` and `DESCRIBE`, and `* EXCLUDE`, `* REPLACE` and `COLUMNS(*)`.

The [guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/GUIDE.md) shows most of these, and the
[SQL reference](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md) has all of them, with what is
still missing.

**Install or update,** on macOS 15 or newer with Apple silicon, or on Linux with x86-64 (with AVX2) or arm64:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. It holds one program. The Linux programs are static and run on any
distribution.

**Your files:** this version reads database files from 0.1, and later versions will read the files of this one.
0.1 can open files from this version too, unless they have a view or a default value. BloodyDuck is young, and
Blood is pre-alpha, so keep your original data.
