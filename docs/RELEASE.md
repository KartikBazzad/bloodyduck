Files larger than memory now go in and out, and regular expressions work.

**New**
- **Imports, exports and results larger than memory.** They are worked on a part at a time, within the memory limit. An
  export that fails leaves the old file as it was.
- **Faster CSV.** All cores read a file together, and only the columns a query needs. Importing 174 MB takes 0.19 s, down
  from 0.35 s.
- **Regular expressions** with DuckDB's syntax: `~`, `SIMILAR TO`, `regexp_matches`, `regexp_full_match`, `regexp_extract`,
  `regexp_replace` and `regexp_escape`. No pattern can make them hang.
- **Columns by name:** `COLUMNS('_id$')` and `* LIKE 'a%'`.
- **Strings** like `E'a\tb'` and `$$it's$$`.
- **Tab** offers only tables after `FROM` and `JOIN`.

**Changed:** `similar` is now a reserved word, as in DuckDB. A column of that name needs double quotes.

The [guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/GUIDE.md) is the place to start, and the
[SQL reference](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md) has everything that works, with what is
still missing.

**Install or update,** on macOS 15 or newer with Apple silicon, or on Linux with x86-64 (with AVX2) or arm64:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. It holds one program. The Linux programs are static and run on any
distribution.

**Your files:** this version reads database files from 0.1 and 0.2, and later versions will read the files of this one.
0.2 can open files from this version too, except that it can't run views that use the new SQL. 0.1 can't open files with a
view or a default value. BloodyDuck is young, and Blood is pre-alpha, so keep your original data.
