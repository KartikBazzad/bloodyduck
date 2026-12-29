Columns can hold structs now: several values that belong together, each with a name. This version also fixes a bug in
which `NOT IN` could lose rows, so please update.

**Fixed**
- **`x IN (a, b)` with columns in the brackets:** if one of them had a NULL in some row, other rows could get NULL as
  their answer too. `WHERE x NOT IN (a, b)` then left out rows that belong in the result. Lists of constants and
  subqueries were not affected.
- **Crashes** from arithmetic on two lists, from some 500 conditions joined by `OR`, and from very deep nesting. `[1] + [2]`
  joins the lists, thousands of conditions work, and too deep nesting is an error with a reason.
- **Joins in double brackets,** as in `((a JOIN b ON ...) JOIN c ON ...)`, were refused.

**New**
- **Structs:** a column can be `STRUCT(name VARCHAR, age INT)`. Write one as `{'name': 'Ann', 'age': 3}`, and take a field
  out with `bird.name`. Sorting, grouping, joining and comparing work as for any other column, and structs and lists can
  hold each other.
- **`unnest()` and `bird.*`** turn the fields into columns.
- **Several columns at once:** `WHERE (species, day) IN (SELECT species, max(day) ...)`.
- **13 functions**, such as `struct_pack`, `struct_update` and `struct_keys`.
- **CSV files** hold structs as text, and read back into struct columns. Parquet files can't hold them yet.

The [guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/GUIDE.md) is the place to start, and the
[SQL reference](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md) has everything that works, with what is
still missing.

**Install or update,** on macOS 15 or newer with Apple silicon, or on Linux with x86-64 (with AVX2) or arm64:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. It holds one program. The Linux programs are static and run on any
distribution.

**Your files:** this version reads database files from 0.1 to 0.4, and later versions will read the files of this one.
Going back works too, except that 0.4 and older can't open a file while a table in it has a struct column, nor 0.3 and
older one with a list column. After you drop the last one, run `CHECKPOINT` once. 0.1 also can't open files with a view
or a default value. BloodyDuck is young, and Blood is pre-alpha, so keep your original data.
