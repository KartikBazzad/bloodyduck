# SQL reference

BloodyDuck follows DuckDB's dialect. What works, works the same, unless
[this list](#where-answers-differ) says otherwise. New here? Start with the [guide](GUIDE.md).

- [Statements](#statements) · [Queries](#queries) · [Types](#types) · [Operators](#operators)
- [Reading files](#reading-files) · [Writing files](#writing-files)
- [Functions](#functions) · [Aggregates](#aggregates) · [Window functions](#window-functions)
- [Where answers differ](#where-answers-differ) · [Not supported](#not-supported)

The examples use this table:

```sql
create table birds (id bigint, species varchar, day date, seen decimal(6,1));
insert into birds values (1, 'teal', date '2024-03-01', 4), (2, 'teal', date '2024-03-05', 2.5),
  (3, 'smew', date '2024-03-05', 1), (4, null, date '2024-04-02', null);
```

## Statements

| Statement | Notes |
|---|---|
| `SELECT`, `FROM ...`, `VALUES` | See [Queries](#queries) |
| `CREATE [OR REPLACE] TABLE [IF NOT EXISTS] t (a INT NOT NULL, ...)` | `NOT NULL` is the only constraint |
| `CREATE TABLE t AS SELECT ...` | |
| `DROP TABLE [IF EXISTS] t` | |
| `INSERT INTO t [(a, b)] VALUES ...` or `SELECT ...` | |
| `UPDATE t SET a = ... [WHERE ...]` | |
| `DELETE FROM t [WHERE ...]` | |
| `COPY t FROM 'file'`, `COPY t TO 'file'`, `COPY (SELECT ...) TO 'file'` | See [reading](#reading-files) and [writing](#writing-files) files |
| `BEGIN`, `COMMIT`, `ROLLBACK` | Also around `CREATE` and `DROP` |
| `CHECKPOINT` or `VACUUM` | Rewrites the file without its gaps |
| `DESCRIBE t`, `SHOW TABLES` | |
| `EXPLAIN SELECT ...` | Shows the plan |
| `SET memory_limit = '2GB'`, `SET temp_directory = '...'` | `'none'` turns the limit off |

A failed statement inside a transaction leaves only one way on: ending the transaction.

## Queries

```text
[WITH name AS (...), ...]
SELECT [DISTINCT] items
FROM tables and joins
WHERE ...
GROUP BY expressions, numbers, aliases or ALL
HAVING ...
WINDOW w AS (...)
QUALIFY ...
ORDER BY ... [ASC|DESC] [NULLS FIRST|LAST]
LIMIT n OFFSET m
```

- **Joins:** `INNER`, `LEFT`, `RIGHT`, `FULL`, `CROSS`, `SEMI` and `ANTI`, with `ON`, `USING` or `NATURAL`.
- **Sets:** `UNION`, `UNION ALL`, `EXCEPT` and `INTERSECT`.
- **Subqueries** anywhere a value can be, and with `IN` and `EXISTS`. They can read the outer query's columns
  if the condition between the two is an equality.
- **`FROM` first:** `from birds` is short for `select * from birds`.
- **Aliases** from the select list work in `WHERE`, `GROUP BY`, `HAVING` and `QUALIFY`.
- **NULLs** come last unless you say otherwise.

```sql
select species, count(*) as n from birds where species is not null group by all having n > 1;
from birds semi join (values ('smew')) v(species) using (species);
with spring as (from birds where month(day) = 3) select max(seen) from spring;
```

## Types

| Type | Also called | Holds |
|---|---|---|
| `BIGINT` | `INT`, `INTEGER`, `SMALLINT`, `TINYINT` and others | Whole numbers of 64 bits. All smaller names mean this one |
| `DOUBLE` | `FLOAT`, `REAL` | Floating point of 64 bits |
| `DECIMAL(w, s)` | `NUMERIC` | Exact numbers with `s` digits after the point, about 18 digits in all |
| `VARCHAR` | `TEXT`, `STRING` | UTF-8 text |
| `BOOLEAN` | `BOOL` | `true` or `false` |
| `DATE` | | `date '2024-03-01'` |
| `TIMESTAMP` | `DATETIME` | Microseconds, without a time zone |

Numbers written with a point are DECIMAL, so `0.1 + 0.2` is exactly `0.3`. Division with `/` gives a DOUBLE,
and `//` a whole number. Convert with `CAST(x AS type)` or `x::type`; `TRY_CAST` gives NULL instead of an
error.

```sql
select 0.1 + 0.2 as exact, 7 / 2 as half, 7 // 2 as whole, try_cast('duck' as int) as none, '2024-02-29'::date + 1 as next_day;
```

`=`, `<>` and `IN` between text and another type convert the text, so `month = 1` finds `'01'`. `<` and `>`
need a cast.

## Operators

| | |
|---|---|
| Arithmetic | `+ - * / // % **` |
| Comparison | `= <> < <= > >=`, `BETWEEN`, `IN`, `IS NULL`, `IS TRUE`, `IS DISTINCT FROM` |
| Logic | `AND OR NOT`, `CASE WHEN`, `IF(a, b, c)` |
| Text | `\|\|`, `LIKE`, `ILIKE`, `^@` (starts with) |
| Bits | `& \| ~ << >>`, `xor()` |
| Dates | `day + 1`, `day - day`, `day + INTERVAL 2 MONTH` |

## Reading files

```sql
copy birds to 'birds.parquet';
copy birds to 'birds.csv';
```

```sql
from 'birds.parquet';
from 'bird*.csv';
from read_parquet(['birds.parquet', 'birds.parquet'], filename=true) limit 1;
create table again (id bigint, species varchar, day date, seen decimal(6,1));
copy again from 'birds.parquet';
select count(*) from glob('*.parquet');
```

A name in quotes that ends in `.parquet` is read as Parquet, and any other as CSV. Names can be patterns
with `*`, `?`, `[a-z]`, `[!a-z]` and `**`. `COPY ... FROM` takes them too.

| Function | Reads |
|---|---|
| `read_parquet(file)`, `parquet_scan(file)` | Parquet |
| `read_csv(file)`, `read_csv_auto(file)` | CSV |
| `glob(pattern)` | The names of the files that match |

Each takes one name or a list `['a', 'b']`. The first two also take options:

| Option | Does |
|---|---|
| `union_by_name=true` | Columns of all files, NULL where a file has none. Otherwise a missing column is an error |
| `filename=true` | Adds the column `filename`. With `filename='source'` it is called that |
| `hive_partitioning=false` | Ignores folders like `year=2024`. Otherwise they are columns, if all files have the same ones |
| `header=true` | CSV: the first line has the names |
| `delim=';'`, `sep=';'` | CSV: what is between the values |

The column `filename` can be named in any query over files, also without the option. Columns are
matched by name, whatever their order. In Parquet the types are those of the first file, or fit all files
with `union_by_name`. In CSV they fit all files.

Folder values are BIGINT, DATE or TIMESTAMP when every one of them is written in the usual way, and text
otherwise. `month=01` is text, because of the zero. `__HIVE_DEFAULT_PARTITION__` is NULL.

Parquet files may use any page version or encoding, and Snappy, Gzip, Zstandard, LZ4_RAW or no
compression. Nested columns, binary, UUID, TIME and half floats are refused, but only if a query uses them.

## Writing files

```sql
copy birds to 'copy.parquet';
copy (select species, count(*) as n from birds group by species) to 'counts.csv' (header true, delimiter ';');
copy birds to 'export.txt' (format parquet);
```

The format follows from the name, or from `FORMAT csv` or `FORMAT parquet`. Parquet files are compressed
with Snappy.

With `PARTITION_BY`, the rows go into folders such as `out/species=teal/month=3/data_0.parquet`:

```sql
copy (select *, month(day) as month from birds) to 'out' (format parquet, partition_by (species, month));
copy (select *, month(day) as month from birds) to 'out' (format parquet, partition_by (species, month), append);
select species, month, count(*) as n from 'out/*/*/*.parquet' where month = 3 group by all;
```

| Option | Does |
|---|---|
| `PARTITION_BY a`, `PARTITION_BY (a, b)` | A folder for each value. The format has to be named, or it is CSV |
| `WRITE_PARTITION_COLUMNS true` | Keeps these columns in the files too. Otherwise only the folders have them |
| `APPEND` | Adds files to a folder that is not empty, which is an error otherwise |
| `OVERWRITE_OR_IGNORE` | Replaces files of the same name, and leaves all others |

Each folder gets one file, or several if there is a memory limit and it is large. Within a folder the rows keep
the order of the query. NULL becomes `__HIVE_DEFAULT_PARTITION__`, and characters other than plain letters,
digits and `-_.~` become `%2F` and the like. If anything goes wrong, the new files and folders are removed.
`OVERWRITE` is refused, because it would delete everything in the folder, whoever put it there.

## Functions

| Group | Functions |
|---|---|
| Numbers | `abs` `sign` `round` `trunc` `floor` `ceil` (`ceiling`) `even` `greatest` `least` `gcd` (`greatest_common_divisor`) `lcm` (`least_common_multiple`) `factorial` `fmod` `fdiv` `nextafter` `add` `subtract` `multiply` `divide` `mod` |
| Powers and logs | `sqrt` `cbrt` `pow` (`power`) `exp` `ln` `log` `log2` `log10` `gamma` `lgamma` |
| Angles | `sin` `cos` `tan` `cot` `asin` `acos` `atan` `atan2` `sinh` `cosh` `tanh` `asinh` `acosh` `atanh` `degrees` `radians` `pi` |
| Tests | `isnan` `isinf` `isfinite` `signbit` |
| Bits and bases | `xor` `bit_count` `hex` (`to_hex`) `bin` (`to_binary`) `to_base` |
| Text | `length` (`len`, `char_length`, `character_length`) `strlen` `bit_length` `lower` (`lcase`) `upper` (`ucase`) `trim` `ltrim` `rtrim` `lpad` `rpad` `left` `right` `substr` (`substring`) `split_part` `replace` `translate` `repeat` `reverse` `concat` `concat_ws` |
| Searching text | `contains` `starts_with` (`prefix`) `ends_with` (`suffix`) `strpos` (`instr`) `levenshtein` (`editdist3`) `hamming` (`mismatches`) `jaccard` |
| Characters and hashes | `chr` `ascii` `unicode` (`ord`) `md5` `sha1` `sha256` |
| NULL and choice | `coalesce` (`ifnull`) `nullif` `if` `typeof` |
| Parts of a date | `date_part` (`datepart`) `extract(year from x)` `year` `quarter` `month` `week` `day` `hour` `minute` `second` `dayname` `monthname` `epoch` and the like |
| Date arithmetic | `date_trunc` (`datetrunc`) `date_diff` (`datediff`) `date_sub` (`datesub`) `date_add` `last_day` `time_bucket` |
| Making and showing dates | `make_date` `make_timestamp` `make_timestamp_ms` `epoch_ms` `epoch_us` `epoch_ns` `strftime` `strptime` (`try_strptime`) |
| Rows from nothing | `range(n)` `range(from, to, step)` `generate_series(from, to)`, in `FROM` |

```sql
select upper(species) as loud, strftime(day, '%d %B %Y') as nice, time_bucket(interval 7 day, day) as week, day + interval 1 month as later
from birds order by id limit 2;
```

`range` leaves its end out, and `generate_series` includes it.

## Aggregates

| Group | Functions |
|---|---|
| Totals | `count` `count_if` (`countif`) `sum` `avg` (`mean`) `min` `max` `product` `bool_and` `bool_or` |
| Spread | `stddev` (`stddev_samp`) `stddev_pop` `variance` (`var_samp`) `var_pop` |
| Middle | `median` `quantile` (`quantile_disc`) `quantile_cont` `mode` |
| Picking a row | `first` (`arbitrary`) `last` `any_value` `arg_min` (`argmin`, `min_by`) `arg_max` (`argmax`, `max_by`) |
| Text | `string_agg` (`group_concat`, `listagg`) |

All of them take `DISTINCT`, `ORDER BY` inside the parentheses, and `FILTER (WHERE ...)`:

```sql
select count(distinct species) as kinds, string_agg(species, ', ' order by species) as names,
       sum(seen) filter (where day < date '2024-04-01') as spring, arg_max(species, seen) as most
from birds;
```

Without an `ORDER BY`, `string_agg` and `first` go by the order of the input, whichever core gets there first.

## Window functions

`row_number` `rank` `dense_rank` `percent_rank` `cume_dist` `ntile` `lag` `lead` `first_value` `last_value`
`nth_value`, and every aggregate.

```sql
select day, seen,
       sum(seen) over w as so_far,
       avg(seen) over (order by day range between interval 3 day preceding and current row) as lately,
       lag(species, 1, 'none') over w as before
from birds
window w as (order by day, id)
order by day, id;
```

Frames can be `ROWS`, `RANGE` or `GROUPS`, with any combination of `UNBOUNDED`, `CURRENT ROW` and offsets,
which may be columns. `QUALIFY` filters by the result.

## Where answers differ

- **Every whole number is a BIGINT.** Where DuckDB's answer depends on a smaller type, as in
  `bit_count(-1)` or `typeof(1)`, or needs 128 bits, as in `factorial(21)`, ours differs or is an error.
- **DECIMAL has about 18 digits**, not 38. More can be declared, but a result that does not fit is an error,
  never rounded. A written number that does not fit is read as DOUBLE.
- **CSV files with their columns in different orders** get types by name. DuckDB goes by place, and may end up
  with text.
- **`union_by_name` over a number and a date** gives text. DuckDB refuses.
- **Folders that differ only in capital letters**, such as `k=a` and `k=A`, are one folder on most Macs.
  `PARTITION_BY` refuses to write both. DuckDB lets the second replace the first, and its rows are gone.
- **Folder names like `a%20b=1`** give a column called `a b`. DuckDB calls it `a%20b`.
- **`""` in a CSV file** is empty text. DuckDB reads it as NULL.
- **A real column called `filename`** goes before the one that is made up. DuckDB calls it ambiguous.
- **Order:** as in DuckDB, rows without an `ORDER BY` can come in any order.

## Not supported

**Types.** No lists, structs or maps, so no `list`, `array_agg`, `histogram`, lists of quantiles, or
`arg_min(x, y, n)`. No BLOB, TIME, UUID or INTERVAL values: an interval can only be written directly after `+` or
`-`, or in `date_add()`, `time_bucket()` and window frames. No time zones.

**Statements.** No views, indexes, `ALTER TABLE`, temporary tables, `SUMMARIZE`, `PIVOT`, `TRUNCATE`,
savepoints, or constraints other than `NOT NULL`.

**Queries.**
- Correlated subqueries that are not linked by an equality, or sit inside an `OR` or `CASE`.
- Recursive CTEs, `ROLLUP`, `CUBE`, `GROUPING SETS`, `ORDER BY ALL`, `UNION BY NAME`, `* EXCLUDE` and `COLUMNS()`.
- `EXCLUDE` in window frames, `DISTINCT` and `IGNORE NULLS` in window functions, and windows inside correlated
  subqueries.

**Functions.** No regular expressions or `SIMILAR TO`, as Blood's library has none. No `format()`, `printf()`,
`now()`, `current_date` or `random()`. No `covar_*`, `corr`, `regr_*`, `skewness`, `bit_and` and its kin, or
`approx_*`. `strptime()` reads neither week numbers nor time zones, and takes one format, not a list.

**Files.** No `OVERWRITE`, `FILENAME_PATTERN` or `COMPRESSION` in `COPY`. No JSON or Excel, and no files from the web.

**Size.** These have to fit in memory, whatever the limit says: an import, a result, a window without
`PARTITION BY`, all values of one group for a median, `string_agg` or `mode`, and the hashed side of an outer,
`SEMI` or `ANTI` join without an equality or with one key in most of its rows. `string_agg` can return 4 GB at
most.

**Running.** One process writes, one statement at a time. Saving to the database file cannot be stopped with
Ctrl-C. On the web page a transaction has to begin and end in one run, and there are no files.
