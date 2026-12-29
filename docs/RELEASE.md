BloodyDuck reads and writes JSON now, and Parquet files can hold lists and structs. This version also fixes queries that
could take minutes for no good reason.

**Fixed**
- **Very slow `DISTINCT`, `GROUP BY`, `EXCEPT` and the like** over several columns, when the last one was NULL in many
  rows. A `SELECT DISTINCT` over 100,000 such rows took 25 seconds in 0.5, and takes 7 milliseconds now.
- **A crash** when `COPY` with `PARTITION_BY` wrote structs with a NULL in them.

**New**
- **JSON files are tables:** `SELECT * FROM 'events.json'` works for one object on each line and for one big array. The
  types are worked out for you, or named with `read_json(file, columns={...})`. Objects become structs, and arrays lists.
- **`COPY ... TO 'out.json'`** writes them, also into a folder for each value.
- **JSON in a column:** there is a type `JSON`, with `->`, `->>` and some 25 functions, such as `json_extract`,
  `json_group_array` and `json_merge_patch`.
- **Lists, structs and JSON in Parquet files,** read and written, however deep they are nested. Other programs can read
  these files too. A MAP is read as a list of structs.

**Changed:** a name in quotes that ends in `.json`, `.jsonl` or `.ndjson` is read as JSON. It was read as CSV before, and
`read_csv` still does that.

The [guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/GUIDE.md#json) shows how to work with JSON, and the
[SQL reference](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md) has everything that works, with what is
still missing.

**Install or update,** on macOS 15 or newer with Apple silicon, or on Linux with x86-64 (with AVX2) or arm64:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. It holds one program. The Linux programs are static and run on any
distribution.

**Your files:** this version reads database files from 0.1 to 0.5, and later versions will read the files of this one.
Going back works too, except that 0.5 and older can't open a file while a table in it has a JSON column, nor 0.4 and
older one with a struct column, nor 0.3 and older one with a list column. After you drop the last one, run `CHECKPOINT`
once. 0.1 also can't open files with a view or a default value. BloodyDuck is young, and Blood is pre-alpha, so keep your
original data.
