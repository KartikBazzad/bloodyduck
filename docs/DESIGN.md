# BloodyDuck design

BloodyDuck is an embedded analytical SQL database in the style of DuckDB, written in Blood.
It runs in one process, stores tables by column, and executes queries in small vectors on
every core.

## What the measurements decided

Throwaway loops, 24.6M rows, Apple M4, Blood 0.0.25 against DuckDB 2.0.0, one run at a time.
The Blood side has no SQL layer, so it is a ceiling for the engine, not a result.

| Query | Blood loop | DuckDB | Decision |
|---|---|---|---|
| `sum(v)` | 1.9 ms | 3 ms | Plain wrapping loops vectorize. No hand-written `i64` SIMD is needed. |
| filter + group, 100 groups | 6 ms | 10 ms | Find group ids first, then update aggregates in separate loops. |
| filter + group, 1M groups | 235 ms | 68 ms | 86% was one serial merge. Merge must be partitioned and parallel. |

Per 2,048 values: a checked sum took 507 ns, a wrapping sum 118 ns and a sum split into two
halves 194 ns. `SUM` uses the split form, which detects overflow without slowing down.
The standard `Map` took 2.5 times as long as a purpose-built group table.

## Layers

```text
SQL text -> lexer -> parser -> binder -> optimizer -> pipelines -> result
                                 |                        |
                              catalog  <-------------  storage
```

- **Types:** BOOLEAN, BIGINT, DOUBLE, VARCHAR, DECIMAL, DATE, TIMESTAMP. Smaller integer names map
  to BIGINT.
- **DECIMAL(w,s)** is a 64-bit integer times 10^s, so it uses the integer code for filters,
  joins, grouping, sorting and min/max skipping. Types, rounding and overflow follow DuckDB:
  numbers written with a point are DECIMAL, `/` gives DOUBLE, products add their scales, and sums
  widen to 38 digits. A constant in a comparison is rewritten to the column's scale when that is
  exact, so row groups can still be skipped.
- **Columns:** one flat struct holding typed vectors plus a validity vector that is empty when
  nothing is null. Tables are split into row groups of 122,880 rows with min/max per column.
- **Expressions:** a tree evaluated one vector (2,048 rows) at a time. Column references borrow
  the stored data and copy nothing.
- **Pipelines:** workers take row groups from a shared counter and push vectors through filters,
  projections and join probes into a sink. Aggregation, join build and sort end a pipeline.
- **Aggregation:** each worker has its own table. Large results are split by hash into 64
  partitions, and the partitions are merged in parallel.
  - `sum(x)` and `avg(x)` share one state.
  - With 16 groups or fewer, each group has four running totals that take turns, because adding
    to a single total has to wait for the addition before it.
  - A single integer key is hashed so that 8 neighbouring keys share a cache line. Stored keys
    often come in order, and then most lookups hit memory that was just used.
  - `string_agg`, `median`, quantiles and `mode` keep their values, in columns that all groups
    share. The others that need rows, such as `arg_min` and `first`, keep one row per group. Each
    row carries its place in the input, so the answer never depends on which worker came first:
    without an `ORDER BY`, `string_agg` joins text in input order, `arg_min` takes the first of
    equal keys, and `mode` the first of equally frequent values. DuckDB leaves these to chance.
  - A median is found by selection, not by sorting the list.
- **Joins:** hash joins built in parallel on the smaller input, for inner, left, right, full,
  semi and anti. A finished build sends its key range, and a bitmap when the range is small,
  down to the scan on the other side, which skips row groups and rows that cannot match.
- **Sorting:** as many ORDER BY keys as fit are packed into one 64-bit code per row, using each
  column's range and leaving out what all its texts start with. Sampled codes split the rows into
  parts that are sorted side by side. A long run of equal codes is sorted again by what is left.
- **Window functions:** windows that can share an order are sorted once, and blocks of 65,536
  sorted rows run in parallel. A frame is a range of sorted places. Counts and exact sums are the
  difference of two running totals. Sums of DOUBLE, deviations, `min` and `max` extend the last
  row's result, or combine partial results over 16, 256, 4,096 and more rows. Quantiles, modes,
  products and joined text add and remove the rows by which one frame differs from the next.
- **Text:** stays as dictionary codes through scans, filters, grouping and joins where it can,
  so a comparison runs once per distinct value instead of once per row.
- **Optimizer:** filter pushdown, including per-table filters taken out of an OR that spans
  tables; join order by estimated size; column pruning; row-group skipping; top-N; and
  subqueries turned into joins. A common table expression read more than once runs once, which
  is also needed for correctness: two runs can add floating-point numbers in different orders.

## Storage

A database is one file, at format version `BDUCK001`:

```text
header slot 0 | header slot 1 | column blocks ... | catalog | more blocks ... | catalog
```

- **Saving** appends new blocks, then a new catalog, syncs, and only then writes the older of the
  two header slots and syncs again. A header is valid only if its checksum matches, so an
  interrupted save leaves the previous version in place.
- **The first save** and **compaction** write a temporary file and rename it when it is complete.
  Compaction runs on `CHECKPOINT`, and by itself once a file over 32 MB is more than half
  unused.
- **Blocks:** integers are packed to 1, 2, 4 or 8 bytes above their minimum. Doubles are stored
  as scaled integers when that is exact. Text uses a dictionary when that is smaller.
- **Reading** maps the file into memory and decodes the columns a query needs. Each block's
  checksum is verified the first time a session reads it.
- **Locking:** one process can write, or several can read with `-readonly`.

The browser build uses the same format in memory, so a database made there opens in the shell.

## Parquet

`FROM 'x.parquet'` and `COPY ... FROM` map the file and read its footer. The rest is the ordinary
scan: a Parquet row group is a row group, its min/max statistics skip it, and only the columns a
query needs are decoded. Dictionary-coded text keeps its codes. The number of entries in a
dictionary tells the optimizer how many distinct texts there are.

- **Reads** all page versions and encodings of flat columns, with no compression, Snappy, Gzip,
  Zstandard or LZ4_RAW. Snappy and LZ4 are written here; the other two come from Blood's library.
- **Refuses** nested columns, binary, UUID, TIME, INTERVAL and half floats, but only when a query
  uses them. Timestamps finer than a microsecond, decimals over 64 bits, Brotli and encrypted
  files are errors too.
- **Changes** FLOAT to DOUBLE, and gives timestamps with a time zone in UTC.
- **Writes** version 1 pages with Snappy, a dictionary where it is smaller, and min/max for
  integers, dates, timestamps and decimals. The result is built in memory first.

## How it is tested

| Check | What it covers |
|---|---|
| `blood test` | Units, and power loss: a simulated disk is cut before and after every write, sync and rename of a first save, a save and a compaction, 16 ways each. Failed writes too. |
| `tests/compare.py sql` | Edge cases of the SQL dialect, compared with DuckDB. |
| `tests/compare.py tpch` | The 22 TPC-H answers, compared with DuckDB digit for digit. |
| `tests/fuzz.py` | Random queries over most functions, aggregates and joins, compared with DuckDB. `windows` and `sorts` at the end of the command run only random window frames, or full sorts compared row by row. |
| `tests/durability.py` | Kills the real program mid-write, damages a block on purpose, and opens a file written before DECIMAL existed. |
| `tests/parquet.py` | Files from DuckDB in every codec and page version; our files, read here and by DuckDB; hand-made files for encodings DuckDB does not write; and files damaged at random, which must give an answer or an error, never a crash. |

## Limits of this version

- Imports, join tables, sorts and results must fit in memory.
- One writing process, one statement at a time. No multi-statement transactions.
- Correlated subqueries must be linked by equality, and cannot sit inside an OR or CASE.
- A DECIMAL can be declared with up to 38 digits, but its digits must fit in 64 bits, about 18 of
  them. DuckDB has 128. A result that does not fit is an error, never rounded. A written number
  that does not fit is read as DOUBLE.
- One Parquet file at a time: no `*.parquet`, and no list of files.
- Window frames have no `EXCLUDE`, window functions no `DISTINCT` or `IGNORE NULLS`, and a
  correlated subquery cannot contain one.
- `string_agg`, medians, quantiles and `mode` keep all their input values in memory, and
  `string_agg` can return 4 GB of text at most.
- No nested types, so no `list`, `array_agg` or `histogram`, no lists of quantiles, and no
  `arg_min(x, y, n)`. No BLOB, TIME, UUID or INTERVAL values: an interval can only be written
  directly after `+` or `-`, or in `date_add()` and `time_bucket()`.
- No regular expressions or `SIMILAR TO`, as Blood's library has none, and no `format()` or `printf()`.
- No `now()`, `current_date` or `random()`, and no time zones.
- No `covar_*`, `corr`, `regr_*`, `skewness`, `bit_and` and its kin, or `approx_*` aggregates.
- Every whole number is a BIGINT. Where DuckDB's answer depends on a smaller type, as in
  `bit_count(-1)` or `typeof(1)`, or needs 128 bits, as in `factorial(21)`, ours differs or is
  an error.
- `strptime()` reads neither week numbers nor time zones, and takes one format, not a list.
- Files are about twice the size of DuckDB's on TPC-H.
- Q18 and Q1 of TPC-H take 1.6 and 1.5 times as long as in DuckDB. Both are heavy aggregations.
- The shell has no line editing or history.
