# SQL reference

BloodyDuck follows DuckDB's dialect. What works, works the same, unless
[this list](#where-answers-differ) says otherwise. New here? Start with the [guide](GUIDE.md).

- [Statements](#statements) · [Changing tables](#changing-tables) · [Keys and indexes](#keys-and-indexes) · [Schemas](#schemas) · [Several database files](#several-database-files) · [Looking around](#looking-around)
- [Queries](#queries) · [Joins](#joins) · [Subqueries and recursion](#subqueries-and-recursion) · [Totals and pivots](#totals-and-pivots)
- [Types](#types) · [Operators](#operators) · [Times and time zones](#times-and-time-zones) · [Lists](#lists) · [Structs](#structs) · [Maps](#maps) · [JSON](#json) · [Regular expressions](#regular-expressions)
- [Reading files](#reading-files) · [Writing files](#writing-files)
- [Functions](#functions) · [Aggregates](#aggregates) · [Window functions](#window-functions) · [Functions of your own](#functions-of-your-own)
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
| `CREATE [OR REPLACE] [TEMP] TABLE [IF NOT EXISTS] t (a INT NOT NULL DEFAULT 0, ...)` | With `NOT NULL`, [`PRIMARY KEY` and `UNIQUE`](#keys-and-indexes), and [`CHECK`, `REFERENCES`, `SERIAL` and `IDENTITY`](#rules-and-numbers) |
| `CREATE TABLE t AS SELECT ...` | `WITH NO DATA` takes only the columns |
| `CREATE [OR REPLACE] [TEMP] VIEW [IF NOT EXISTS] v [(a, b)] AS SELECT ...` | |
| `DROP TABLE [IF EXISTS] t [CASCADE]`, `DROP VIEW [IF EXISTS] v` | `CASCADE` also drops foreign keys that refer to the table |
| `CREATE [OR REPLACE] [TEMP] FUNCTION [IF NOT EXISTS] f(x, y := 1) AS ...`, `DROP FUNCTION [IF EXISTS] f` | Also with `MACRO`. See [Functions of your own](#functions-of-your-own) |
| `LOAD 'program'` | Adds the functions of an [extension](EXTENSIONS.md). `INSTALL httpfs` and `LOAD httpfs` do nothing, as that is built in |
| `CREATE [UNIQUE] INDEX [IF NOT EXISTS] i ON t (a, b)`, `DROP INDEX [IF EXISTS] i` | See [Keys and indexes](#keys-and-indexes) |
| `CREATE [OR REPLACE] [TEMP] SEQUENCE [IF NOT EXISTS] s ...`, `ALTER SEQUENCE s ...`, `DROP SEQUENCE [IF EXISTS] s [CASCADE]` | See [Numbers that count up](#numbers-that-count-up) |
| `ALTER TABLE t ...`, `ALTER VIEW v RENAME TO w` | See [Changing tables](#changing-tables) |
| `INSERT INTO t [(a, b)] VALUES ...` or `SELECT ...` | Also `BY NAME`, `DEFAULT VALUES`, [`ON CONFLICT`](#rows-that-are-there-already) and `RETURNING` |
| `UPDATE t SET a = ... [FROM ...] [WHERE ...] [RETURNING ...]` | `FROM` brings in other tables |
| `DELETE FROM t [USING ...] [WHERE ...] [RETURNING ...]`, `TRUNCATE t [RESTART IDENTITY]` | So does `USING` |
| `MERGE INTO t USING ... ON ... WHEN ...` | See [Rows that are there already](#rows-that-are-there-already) |
| `COPY t FROM 'file'`, `COPY t TO 'file'`, `COPY (SELECT ...) TO 'file'` | See [reading](#reading-files) and [writing](#writing-files) files |
| `BEGIN`, `COMMIT`, `ROLLBACK` | Also around `CREATE` and `DROP` |
| `SAVEPOINT a`, `ROLLBACK TO a`, `RELEASE a` | Takes back a part of a transaction. DuckDB does not have these |
| `CHECKPOINT [database]` or `VACUUM` | Rewrites the file without its gaps |
| `CREATE SCHEMA [IF NOT EXISTS] s`, `DROP SCHEMA [IF EXISTS] s [CASCADE]` | See [Schemas](#schemas) |
| `ATTACH [IF NOT EXISTS] 'file' [AS name] [(READ_ONLY)]`, `DETACH name` | See [Several database files](#several-database-files) |
| `USE name` | Where names without anything in front are looked for: a schema, a database, or `database.schema` |
| `SUMMARIZE`, `DESCRIBE`, `SHOW TABLES`, `EXPLAIN [ANALYZE]` | See [Looking around](#looking-around) |
| `SET memory_limit = '2GB'`, `SET temp_directory = '...'` | `'none'` turns the limit off |
| `SET lock_timeout = '1 minute'` | How long to wait for [another program](#several-programs) that writes to the same file. 10 seconds otherwise |
| `CREATE SECRET ... (TYPE s3, ...)`, `DROP SECRET`, `SET s3_region = '...'` | See [Files from the web and from S3](#files-from-the-web-and-from-s3) |
| `SET timezone = 'Europe/Paris'`, `RESET timezone` | See [Times and time zones](#times-and-time-zones) |

Programs that use the [Python package](PYTHON.md#values-from-your-program) or the [C library](C.md) can leave values open, as `?`, `$1` or `$name`. They
can stand wherever an expression can, and in a `LIMIT`, but not in a view or a `DEFAULT`.

`INSERT`, `UPDATE`, `DELETE` and `MERGE` can start with `WITH`, like a query.

A failed statement inside a transaction leaves only one way on: ending the transaction, or going back to a savepoint.

### Several programs

Programs that have the same database file open see each other's changes as soon as they are committed. Reading never waits. A statement
that changes something waits for its turn, and so does a transaction with its first change, which then keeps the others waiting until its end.

A transaction sees one version of the database from its first query on. If another program saves something after that,
the transaction can still read, but its first change fails with `run the transaction again`. Then `ROLLBACK`, and start from its `BEGIN`.
This cannot happen to a transaction that starts with a change.

A script, as with `-c` or from a file, saves all its changes at its end, or before it turns to another [database file](#several-database-files), and others wait from the first of them until then.

## Changing tables

```sql
create temp table flock as from birds;
alter table flock add column ringed boolean default false;
alter table flock rename column seen to n;
alter table flock alter n type double;
insert into flock by name select 5 as id, 'coot' as species returning id, ringed;
update flock set n = default where id = 1 returning *;
create view named as select * from flock where species is not null;
```

`ALTER TABLE` makes one change at a time: `ADD COLUMN`, `DROP COLUMN`, `RENAME TO`, `RENAME COLUMN a TO b`, and
`ALTER COLUMN a` with `TYPE ... [USING ...]`, `SET DEFAULT`, `DROP DEFAULT`, `SET NOT NULL` or `DROP NOT NULL`. `ADD [CONSTRAINT name]` and `DROP CONSTRAINT [IF EXISTS] name` are for
[keys](#keys-and-indexes) and [rules](#rules-and-numbers).

- **A view** is a stored query, and runs each time it is used.
- **Temporary tables and views** are never in the file, and are gone when the program ends.
- **`DEFAULT`** can be any expression without columns, such as `current_date` or `random()`.

## Keys and indexes

```sql
create table spots (id int primary key, name varchar, hides int, area int);
insert into spots values (1, 'north pond', 2, 12), (2, 'reed bed', 1, 3);
create index by_area on spots (area);
select * from spots where id = 2;
```

`PRIMARY KEY` refuses rows whose key is there already, and rows without one. `UNIQUE` refuses only the first, so any number of rows can
have NULL. Both can also stand on their own, with a name if you like, and over several columns:

```sql
create table rung (country varchar, number int, bird varchar, primary key (country, number), constraint one_ring unique (bird));
alter table birds add primary key (id);
create unique index one_name on rung (bird, country);
```

An index finds rows by all of its columns at once, compared with `=` or `IN`, and joins with few rows on the other side use it too.
A key has an index of its own. `EXPLAIN` shows `BY INDEX` where one is used.

- **It pays for few rows.** For more than about 2% of a table, reading it from front to back is faster, and BloodyDuck does that by itself.
  For ranges, as in `area > 5`, it skips whole blocks by their smallest and largest value instead.
- **It costs something.** Importing 5 million rows takes 1.4 to 2.3 times as long with a key, and each entry takes up to 16 bytes in the file.
- **Every index is checked and saved with its table,** in the same transaction, and seen by [other programs](#several-programs) at the same time.
- **A column in a key** cannot be dropped, but it can be renamed or change its type.

### Rows that are there already

`ON CONFLICT` says what to do with a new row whose key is taken. `excluded` is the new row:

```sql
insert into spots values (2, 'reed bed', 4, 3), (3, 'jetty', 1, 1)
on conflict (id) do update set hides = spots.hides + excluded.hides
returning id, hides;
insert into spots values (3, 'dock', 0, 0) on conflict do nothing;
insert or replace into spots values (3, 'dock', 5, 2);
```

- **`(id)`** names the key. It can be left out if there is only one, and with `DO NOTHING`.
- **`DO UPDATE SET ... WHERE ...`** leaves the row alone unless the condition is true.
- **`INSERT OR REPLACE`** and **`INSERT OR IGNORE`** are short for updating all columns, and for doing nothing. Replacing needs a table with one key.

`MERGE` compares a table with other rows, needs no key, and can do something else in each case:

```sql
merge into spots using (values (1, 0), (2, 9), (7, 5)) as news(id, hides) on spots.id = news.id
when matched and news.hides = 0 then delete
when matched then update set hides = news.hides
when not matched then insert (id, hides) values (news.id, news.hides)
returning merge_action, id, hides;
```

The first `WHEN` that fits a row decides. There are also `WHEN NOT MATCHED BY SOURCE`, for rows of the table that
the others lack, `DO NOTHING` and `ERROR`, and `USING (id)` instead of `ON`. `UPDATE` and `INSERT` alone take all columns in their order, or by their names with `BY NAME`.

## Rules and numbers

A table can refuse rows that make no sense, and rows that refer to something that is not there:

```sql
create table nests (
  id serial primary key,
  spot int not null references spots (id),
  eggs int default 0 check (eggs >= 0),
  hatched int check (hatched <= eggs)
);
insert into nests (spot, eggs, hatched) values (2, 3, 1), (3, 5, null) returning id, spot;
```

`CHECK` takes any condition on the columns of a row, without subqueries or aggregates. A row passes if the condition is true or NULL, so
`hatched` can stay open here. `REFERENCES`, or `FOREIGN KEY (a, b) REFERENCES t (c, d)` for several columns, wants the value to be in a
`PRIMARY KEY` or `UNIQUE` of the other table, or to be NULL. Without columns it means the primary key.

Rules are looked at when a statement is done, so it does not matter in which order its rows come. If one of them breaks a rule, the whole
statement has done nothing.

What happens to a row when the one that it refers to goes away or changes its key, you say with `ON DELETE` and `ON UPDATE`:

| | |
|---|---|
| `NO ACTION`, `RESTRICT` | The change is refused. This is what you get if you say nothing |
| `CASCADE` | The row goes too, or gets the new key |
| `SET NULL`, `SET DEFAULT` | Its columns become NULL, or get their default |

```sql
create table tags (bird bigint references birds on delete cascade, tag varchar unique, constraint tag_form check (tag like 'NL-%'));
alter table tags add constraint not_too_long check (length(tag) < 9);
alter table tags drop constraint tag_form;
```

- **Names.** A rule without one gets a name like `nests_eggs_check`. Errors and `duckdb_constraints()` show it.
- **Adding a rule** to a table looks at the rows that are there. All of them have to fit.
- **An index on the columns that refer** makes deletes from the other table fast. Without one, each statement that deletes there reads the table
  that refers. Inserting needs none.
- **Dropping.** A table or key that another table refers to can only go with `CASCADE`, which drops the foreign key but no rows.
  A column goes together with the checks that are only about it.

### Numbers that count up

`SERIAL` numbers the rows by itself, and so does `IDENTITY` from the SQL standard. `RETURNING` tells which number a row got:

```sql
create table trips (id int generated always as identity (start with 100 increment by 10), what varchar);
insert into trips (what) values ('to the dunes'), ('to the lake') returning id;
select currval('trips_id_seq');
```

- **`GENERATED ALWAYS`** refuses a number of your own, unless the `INSERT` says `OVERRIDING SYSTEM VALUE`. `GENERATED BY DEFAULT` and `SERIAL` take one.
- **After an import with numbers of its own** the next one may be taken already. `select setval('trips_id_seq', max(id)) from trips` puts that right.
- **`SERIAL`** makes a `BIGINT`, as `BIGSERIAL` and `SMALLSERIAL` do.

Behind both is a sequence, which you can also make yourself:

```sql
create sequence ticket start 7 increment by 2;
create table visitors (ticket int default nextval('ticket'), name varchar);
insert into visitors (name) select unnest(['Ada', 'Ben']);
from visitors;
select nextval('ticket'), currval('ticket'), lastval();
```

| | |
|---|---|
| `nextval('s')` | The next number. Nobody else gets it, whatever happens to your transaction, so numbers can have gaps |
| `currval('s')`, `lastval()` | The last number that you got from `s`, or from any sequence, since the program or connection started |
| `setval('s', 9)`, `setval('s', 9, false)` | The next one is 10, or 9 |
| `CREATE SEQUENCE s START 7 INCREMENT BY 2 MINVALUE 1 MAXVALUE 99 CYCLE` | All of them can be left out. `CYCLE` starts again at the other end instead of failing |
| `ALTER SEQUENCE s RESTART [WITH 7]`, `RENAME TO`, `OWNED BY t.a` | Also what `CREATE` takes. An owned sequence goes when its column goes |

A query that calls `nextval()` runs on one core, as its rows get their numbers in order.

## Schemas

A schema is a group of tables with a name. Each can have a table `birds` of its own:

```sql
create schema raw;
create table raw.birds as select 'TEAL ' as species, '2024-03-01' as day;
select trim(lower(species)) as species, day::date as day from raw.birds;
use raw;
from birds;
use main;
```

Everything that has no schema in front is in `main`, which is always there. After `USE raw`, a name is looked for in `raw` first and then in `main`, and
what you create goes to `raw`. Views, sequences and functions can be in a schema too; indexes are in that of their table.

- **`DROP SCHEMA`** refuses while something is in it. `CASCADE` drops that too.
- **Names inside of a view**, a `DEFAULT` or a `CHECK` are looked for from where the view or table is, whatever you `USE`.
- **`USE` lasts** until the program or connection ends. `SET schema = 'raw'` and `SET search_path = 'raw'` do the same.

## Several database files

`ATTACH` opens another database next to the one you started with. Its name goes in front of its tables:

```sql
attach 'last_year.bdb';
create table last_year.birds as select * from birds where seen > 2;
select species, now.seen, old.seen as last_year from birds as now join last_year.birds as old using (species, day);
create table copied as from last_year.birds;
detach last_year;
```

The name is that of the file up to the first dot, or what `AS` says. A file that is not there yet is made. `ATTACH ':memory:' AS scratch` gives a database that is gone at the end.
With a schema, a full name is `last_year.raw.birds`.

- **`USE last_year`** looks there first. `USE last_year.raw` goes to a schema in it.
- **`(READ_ONLY)`** refuses changes, and never makes a file.
- **Other programs** can read and write a file while you have it attached, [as they can with your own](#several-programs).
- **A transaction changes one file**, and can read all of them. A second one gives an error, as in DuckDB, because no two files can be saved at the same
  moment: after a power cut, one could have the change and the other not. Change them in two transactions.
- **Attached files** are for one session. Next time, `ATTACH` them again. A view that reads from one works only while it is attached.
- Only files of BloodyDuck can be attached, not those of DuckDB, SQLite or PostgreSQL. To get tables from DuckDB, write them to Parquet there with `EXPORT DATABASE` or `COPY`.

## Looking around

```sql
summarize birds;
describe select species, sum(seen) as total from birds group by all;
select column_name, max from (summarize birds) where null_percentage > 0;
select table_name, data_type from information_schema.columns where column_name = 'species';
```

| | |
|---|---|
| `SUMMARIZE t`, `SUMMARIZE SELECT ...` | Range, spread, quartiles and share of NULLs of each column |
| `DESCRIBE t`, `DESCRIBE SELECT ...`, `PRAGMA table_info('t')` | Columns and their types |
| `SHOW TABLES [FROM name]`, `SHOW ALL TABLES`, `SHOW SCHEMAS`, `SHOW DATABASES` | The tables of the schema in use or of another one, all there are, and the schemas and databases |
| `information_schema.tables`, `.columns`, `.views`, `.sequences`, `.table_constraints` and the like | What is in the database |
| `pg_catalog`, as in `pg_class` and `pg_attribute`, `format_type(oid, n)`, `'birds'::regclass` | The same, for tools made for PostgreSQL. See [Server](SERVER.md) |
| `version()`, `current_database()`, `current_schema()`, `current_user` | Where a query runs |
| `duckdb_tables()`, `duckdb_views()`, `duckdb_columns()`, `duckdb_indexes()`, `duckdb_constraints()`, `duckdb_sequences()`, `duckdb_schemas()`, `duckdb_databases()` | The same, in all databases, with the SQL that makes each one |
| `duckdb_functions()` | [Functions of your own](#functions-of-your-own), and those of extensions |
| `duckdb_extensions()` | The [extensions](EXTENSIONS.md) that are loaded |
| `duckdb_secrets()` | The [keys for S3](#files-from-the-web-and-from-s3), without what is secret in them |
| `EXPLAIN SELECT ...` | The plan |
| `EXPLAIN ANALYZE SELECT ...` | Runs the query, and shows the time and rows of each step |

`SUMMARIZE` and `DESCRIBE` in parentheses can be used in `FROM` like a table.

## Queries

```text
[WITH [RECURSIVE] name AS (...), ...]
SELECT [DISTINCT [ON (...)]] items
FROM tables and joins
WHERE ...
GROUP BY expressions, numbers, aliases, ALL, ROLLUP, CUBE or GROUPING SETS
HAVING ...
WINDOW w AS (...)
QUALIFY ...
ORDER BY ... or ALL [ASC|DESC] [NULLS FIRST|LAST]
LIMIT n or 10% OFFSET m
```

- **Sets:** `UNION`, `UNION ALL`, `EXCEPT` and `INTERSECT`. `UNION [ALL] BY NAME` matches columns by name.
- **`FROM` first:** `from birds` is short for `select * from birds`.
- **All but some columns:** `* EXCLUDE (a)`, `* REPLACE (a + 1 AS a)` and `* RENAME (a AS b)`.
- **Columns by name:** `* LIKE 'a%'`, `* SIMILAR TO 'a|b.*'`, or with a [pattern](#regular-expressions) as in `columns('_id$')`.
- **The same for many columns:** `max(columns(*))` or `columns(* exclude (a)) + 1`. In `columns('(.*)_id') as '\1'`, the names come from
  the pattern.
- **One row for each:** `DISTINCT ON (a)` keeps the first row for each `a`, in the order of `ORDER BY`.
- **Aliases** from the select list work in `WHERE`, `GROUP BY`, `HAVING` and `QUALIFY`.
- **NULLs** come last unless you say otherwise.

```sql
select species, count(*) as n from birds where species is not null group by all having n > 1;
with spring as (from birds where month(day) = 3) select max(seen) from spring;
select distinct on (species) * exclude (id) from birds order by species, day desc;
select max(columns(* exclude (species))) from birds;
from birds union all by name select 'coot' as species, 5 as id order by all limit 50%;
```

## Joins

`INNER`, `LEFT`, `RIGHT`, `FULL`, `CROSS`, `SEMI` and `ANTI`, with `ON`, `USING` or `NATURAL`. `ASOF` takes the
nearest row instead of an equal one, here the last weather before each sighting:

```sql
create table weather (day date, wind bigint);
insert into weather values (date '2024-02-28', 3), (date '2024-03-04', 7);
from birds semi join (values ('smew')) v(species) using (species);
select id, birds.day, wind from birds asof join weather on birds.day >= weather.day order by id;
```

An `ASOF` join has one condition with `>=`, `>`, `<=` or `<`, and any number of equalities. It also comes as
`ASOF LEFT`, `RIGHT` and `FULL`, and the last column in `USING` is the one compared with `>=`.

## Subqueries and recursion

Subqueries can be anywhere a value can, also with `IN`, `EXISTS`, `ANY` and `ALL`, and can read the columns of the query
around them. In `FROM` they can read the tables before them, with or without the word `LATERAL`.

```sql
select id, (select count(*) from birds b where b.day < a.day) as earlier from birds a order by id;
select id from birds where seen >= all (select seen from birds where seen is not null);
select a.id, best.id as best from birds a, lateral (select id from birds b where b.species = a.species order by seen desc limit 1) best order by all;
```

A recursive query repeats its second half on the rows it found last, until there are no new ones:

```sql
with recursive days(day) as (
  select min(day) from birds
  union all
  select day + 1 from days where day < date '2024-03-05'
)
select day, count(id) as birds from days left join birds using (day) group by all order by all;
```

## Totals and pivots

```sql
select species, month(day) as month, sum(seen) as total, grouping(species, month(day)) as level
from birds group by rollup (species, month(day)) order by all;
pivot birds on month(day) using sum(seen) group by species order by species;
unpivot (select id, seen, id * 2 as twice from birds) on seen, twice into name what value n;
```

`ROLLUP`, `CUBE` and `GROUPING SETS` can be combined and nested. `GROUPING()` tells a total from a group that is
NULL. `PIVOT` finds the columns by itself, or takes them from `IN (...)`. Both `PIVOT` and `UNPIVOT` also work inside
`FROM`.

## Types

| Type | Also called | Holds |
|---|---|---|
| `BIGINT` | `INT`, `INTEGER`, `SMALLINT`, `TINYINT` and others | Whole numbers of 64 bits. All smaller names mean this one |
| `DOUBLE` | `FLOAT`, `REAL` | Floating point of 64 bits |
| `DECIMAL(w, s)` | `NUMERIC` | Exact numbers of up to 38 digits, `s` of them after the point |
| `VARCHAR` | `TEXT`, `STRING`, `CHARACTER VARYING` | UTF-8 text |
| `BOOLEAN` | `BOOL` | `true` or `false` |
| `DATE` | | `date '2024-03-01'` |
| `TIME` | `TIME WITHOUT TIME ZONE` | `time '18:30:00'`, with microseconds |
| `TIMESTAMP` | `DATETIME` | A date and a time in microseconds, without a time zone |
| `TIMESTAMP WITH TIME ZONE` | `TIMESTAMPTZ` | A moment, shown in the [time zone](#times-and-time-zones) of the session |
| `INTERVAL` | | Months, days and microseconds, as in `interval '1 month 2 days'` |
| `BLOB` | `BYTEA`, `BINARY`, `VARBINARY` | Any bytes, as in `'\xFF\x00ab'::blob` |
| `INT[]`, `VARCHAR[]`, `INT[][]` and so on | | [Lists](#lists) of any of these, and lists of lists |
| `STRUCT(a INT, b VARCHAR)` | `ROW(a INT, b VARCHAR)` | [Structs](#structs): several values with names |
| `TUPLE(INT, VARCHAR)` | | The same without names |
| `MAP(VARCHAR, INT)` | | [Maps](#maps): any number of keys with their values |
| `JSON` | `JSONB` | Any [JSON](#json) value, as text that is known to be valid |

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
| Comparison | `= <> < <= > >=`, `BETWEEN`, `IN`, `= ANY`, `> ALL`, `IS NULL`, `IS TRUE`, `IS DISTINCT FROM` |
| Logic | `AND OR NOT`, `CASE WHEN`, `IF(a, b, c)` |
| Text | `\|\|`, `LIKE` (`~~`), `ILIKE` (`~~*`), `^@` (starts with), `SIMILAR TO`, `~` and `~*` for [patterns](#regular-expressions) |
| Bits | `& \| ~ << >>`, `xor()` |
| Dates and times | `day + 1`, `day - day`, `day + time '12:00'`, `t - t`, `t + INTERVAL 2 MONTH`, `t AT TIME ZONE 'UTC'` |
| Intervals | `+ -` with each other, `* /` with a number |
| [Lists](#lists) | `l[1]`, `l[2:3]`, `l \|\| [4]`, `&&`, `@>`, `<@`, `x IN l`, `x = ANY(l)`. `+` joins lists too |
| [Structs](#structs) | `s.a`, `s['a']`, `(a, b) IN (...)` |
| [Maps](#maps) | `m['a']`, `m.a` |
| [JSON](#json) | `j->'a'`, `j->>'a'`, `j.a`, `j['a']`, `j[0]` |

## Times and time zones

An `INTERVAL` has three parts that stay apart: months, days and microseconds. So a month after January 31 is
the last day of February, and a day is a day, also when the clocks change. For comparing, sorting and grouping a month
has 30 days and a day 24 hours, as in DuckDB.

```sql
select timestamp '2024-01-31 09:00' + interval '1 month' as pay, interval '1 day' * 2.5 as wait,
       timestamp '2024-03-01 18:30' - timestamp '2024-02-28 12:00' as gone, age(date '2024-03-01', date '2023-01-15') as age;
```

```text
┌─────────────────────┬─────────────────┬─────────────────┬────────────────────────┐
│ pay                 │ wait            │ gone            │ age                    │
│ timestamp           │ interval        │ interval        │ interval               │
├─────────────────────┼─────────────────┼─────────────────┼────────────────────────┤
│ 2024-02-29 09:00:00 │ 2 days 12:00:00 │ 2 days 06:30:00 │ 1 year 1 month 17 days │
└─────────────────────┴─────────────────┴─────────────────┴────────────────────────┘
1 row
```

These are all intervals: `interval '1 year 3 days 04:05:06'`, `interval 3 day`, `interval (n) hour`, `to_days(n)`.

A `TIMESTAMP WITH TIME ZONE` is a moment. The table keeps it in UTC, and the time zone of the session decides how it looks and in which
day, hour or month it is. That is the zone of the computer, or on the website that of the browser, until `SET timezone` says otherwise. A text without
an offset is a time in that zone.

```sql
set timezone = 'America/New_York';
select timestamptz '2024-03-10 06:30:00Z' as shown, timestamptz '2024-03-10 06:30:00Z' + interval 1 day as next_day,
       date_trunc('day', timestamptz '2024-03-10 06:30:00Z') as day, timestamptz '2024-03-10 06:30:00Z' at time zone 'Asia/Tokyo' as in_tokyo;
```

```text
┌──────────────────────────┬──────────────────────────┬──────────────────────────┬─────────────────────┐
│ shown                    │ next_day                 │ day                      │ in_tokyo            │
│ timestamp with time zone │ timestamp with time zone │ timestamp with time zone │ timestamp           │
├──────────────────────────┼──────────────────────────┼──────────────────────────┼─────────────────────┤
│ 2024-03-10 01:30:00-05   │ 2024-03-11 01:30:00-04   │ 2024-03-10 00:00:00-05   │ 2024-03-10 15:30:00 │
└──────────────────────────┴──────────────────────────┴──────────────────────────┴─────────────────────┘
1 row
```

`AT TIME ZONE` turns a moment into the `TIMESTAMP` that clocks in the zone show, and such a `TIMESTAMP` back into the moment. The
rules for the zones come from the operating system. The website knows only UTC and the zone of the browser.

## Lists

A list holds any number of values of one type, in order, some of which may be NULL. Lists can be stored, compared,
sorted, grouped and joined like any other value.

```sql
create table walks (id bigint, tags varchar[], counts int[]);
insert into walks values (1, ['pond', 'rain'], [4, 0, 9]), (2, [], [2]), (3, null, '[7, 1]');
select id, tags[1] as first, counts[-1] as last, counts[1:2] as two, len(counts) as n from walks order by id;
select species, list(id order by id) as ids from birds group by species order by species;
```

Places count from 1, and from the end with a minus. A place that is not there gives NULL. `l[from:to]` includes
both ends, and either can be left out. Both work on text too.

`unnest` turns a list into rows, in the select list or in `FROM`:

```sql
select id, unnest(tags) as tag from walks;
select tag, count(*) as walks from walks, unnest(tags) u(tag) group by tag order by tag;
select id, n, place from walks left join unnest(counts) with ordinality u(n, place) on true order by id, place;
```

In the select list, several lists are opened side by side, and shorter ones filled up with NULL. A row whose lists are
all empty disappears, there as in `FROM`. `LEFT JOIN ... ON true` keeps it. `unnest(l, recursive := true)` opens lists in
lists as well, and `max_depth := 2` two levels.

Each element can go through an expression, written as a lambda or as in Python. The old way to write a lambda,
`x -> x * 10`, is refused, as in DuckDB 2:

```sql
select list_transform([1, 2, 3], lambda x: x * 10) as tens, [x for x in [1, 2, 3] if x <> 2] as odd,
       list_reduce([1, 2, 3], lambda a, b: a * b) as product;
```

| | |
|---|---|
| Making them | `[1, 2]`, `list_value` (`list_pack`), `range(from, to, step)` `generate_series(from, to)`, `array(SELECT ...)`, `list(x)` (`array_agg`) as an [aggregate](#aggregates) |
| From text | `string_split` (`str_split`, `split`, `string_to_array`) `string_split_regex` (`str_split_regex`, `regexp_split_to_array`) `regexp_extract_all` |
| One element | `list_extract` (`list_element`) `list_first` `list_last` |
| Some of them | `list_slice` `list_select` `list_where` `list_filter` (`filter`) `list_pop_back` `list_pop_front` `list_resize` |
| Looking for one | `list_contains` (`list_has`) `list_position` (`list_indexof`) `list_has_any` `list_has_all` |
| Putting together | `list_concat` (`list_cat`) `list_append` (`list_push_back`) `list_prepend` (`list_push_front`) `flatten` `list_intersect` |
| Order | `list_sort` `list_reverse_sort` `list_reverse` `list_grade_up` `list_distinct` |
| Every element | `list_transform` (`list_apply`, `apply`) `list_reduce` (`reduce`) |
| To one value | `len` (`list_length`) `list_unique` `array_to_string`, and `list_sum`, `list_max`, `list_string_agg` and so on for most [aggregates](#aggregates), or `list_aggregate(l, 'sum')` (`list_aggr`) |
| As vectors | `list_distance` `list_cosine_similarity` `list_cosine_distance` `list_inner_product` (`list_dot_product`) `list_negative_inner_product` (`list_negative_dot_product`) |

All that begin with `list_` can also be written with `array_`, except the aggregates.

## Structs

A struct holds a fixed set of values that belong together, each with a name and a type of its own. Structs can be stored,
compared, sorted, grouped and joined, can sit in lists and hold lists, and have other structs inside.

```sql
create table rings (id bigint, bird struct(name varchar, age int), seen struct(place varchar, times int)[]);
insert into rings values (1, {'name': 'Ann', 'age': 3}, [{'place': 'pond', 'times': 2}, {'place': 'reeds', 'times': 1}]),
                         (2, {'name': 'Bo', 'age': null}, []), (3, null, null);
select id, bird.name, seen[1].place as first, struct_update(bird, age := coalesce(bird.age, 0) + 1) as older from rings order by id;
select id, bird.* from rings where bird.age > 1;
```

`s.a` and `s['a']` take a field out, whatever the case of its name. A name with a point is first looked up as `table.column`,
and then as `column.field`. The name of a table alone gives the whole row as a struct, as in `select r from rings r`. If a struct
is NULL, so are its fields. A field that does not exist is an error.

`unnest(s)` and `s.*` make a column of each field. A list of structs takes two steps, or `recursive := true`:

```sql
select id, unnest(seen, recursive := true) from rings;
select id, s.place, s.times from rings, unnest(seen) u(s);
```

Several values in brackets are a struct without names, which `row(a, b)` makes as well. This is how to compare more than one
column at once. Its values are taken out by place, as in `r[1]`:

```sql
select species, day from birds where (species, day) in (select species, max(day) from birds group by species) order by species;
```

| | |
|---|---|
| Making them | `{'a': 1, 'b': 'x'}`, `struct_pack(a := 1, b := 'x')`, `row(1, 'x')`, `(1, 'x')`, `'{a: 1, b: x}'::STRUCT(a INT, b VARCHAR)` |
| One field | `struct_extract(s, 'a')`, and by place `struct_extract_at(s, 1)` |
| Changed copies | `struct_insert(s, c := 2)` adds fields, `struct_update(s, a := 2)` replaces or adds them, `struct_concat(s, t)` joins two |
| About the fields | `struct_keys(s)` `struct_values(s)` `struct_contains(s, value)` (`struct_has`) `struct_position(s, value)` (`struct_indexof`) |

Structs with different fields, in a list, a `CASE` or a `UNION`, become one with the fields of both, and NULL where one is
missing. Structs compare field by field, in their order. Inside them NULL is equal to NULL and greater than everything else.

## Maps

A map has keys and values. All keys have one type and all values another, and each row can have other keys. Use a struct when the names are always
the same.

```sql
create table visits (lake varchar, seen map(varchar, int));
insert into visits values ('north', map {'teal': 4, 'smew': 1}), ('south', map {'teal': 2});
select lake, seen['teal'] as teals, seen['smew'] as smews, cardinality(seen) as kinds, map_keys(seen) as names from visits;
```

```text
┌─────────┬────────┬────────┬────────┬──────────────┐
│ lake    │ teals  │ smews  │ kinds  │ names        │
│ varchar │ bigint │ bigint │ bigint │ varchar[]    │
├─────────┼────────┼────────┼────────┼──────────────┤
│ north   │      4 │      1 │      2 │ [teal, smew] │
│ south   │      2 │   NULL │      1 │ [teal]       │
└─────────┴────────┴────────┴────────┴──────────────┘
2 rows
```

| | |
|---|---|
| Making them | `map {'a': 1}`, `map(['a', 'b'], [1, 2])`, `map_from_entries([('a', 1)])`, `map_concat(m, n)`, where the last map with a key wins |
| One value | `m['a']` (`map_extract_value(m, 'a')`), NULL if the key is not there. `map_extract(m, 'a')` (`element_at`) gives a list with it, or an empty one |
| All of it | `map_keys(m)` `map_values(m)` `map_entries(m)`, the last as a list of structs with `key` and `value`, and `cardinality(m)`, how many there are |
| Asking | `map_contains(m, key)` `map_contains_value(m, value)` `map_contains_entry(m, key, value)` |

A key is there once and is not NULL. Two maps are equal when they have the same entries in the same order.

## JSON

[Files of JSON](#reading-files) become ordinary columns, lists and structs, and seldom need any of this. It is for JSON
in a column, whether that is of the type `JSON` or of text.

```sql
create table reports (id int, j json);
insert into reports values (1, '{"site": "reed bed", "seen": [{"species": "teal", "n": 4}, {"species": "smew", "n": 1}]}'),
  (2, {'site': 'weir', 'seen': []});
select id, j->>'site' as site, json_array_length(j->'seen') as kinds, j->'$.seen[*].species' as species from reports order by id;
```

```text
┌────────┬──────────┬────────┬──────────────────┐
│ id     │ site     │ kinds  │ species          │
│ bigint │ varchar  │ bigint │ json[]           │
├────────┼──────────┼────────┼──────────────────┤
│      1 │ reed bed │      2 │ ["teal", "smew"] │
│      2 │ weir     │      0 │ []               │
└────────┴──────────┴────────┴──────────────────┘
2 rows
```

`->` gives JSON, and `->>` text. In JSON a text has quotes around it, so use `->>` to compare with one:

```sql
select id, (j->>'$.seen[0].n')::int + 1 as more from reports where j->>'site' = 'reed bed';
```

| Path | Leads to |
|---|---|
| `'a'` | The field `a`, whatever other characters are in the name |
| `2`, `-1` | An element of an array. Unlike lists, these count from 0. `-1` is the last one |
| `'$.a[0].b'`, `'$."odd name"'` | Several steps down |
| `'$.a[*]'`, `'$.*'` | A list of all elements, or of all fields |
| `'$..a'` | A list of every `a`, however deep |
| `'/a/0/b'` | The same as `'$.a[0].b'`, as a JSON pointer |

A path that leads nowhere gives NULL. A list of paths gives a list.

| | |
|---|---|
| Taking out | `json_extract(j, path)` (`json_extract_path`), the same as `->`; `json_extract_string(j, path)` (`json_extract_path_text`), the same as `->>`; `json_value(j, path)`, NULL for objects and arrays |
| Making | `json_object('a', 1, ...)` `json_array(1, ...)` `to_json(x)` (`json_quote`, `array_to_json`, `row_to_json`) `json(text)`, and the aggregates `json_group_array(x)` and `json_group_object(name, x)` |
| Asking | `json_type(j)` `json_keys(j)` `json_array_length(j)` `json_exists(j, path)` `json_contains(j, part)` `json_valid(text)` `json_structure(j)`. The first three take a path too |
| Changing | `json_merge_patch(j, change)` replaces fields, and removes those that are `null` in the change. `json_pretty(j)` adds line breaks |
| Other types | `from_json(j, '{"site": "VARCHAR", "seen": [{"n": "INT"}]}')` (`json_transform`) makes lists and structs. What does not fit is NULL, or an error with `from_json_strict` (`json_transform_strict`) |

`j::STRUCT(site VARCHAR)` and `j::INT[]` work as well, and so does the other way, `x::JSON`. `null` in JSON is a value, not
NULL, but becomes one as soon as it is taken out as another type. Two JSON values compare and
sort as text.

## Regular expressions

```sql
select species from birds where species ~ '^t.*l$';
select regexp_replace('2024-03-05', '(\d+)-(\d+)-(\d+)', '\3.\2.\1') as nice, regexp_extract('ring no. 4711', '\d+') as ring;
```

| | |
|---|---|
| `text ~ pattern`, `regexp_matches(text, pattern)` | Whether the pattern occurs anywhere. `~*` ignores case, and `!~` and `!~*` are the opposites |
| `text SIMILAR TO pattern`, `regexp_full_match(text, pattern)` | Whether it is the whole text |
| `regexp_extract(text, pattern, group)` | The first match, or one of its groups. Empty if there is none |
| `regexp_replace(text, pattern, with)` | Replaces the first match, or all with the option `'g'`. `\1` to `\9` are the groups, and `\0` is the whole match |
| `regexp_extract_all(text, pattern, group)` | All matches, as a [list](#lists) |
| `regexp_split_to_array(text, pattern)` | What is between the matches, as a list |
| `regexp_escape(text)` | Makes a pattern that matches exactly this text |

All but the last take options as another argument: `i` ignores case, `s` lets `.` match line breaks too, `l` takes the
pattern as plain text, and `k` makes `regexp_extract` return the text itself if nothing matches.

Patterns are written as in DuckDB, that is, as in RE2: `[a-z]`, `\d \w \s \b`, `(a|b)`, `(?:...)`, `* + ? {2,3}`, each
with a `?` behind it for the shortest match, `(?i)`, `\pL` and `\p{Greek}`. `\w`, `\d` and `\b` only know the letters
and digits of ASCII. Look-ahead and back-references are refused. So a pattern never takes more time than the length of
the text accounts for.

`E'a\tb\n'` is text with escapes, and `$$it's$$` is text without any.

## Reading files

```sql
copy birds to 'birds.parquet';
copy birds to 'birds.csv';
copy birds to 'birds.json';
```

```sql
from 'birds.parquet';
from 'bird*.csv';
select species, day + 1 as next from 'birds.json';
from read_parquet(['birds.parquet', 'birds.parquet'], filename=true) limit 1;
create table again (id bigint, species varchar, day date, seen decimal(6,1));
copy again from 'birds.parquet';
select count(*) from glob('*.parquet');
```

A name in quotes that ends in `.parquet` is read as Parquet, `.json`, `.jsonl` and `.ndjson` as JSON, and any other as CSV. Names can be patterns
with `*`, `?`, `[a-z]`, `[!a-z]` and `**`. `COPY ... FROM` takes them too.

| Function | Reads |
|---|---|
| `read_parquet(file)`, `parquet_scan(file)` | Parquet |
| `read_csv(file)`, `read_csv_auto(file)` | CSV |
| `read_json(file)`, `read_json_auto(file)` | JSON |
| `read_ndjson(file)`, `read_ndjson_auto(file)` | JSON with one value on each line |
| `read_json_objects(file)`, `read_ndjson_objects(file)` | JSON, each value as it is, in a column `json` |
| `glob(pattern)` | The names of the files that match |

Each takes one name or a list `['a', 'b']`. All but `glob` also take options:

| Option | Does |
|---|---|
| `union_by_name=true` | Columns of all files, NULL where a file has none. Otherwise a missing column is an error |
| `filename=true` | Adds the column `filename`. With `filename='source'` it is called that |
| `hive_partitioning=false` | Ignores folders like `year=2024`. Otherwise they are columns, if all files have the same ones |
| `header=true` | CSV: the first line has the names |
| `delim=';'`, `sep=';'` | CSV: what is between the values |
| `binary_as_string=true` | Parquet: binary columns are text, as some old programs do not mark their text |

JSON files have one value after another, usually one on each line, or a single array with all of them. If the values are
objects, their fields are the columns. The types come from the first 20,480 values of each file: objects become
[structs](#structs), or [maps](#maps) when there are very many different names in them, arrays [lists](#lists), and texts that are all dates, times or timestamps get these types. Where no type
fits everything, the column is JSON. A field that some objects lack is NULL there.

| Option for JSON | Does |
|---|---|
| `columns={'id': 'BIGINT', 'tags': 'VARCHAR[]'}` | Reads these fields with these types, and nothing else |
| `sample_size=-1` | Looks at all values before it decides on the types, or at that many |
| `ignore_errors=true` | NULL for what does not fit its type, and a row of NULLs for a line that is not JSON |
| `format='newline_delimited'` (`'nd'`), `'array'`, `'unstructured'` | How values are separated, instead of finding out. The last is for values that take several lines |
| `records=false` | Each value is one column, also if it is an object |
| `maximum_depth=2` | What is deeper than this stays JSON |
| `convert_strings_to_integers=true` | Reads `"12"` as a number, if the whole column is like this |

The column `filename` can be named in any query over files, also without the option. Columns are
matched by name, whatever their order. In Parquet the types are those of the first file, or fit all files
with `union_by_name`. In CSV and JSON they fit all files, going by the first values of each. A later value that does not fit
is an error, but only in a query that uses its column.

Folder values are BIGINT, DATE or TIMESTAMP when every one of them is written in the usual way, and text
otherwise. `month=01` is text, because of the zero. `__HIVE_DEFAULT_PARTITION__` is NULL.

Parquet files may use any page version or encoding, and Snappy, Gzip, Zstandard, LZ4_RAW or no
compression. Nested columns become [lists](#lists), [structs](#structs) and [maps](#maps). A UUID becomes text, and small and half floats DOUBLE.

### Files from the web and from S3

```sql
from 'https://example.com/birds.parquet';
select species, sum(seen) from 's3://my-birds/year=*/*.parquet' where year = 2024 group by all;
```

A name that begins with `http://`, `https://` or `s3://` works wherever that of a file does, except for writing. Of a Parquet file only the
columns and row groups that the query needs are fetched. A CSV or JSON file is fetched whole. `EXPLAIN ANALYZE` says how much came over the
network, and nothing is kept for the next statement. The [folders](#reading-files) of an address are columns too, and rule files out before they are opened.

Names in `s3://` can be patterns, also in `glob()`. Those in `https://` cannot, as a web server has no list of its files.

Keys for S3 come from the first of these that has some:

```sql
create secret birds (type s3, key_id 'AKIA...', secret '...', region 'eu-west-1', scope 's3://my-birds');
set s3_region = 'eu-west-1';
select name, scope from duckdb_secrets();
drop secret birds;
```

1. A secret whose `scope` the address begins with. If there are several, the one with the longest scope. Without a `scope` it is for all of `s3://`.
2. The settings `s3_access_key_id`, `s3_secret_access_key`, `s3_session_token`, `s3_region`, `s3_endpoint`, `s3_url_style` and `s3_use_ssl`.
3. The environment: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, `AWS_REGION` and `AWS_ENDPOINT_URL`.

Without any, the request is made without a key, which is enough for public buckets.

| In `CREATE SECRET` | Is |
|---|---|
| `type s3` | Always needed |
| `key_id`, `secret`, `session_token` | The key |
| `region` | Where the bucket is. If that is wrong and the server says so, the right one is used |
| `endpoint` | Another server than Amazon's, such as `'localhost:9000'` |
| `url_style 'path'` or `'vhost'` | Whether the bucket comes after the name of the server or in front of it. With an `endpoint` it comes after |
| `use_ssl false` | `http` instead of `https`, for a server of your own |
| `scope 's3://bucket'`, `scope ['s3://a', 's3://b']` | What the secret is for |
| `provider credential_chain` | Takes the key from the environment or from `~/.aws`, where `AWS_PROFILE` picks one |

`CREATE OR REPLACE SECRET` changes one, and `IF NOT EXISTS` leaves it. Secrets are gone when the program ends. They are not written into the
database, the history of the shell or messages.

This needs the program `curl`, which macOS and most Linux systems have. It also takes the proxy from the environment. The temporary folder
needs room for what is fetched.

## Writing files

```sql
copy birds to 'copy.parquet';
copy (select species, count(*) as n from birds group by species) to 'counts.csv' (header true, delimiter ';');
copy birds to 'export.txt' (format parquet);
```

[Lists](#lists) and [structs](#structs) keep their types in Parquet files, where other programs can read them too:

```sql
copy (select species, list(birds) as counts, {'first': min(day), 'last': max(day)} as seen from birds group by species) to 'seen.parquet';
select species, len(counts), seen.first from 'seen.parquet';
```

In CSV files they are text like `[1, 2]` and `{'a': 1}`, which `COPY ... FROM` reads back into columns of these types.

JSON files get one object on each line. With `ARRAY true` it is one array:

```sql
copy (select species, list(day) as days from birds group by species) to 'days.json' (array true);
select species, days[1] from 'days.json' where species = 'teal';
```

The format follows from the name, or from `FORMAT csv`, `FORMAT parquet` or `FORMAT json`. Parquet files are compressed
with Snappy. The file is written while the query runs, under another name. It gets its own name when it is
complete, so an error leaves an older file as it was.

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
| Binary data | `encode` (text to BLOB) `decode` `to_base64` (`base64`) `from_base64` `hex` `unhex` (`from_hex`) `octet_length` `md5` `sha256`, and `repeat`, `array_slice` and `\|\|` |
| Text | `length` (`len`, `char_length`, `character_length`) `strlen` `bit_length` `lower` (`lcase`) `upper` (`ucase`) `trim` `ltrim` `rtrim` `lpad` `rpad` `left` `right` `substr` (`substring`) `split_part` `replace` `translate` `repeat` `reverse` `concat` `concat_ws` |
| Searching text | `contains` `starts_with` (`prefix`) `ends_with` (`suffix`) `strpos` (`instr`) `levenshtein` (`editdist3`) `hamming` (`mismatches`) `jaccard` |
| [Lists](#lists), [maps](#maps) | See there |
| [JSON](#json) | See there |
| [Regular expressions](#regular-expressions) | `regexp_matches` `regexp_full_match` `regexp_extract` `regexp_replace` `regexp_escape` |
| Characters and hashes | `chr` `ascii` `unicode` (`ord`) `md5` `sha1` `sha256` |
| NULL and choice | `coalesce` (`ifnull`) `nullif` `if` `typeof` |
| Parts of a date | `date_part` (`datepart`) `extract(year from x)` `year` `quarter` `month` `week` `day` `hour` `minute` `second` `dayname` `monthname` `epoch` and the like |
| Date arithmetic | `date_trunc` (`datetrunc`) `date_diff` (`datediff`) `date_sub` (`datesub`) `date_add` `last_day` `time_bucket` |
| Now | `now` (`current_timestamp`, `transaction_timestamp`, `get_current_timestamp`) with time zone, `current_localtimestamp` (`localtimestamp`) without, `current_date` (`today`), `current_time` (`localtime`, `current_localtime`, `get_current_time`), the same in the whole statement |
| Making and showing dates | `make_date` `make_timestamp` `make_timestamp_ms` `make_timestamptz` `make_time` `to_timestamp` `epoch_ms` `epoch_us` `epoch_ns` `strftime` `strptime` (`try_strptime`) |
| Intervals | `to_years` `to_quarters` `to_months` `to_weeks` `to_days` `to_hours` `to_minutes` `to_seconds` `to_milliseconds` `to_microseconds` `to_decades` `to_centuries` `to_millennia` `age` `normalized_interval` |
| Time zones | `timezone(zone, t)`, the same as `t AT TIME ZONE zone`, `timezone(t)` `timezone_hour` `timezone_minute` |
| Settings | `current_setting('timezone')`, also `memory_limit` and `temp_directory` |
| Chance | `random` |
| [Sequences](#numbers-that-count-up) | `nextval` `currval` `lastval` `setval` |
| Rows from nothing | `range(n)` `range(from, to, step)` `generate_series(from, to)`, in `FROM` |

```sql
select upper(species) as loud, strftime(day, '%d %B %Y') as nice, time_bucket(interval 7 day, day) as week, day + interval 1 month as later
from birds order by id limit 2;
```

`range` leaves its end out, and `generate_series` includes it. In `FROM range(3) AS n` the column is called `n`, as is that of `unnest(l) AS n`.

## Aggregates

| Group | Functions |
|---|---|
| Totals | `count` `count_if` (`countif`) `sum` `avg` (`mean`) `min` `max` `product` `bool_and` `bool_or` `fsum` (`kahan_sum`, `sumkahan`) `favg` `geomean` (`geometric_mean`) |
| Spread | `stddev` (`stddev_samp`) `stddev_pop` `variance` (`var_samp`) `var_pop` `sem` `mad` `skewness` `kurtosis` `kurtosis_pop` `entropy` |
| Middle | `median` `quantile` (`quantile_disc`) `quantile_cont` `approx_quantile` `mode` |
| Two columns | `corr` `covar_pop` `covar_samp` `regr_slope` `regr_intercept` `regr_r2` `regr_count` `regr_avgx` `regr_avgy` `regr_sxx` `regr_syy` `regr_sxy` |
| Bits and counting | `bit_and` `bit_or` `bit_xor` `approx_count_distinct` |
| Picking a row | `first` (`arbitrary`) `last` `any_value` `arg_min` (`argmin`, `min_by`) `arg_max` (`argmax`, `max_by`) |
| Text, lists and JSON | `string_agg` (`group_concat`, `listagg`) `list` (`array_agg`) `json_group_array` `json_group_object` |

They take `DISTINCT`, `ORDER BY` inside the parentheses, and `FILTER (WHERE ...)`. Only `covar_pop` and those made
from it have no `DISTINCT`.

```sql
select count(distinct species) as kinds, string_agg(species, ', ' order by species) as names,
       sum(seen) filter (where day < date '2024-04-01') as spring, arg_max(species, seen) as most
from birds;
```

Without an `ORDER BY`, `string_agg`, `list` and `first` go by the order of the input, whichever core gets there first.

## Window functions

`row_number` `rank` `dense_rank` `percent_rank` `cume_dist` `ntile` `lag` `lead` `first_value` `last_value`
`nth_value`, and the aggregates except `approx_count_distinct`, `entropy` and `mad`.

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

## Functions of your own

```sql
create function per_day(n, days := 30) as round(n / days, 2);
create function seen_since(d) as table select id, species from birds where day >= d;
select per_day(45) as a, per_day(45, days := 90) as b;
select * from seen_since(date '2024-03-05') order by id;
```

```text
┌────────┬────────┐
│ a      │ b      │
│ double │ double │
├────────┼────────┤
│    1.5 │    0.5 │
└────────┴────────┘
1 row
┌────────┬─────────┐
│ id     │ species │
│ bigint │ varchar │
├────────┼─────────┤
│      2 │ teal    │
│      3 │ smew    │
│      4 │ NULL    │
└────────┴─────────┘
3 rows
```

A function is an expression with holes for its parameters, or with `AS TABLE` a query to use in `FROM`. DuckDB calls it a macro, and
`CREATE MACRO` does the same. It is part of the database file, unless it is `TEMP`.

- **Parameters** can have a default, `days := 30`, and a type, `d date`. Several forms with other numbers or types of parameters
  stand behind each other: `create function area(r) as pi() * r * r, (a, b) as a * b`.
- **Aggregates** are fine: with `create function spread(x) as max(x) - min(x)` you can write `spread(seen) FILTER (WHERE id > 1)` and `GROUP BY` as with `sum`.
- **Your names win:** a function called `lower` takes the place of the one that is there.
- **It costs nothing extra,** as a query looks as if you had written the body where the call is.

For what SQL cannot do, or for another file format, write an [extension](EXTENSIONS.md) in Python, C or any other language.

## Where answers differ

- **The body of a function of your own** sees its parameters and nothing else of the query around it. In DuckDB a column there that has the name of one in
  the body can get in between. An argument is worked out once, so `f(random())` uses one number wherever `f` has its parameter. A parameter goes before a column of the same name, where DuckDB refuses the function. And
  `OVER`, `FILTER` and `DISTINCT` work behind a function that is made of aggregates.
- **Every whole number is a BIGINT.** Where DuckDB's answer depends on a smaller type, as in
  `bit_count(-1)` or `typeof(1)`, or needs 128 bits, as in `factorial(21)`, ours differs or is an error.
- **Whole numbers beyond BIGINT** that you write down are `DECIMAL(n,0)`, where DuckDB has HUGEINT, and hold the same digits.
- **`list_distinct`** keeps the order of the list. DuckDB's result comes in any order.
- **`[]` on its own** makes a column of BIGINT[] in a new table. DuckDB's cannot hold values.
- **`-0.0` in a list or struct** becomes `0.0`.
- **Lists of structs with one field, from old Parquet writers:** where the format says that the struct is the element,
  BloodyDuck keeps it. DuckDB gives a list of the field.
- **A struct with a number in one row and text in another** needs a CAST, as do lists. DuckDB makes both text.
- **Whole numbers in JSON files** are BIGINT, or DOUBLE if they do not fit. DuckDB also has HUGEINT and UBIGINT, which
  `json_structure` shows too.
- **Objects without any fields in JSON files** stay JSON.
- **A UUID** is text, in JSON and Parquet files too.
- **A field that is `null` everywhere** is JSON. DuckDB has a type `NULL` for it.
- **`a->'b' = c` and `a->'b' IS NULL`** do what they look like. In DuckDB `->` comes last, and they need brackets.
- **`json_type`, `json_exists` and the like** take no path with `*` or `..` in it.
- **A cast of JSON that is not an object to a STRUCT** gives NULL with `TRY_CAST`. DuckDB gives a struct of NULLs.
- **`current_time`** is a TIME. DuckDB's has a time zone.
- **`avg()` of intervals** is rounded to the nearest microsecond. DuckDB cuts off the rest of each part.
- **Groups of equal intervals**, such as `1 month` and `30 days`, show the form with the largest units. DuckDB shows the first one it finds.
- **`greatest()` and `least()` of intervals** go by their length, like `<`. DuckDB's go by months first.
- **The hour that a clock shows twice in autumn:** `date_trunc('hour')` and `date_diff('hour')` keep the two apart.
- **Timestamps finer than a microsecond**, like `TIMESTAMP_NS`, are not there. `TIMESTAMP_S` and `TIMESTAMP_MS` are TIMESTAMP.
- **`approx_quantile`** gives the exact value, and `approx_count_distinct` another estimate than DuckDB's, usually
  within 5%.
- **Foreign keys** can have `ON DELETE` and `ON UPDATE` with `CASCADE`, `SET NULL` and `SET DEFAULT`, which DuckDB refuses. Rows that refer to each
  other can come or go in one statement, and a row can be changed or replaced while others refer to it. DuckDB refuses some of that.
- **Constraints** keep the names that you give them, and can be added and dropped. A generated name has each column once: `t_a_check`,
  where DuckDB may say `t_a_a_check`.
- **`SERIAL` and `IDENTITY`** work. DuckDB has neither.
- **`CREATE OR REPLACE SEQUENCE`** works while a table uses the sequence, and that goes on with the new one.
- **A temporary table** cannot have the name of one in the file. In DuckDB it hides that one.
- **A view with `PIVOT` and no `IN`** finds its columns each time it is used. DuckDB refuses it.
- **CSV files with their columns in different orders** get types by name. DuckDB goes by place, and may end up
  with text.
- **`union_by_name` over a number and a date** gives text. DuckDB refuses.
- **Folders that differ only in capital letters**, such as `k=a` and `k=A`, are one folder on most Macs.
  `PARTITION_BY` refuses to write both. DuckDB lets the second replace the first, and its rows are gone.
- **Folder names like `a%20b=1`** give a column called `a b`. DuckDB calls it `a%20b`.
- **`""` in a CSV file** is empty text. DuckDB reads it as NULL.
- **A real column called `filename`** goes before the one that is made up. DuckDB calls it ambiguous.
- **Order:** as in DuckDB, rows without an `ORDER BY` can come in any order.

- **A view in another schema or database** finds only what can be found from there. DuckDB also looks where you are when you create it. Write the
  full name. If a temporary table has the name of a saved one, a saved view reads the saved one.
- **`DETACH`** in a transaction that has changed something is refused, also if that was another database.

## Not supported

**Types.** No `histogram` and no `list_zip`. No structs without fields, as in `{}`. No lists of quantiles, and no `arg_min(x, y, n)`. No lists of
a fixed size, as in `INT[3]`. No UUID, ENUM, UNION or BIT, and no TIME with a time zone.

**Time zones.** `AT TIME ZONE` takes a constant, not a column. A timestamp as text can have an offset, `Z` or `UTC`, but no other name of a zone.

**Statements.** No `PREPARE` or `EXECUTE`, and no `COPY FROM DATABASE`. No temporary schemas. `ATTACH` opens no other kinds of databases and nothing on the web. No index on an expression or on some of the rows. No generated columns other than
`IDENTITY`, no `MATCH FULL`, and no rules that wait for the end of a transaction (`DEFERRABLE`).

**Queries.**
- A subquery in the `ON` of a join cannot read the query around it. Neither can a recursive query, a `LIMIT` with a
  percentage or a `FULL JOIN` whose parts would need it.
- `ASOF SEMI` and `ASOF ANTI` joins, `POSITIONAL JOIN`, and samples.
- `(a, b) IN (SELECT ...)` outside of `WHERE`, with more than 1,000 rows, in the places where a subquery cannot be joined.
- `COLUMNS()` with a function, or in `WHERE`.
- `EXCLUDE` in window frames, and `DISTINCT` and `IGNORE NULLS` in window functions.

**Functions.** No `\C` in a pattern. No `json_each()` or `json_tree()`. No `format()`, `printf()`, `hash()` or `uuid()`, and no functions behind a point, as in
`s.upper()`. `strptime()` reads neither week numbers nor the names of time zones, and takes one format, not a list.

**Files.** No `OVERWRITE`, `FILENAME_PATTERN` or `COMPRESSION` in `COPY`. No Excel, no compressed CSV or JSON,
no `dateformat` for JSON. Files can be read [from the web](#files-from-the-web-and-from-s3), but not written there, and of S3 there are no `r2://`, `gcs://` or
`hf://`, no permanent secrets, and none for other servers than S3.

**Size.** These have to fit in memory, whatever the limit says: temporary tables, a database without a file, the
rows a recursive query finds, the right side of an `ASOF` join, a window without `PARTITION BY`, all values of one group for a median, `string_agg`, `list` or `mode`, and the hashed side of an outer,
`SEMI` or `ANTI` join without an equality or with one key in most of its rows, the new rows of an `INSERT` with `ON CONFLICT`, and the rows that a `MERGE` changes or adds. `string_agg` can return 4 GB at
most, and so can `list`.

Brackets, calls and subqueries can be 100 deep, and a chain like `1 + 1 + ...` can have 200 steps without brackets.
`AND` and `OR` can join thousands of conditions.

**Running.** Each program runs one statement at a time, and only one program can write at a time. Saving to the database file cannot be stopped with
Ctrl-C. On the web page a transaction has to begin and end in one run, and there are no files.
