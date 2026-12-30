BloodyDuck works inside your own programs now, and for many of them at once: there is a Python package, a C library and a
server that speaks PostgreSQL's protocol. It also has the types that were missing, and groups about as fast as DuckDB.

**New**
- **[Python](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/PYTHON.md):** `con.execute(sql).df()` gives a pandas
  table, and Arrow, polars and plain values work too. A query can also read a pandas, Arrow or polars table by the name of
  its variable, without a copy.
- **[C](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/C.md):** a library with a small header, with parameters and
  Arrow results.
- **[A server](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SERVER.md):** `bloodyduck serve birds.bdb` lets `psql`
  and the PostgreSQL drivers of other languages use a database, 100 at a time. It has passwords but no encryption yet, so only programs
  on the same computer can connect until you say otherwise.
- **Several programs on one file:** everyone can read at any time, and those who write take turns.
- **The missing types:** `MAP`, `BLOB`, `TIME`, `INTERVAL` and `TIMESTAMP WITH TIME ZONE`, in tables, files, Python and C.
- **`DECIMAL` with all 38 digits.** It had about 18 before.
- **Savepoints:** `SAVEPOINT`, `ROLLBACK TO` and `RELEASE` take back a part of a transaction.

**Faster:** the 22 TPC-H queries take 210 ms together instead of 280, and on average 0.76 times as long as in DuckDB. Most
of that comes from `GROUP BY`.

**Changed**
- `now()` has a time zone, as in DuckDB. So do times in JSON files that end in `Z` or an offset.
- A MAP in a Parquet file is a map, and no longer a list of structs. Objects in JSON files that have ever new fields are
  maps too, where they were JSON.
- `range()` and `generate_series()` over dates refuse a step of zero.

[What is still missing](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/SQL.md#not-supported) is in the SQL reference.
Indexes and primary keys come next.

**Install or update,** on macOS 15 or newer with Apple silicon, or on Linux with x86-64 (with AVX2) or arm64:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

or take the file for your system from below. `bloodyduck-...tar.gz` holds the program, `libbloodyduck-...tar.gz` the C library, and
`.whl` is the Python package, for `pip install`. The Linux programs are static and run on any distribution. The library
and the package need glibc 2.28 or newer there.

**Your files:** this version reads database files from 0.1 to 0.6, and later versions will read the files of this one.
Going back works too, except that 0.6 and older can't open a file while a table in it has a column with one of the new types or a
`DECIMAL` of more than 18 digits. Nor can 0.5 and older open one with a JSON column, 0.4 and older one with a struct
column, or 0.3 and older one with a list column. After you drop the last one, run `CHECKPOINT` once. 0.1 also can't open files
with a view or a default value. Versions up to 0.6 keep a file to themselves while they have it open. BloodyDuck is
young, and Blood is pre-alpha, so keep your original data.
