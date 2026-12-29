Columns can hold lists now, and there is a lot you can do with them.

**New**
- **Lists:** a column can be `INT[]`, `VARCHAR[]` or a list of lists. Sorting, grouping, joining and comparing work as for
  any other column.
- **`list()`** (or `array_agg()`) collects rows into a list, and **`unnest()`** turns a list back into rows, in the select
  list or in `FROM`, also `WITH ORDINALITY`.
- **Parts of a list:** `l[1]`, `l[-1]`, `l[2:3]`. This works on text too.
- **Lambdas:** `list_transform(l, lambda x: x * 10)`, `list_filter`, `list_reduce`, and `[x * 10 for x in l if x > 2]`.
- **About 50 functions**, from `list_sort` and `list_contains` to `list_cosine_similarity`.
- **Text into lists:** `string_split`, `regexp_extract_all` and `regexp_split_to_array`.
- **CSV files** hold lists as text, and read back into list columns. Parquet files can't hold them yet.

The [guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/GUIDE.md) is the place to start, and the
[SQL reference](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md) has everything that works, with what is
still missing.

**Install or update,** on macOS 15 or newer with Apple silicon, or on Linux with x86-64 (with AVX2) or arm64:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. It holds one program. The Linux programs are static and run on any
distribution.

**Your files:** this version reads database files from 0.1, 0.2 and 0.3, and later versions will read the files of this
one. Going back works too, except that no older version can open a file while a table in it has a list column. After you
drop the last one, run `CHECKPOINT` once. 0.1 also can't open files with a view or a default value. BloodyDuck is young,
and Blood is pre-alpha, so keep your original data.
