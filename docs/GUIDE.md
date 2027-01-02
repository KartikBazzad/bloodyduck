# Guide

This walks through BloodyDuck from the first table to a folder full of files. Every example works in
the order it is written. For the details of the language, see the [SQL reference](SQL.md).

- [Running SQL](#running-sql)
- [The shell](#the-shell)
- [Making a table](#making-a-table)
- [Asking questions](#asking-questions)
- [Getting to know a table](#getting-to-know-a-table)
- [Totals and tables for reading](#totals-and-tables-for-reading)
- [Matching by the nearest time](#matching-by-the-nearest-time)
- [Lists in a column](#lists-in-a-column)
- [Values that belong together](#values-that-belong-together)
- [Files](#files)
- [JSON](#json)
- [Many files as one table](#many-files-as-one-table)
- [Views and changing tables](#views-and-changing-tables)
- [Changing data safely](#changing-data-safely)
- [Data larger than memory](#data-larger-than-memory)
- [Why is it slow?](#why-is-it-slow)
- [Using it from a script](#using-it-from-a-script)

## Running SQL

If you have not got it yet, [install it](INSTALL.md) with one line. There are three ways to use it:

```bash
bloodyduck birds.bdb -c "select 40 + 2 as answer"
echo "select 40 + 2 as answer" | bloodyduck birds.bdb
```

or `bloodyduck birds.bdb` for the shell. The file is created when there is something to save. Without a
file name the database lives in memory and is gone afterwards.

Any number of programs can have the same file open. Each statement sees everything that was saved before it, and nobody waits to read.
Programs that write take turns. With `-readonly` a program never writes.

## The shell

A statement ends with `;` and may take several lines.

| Key | Does |
|---|---|
| Up, Down | Move through the statement, then through earlier ones |
| Tab | Completes keywords, functions, tables and columns |
| Ctrl-C | Drops what you typed. While a statement runs, stops it |
| Ctrl-D | Leaves |

| Command | Does |
|---|---|
| `.tables` | Lists the tables |
| `.schema TABLE` | Shows the columns of a table, or of all |
| `.timer on` | Prints how long each statement took |
| `.mode box`, `csv` or `json` | Changes how results look |
| `.rows N` | Shows at most N rows in boxes. 40 at first |
| `.read FILE` | Runs the SQL in a file |
| `.quit` | Leaves |

Statements are kept in `~/.bloodyduck_history`, which only you can read.

## Making a table

Usually from a file (see [below](#files)). Here `range()` makes 100,000 sightings of birds instead:

```sql
create table sightings as
select range as id,
       date '2023-01-01' + range % 730 as day,
       case range * 7 % 5 when 0 then 'mallard' when 1 then 'ruddy duck' when 2 then 'pintail' else 'teal' end as species,
       range * 31 % 40 + 1 as birds
from range(100000);
```

```sql
describe sightings;
```

```text
┌─────────────┬─────────────┬─────────┬─────────┬─────────┬─────────┐
│ column_name │ column_type │ null    │ key     │ default │ extra   │
│ varchar     │ varchar     │ varchar │ varchar │ varchar │ varchar │
├─────────────┼─────────────┼─────────┼─────────┼─────────┼─────────┤
│ id          │ BIGINT      │ YES     │ NULL    │ NULL    │ NULL    │
│ day         │ DATE        │ YES     │ NULL    │ NULL    │ NULL    │
│ species     │ VARCHAR     │ YES     │ NULL    │ NULL    │ NULL    │
│ birds       │ BIGINT      │ YES     │ NULL    │ NULL    │ NULL    │
└─────────────┴─────────────┴─────────┴─────────┴─────────┴─────────┘
4 rows
```

You can also name the columns yourself and add rows:

```sql
create table spots (name varchar not null, area decimal(8,2));
insert into spots values ('north pond', 12.5), ('reed bed', 3.75);
```

## Asking questions

```sql
select species, count(*) as sightings, sum(birds) as birds, median(birds) as typical
from sightings
group by species
order by sightings desc, species;
```

```text
┌────────────┬───────────┬────────┬─────────┐
│ species    │ sightings │ birds  │ typical │
│ varchar    │ bigint    │ bigint │ double  │
├────────────┼───────────┼────────┼─────────┤
│ teal       │     40000 │ 860000 │    21.5 │
│ mallard    │     20000 │ 370000 │    18.5 │
│ pintail    │     20000 │ 390000 │    19.5 │
│ ruddy duck │     20000 │ 430000 │    21.5 │
└────────────┴───────────┴────────┴─────────┘
4 rows
```

A few shortcuts save typing. `FROM` can come first, `GROUP BY ALL` groups by everything that is not an
aggregate, and an alias can be used in the rest of the query:

```sql
from sightings limit 3;
select year(day) as y, species, max(birds) as most from sightings where y = 2024 group by all order by species;
```

`QUALIFY` filters by a window function, here to find the three best days of each species:

```sql
select species, day, sum(birds) as total
from sightings
group by all
qualify row_number() over (partition by species order by total desc, day) <= 3
order by species, total desc, day;
```

And a moving average over seven days:

```sql
select day, sum(birds) as birds,
       avg(sum(birds)) over (order by day rows between 6 preceding and current row) as week
from sightings
group by day
order by day
limit 10;
```

A subquery can read the row it is in. This finds the days with more birds than usual for their month:

```sql
with days as (select day, sum(birds) as total from sightings group by all)
select day, total from days d
where total > 1.02 * (select avg(total) from days where date_trunc('month', day) = date_trunc('month', d.day))
order by all limit 5;
```

## Getting to know a table

`SUMMARIZE` shows the range, the spread and the missing values of every column. It works for files too, and its
result can be used like a table:

```sql
summarize sightings;
```

```sql
select column_name, min, max, null_percentage from (summarize sightings);
```

```text
┌─────────────┬────────────┬────────────┬─────────────────┐
│ column_name │ min        │ max        │ null_percentage │
│ varchar     │ varchar    │ varchar    │ decimal(9,2)    │
├─────────────┼────────────┼────────────┼─────────────────┤
│ id          │ 0          │ 99999      │            0.00 │
│ day         │ 2023-01-01 │ 2024-12-30 │            0.00 │
│ species     │ mallard    │ teal       │            0.00 │
│ birds       │ 1          │ 40         │            0.00 │
└─────────────┴────────────┴────────────┴─────────────────┘
4 rows
```

`* EXCLUDE` leaves columns out, and `COLUMNS(*)` does the same with many columns at once:

```sql
select * exclude (id) from sightings order by all limit 3;
select min(columns(* exclude (id, species))) from sightings;
```

## Totals and tables for reading

`ROLLUP` adds a total for each group, and one for everything. `PIVOT` turns values into columns:

```sql
select species, year(day) as year, sum(birds) as birds
from sightings
where species in ('teal', 'pintail')
group by rollup (species, year(day))
order by species nulls last, year nulls last;
```

```sql
pivot sightings on year(day) using sum(birds) group by species order by species;
```

```text
┌────────────┬────────┬────────┐
│ species    │ 2023   │ 2024   │
│ varchar    │ bigint │ bigint │
├────────────┼────────┼────────┤
│ mallard    │ 184661 │ 185339 │
│ pintail    │ 194692 │ 195308 │
│ ruddy duck │ 214674 │ 215326 │
│ teal       │ 429348 │ 430652 │
└────────────┴────────┴────────┘
4 rows
```

## Matching by the nearest time

An `ASOF` join finds, for each row, the last one before it. Here it is the water level that was measured
most recently:

```sql
create table levels (measured date, cm bigint);
insert into levels values ('2022-12-30', 80), ('2023-01-03', 95), ('2023-01-05', 90);
select id, day, measured, cm from sightings asof join levels on day >= measured order by id limit 5;
```

```text
┌────────┬────────────┬────────────┬────────┐
│ id     │ day        │ measured   │ cm     │
│ bigint │ date       │ date       │ bigint │
├────────┼────────────┼────────────┼────────┤
│      0 │ 2023-01-01 │ 2022-12-30 │     80 │
│      1 │ 2023-01-02 │ 2022-12-30 │     80 │
│      2 │ 2023-01-03 │ 2023-01-03 │     95 │
│      3 │ 2023-01-04 │ 2023-01-03 │     95 │
│      4 │ 2023-01-05 │ 2023-01-05 │     90 │
└────────┴────────────┴────────────┴────────┘
5 rows
```

## Lists in a column

A column can hold a list, such as all tags of a photo. `list()` makes one from many rows, and `unnest()` turns
one back into rows:

```sql
create table photos (id bigint, tags varchar[]);
insert into photos values (1, ['teal', 'pond']), (2, ['smew', 'pond', 'ice']), (3, []);
select tag, count(*) as photos, list(id order by id) as ids
from photos, unnest(tags) u(tag)
group by tag
order by photos desc, tag;
```

```text
┌─────────┬────────┬──────────┐
│ tag     │ photos │ ids      │
│ varchar │ bigint │ bigint[] │
├─────────┼────────┼──────────┤
│ pond    │      2 │ [1, 2]   │
│ ice     │      1 │ [2]      │
│ smew    │      1 │ [2]      │
│ teal    │      1 │ [1]      │
└─────────┴────────┴──────────┘
4 rows
```

Many questions need no rows at all. The functions on lists work in place, and a lambda changes each element:

```sql
select id, len(tags) as n, tags[1] as first, 'ice' in tags as cold, list_transform(tags, lambda t: upper(t)) as loud
from photos
where len(tags) > 0
order by id;
```

The [reference](SQL.md#lists) has all of them.

## Values that belong together

A struct keeps several values in one column, each with a name. That suits data that comes in groups, such as a
place with its two coordinates:

```sql
create table nests (id bigint, place struct(name varchar, lat double, lon double), eggs struct(day date, n int)[]);
insert into nests values
  (1, {'name': 'North pond', 'lat': 52.52, 'lon': 13.4}, [{'day': '2024-04-02', 'n': 1}, {'day': '2024-04-05', 'n': 4}]),
  (2, {'name': 'Reeds', 'lat': 52.5, 'lon': 13.38}, [{'day': '2024-04-03', 'n': 2}]);
select id, place.name, eggs[-1].n as eggs, eggs[1].day as first from nests where place.lat > 52 order by id;
```

```text
┌────────┬────────────┬────────┬────────────┐
│ id     │ name       │ eggs   │ first      │
│ bigint │ varchar    │ bigint │ date       │
├────────┼────────────┼────────┼────────────┤
│      1 │ North pond │      4 │ 2024-04-02 │
│      2 │ Reeds      │      2 │ 2024-04-03 │
└────────┴────────────┴────────┴────────────┘
2 rows
```

`unnest()` opens a list of structs. With `recursive := true` each field becomes a column:

```sql
select id, unnest(eggs, recursive := true) from nests;
```

```text
┌────────┬────────────┬────────┐
│ id     │ day        │ n      │
│ bigint │ date       │ bigint │
├────────┼────────────┼────────┤
│      1 │ 2024-04-02 │      1 │
│      1 │ 2024-04-05 │      4 │
│      2 │ 2024-04-03 │      2 │
└────────┴────────────┴────────┘
3 rows
```

To compare several columns at once, put them in brackets. This finds the last count of each nest:

```sql
with counts as (select id, unnest(eggs, recursive := true) from nests)
select * from counts where (id, day) in (select id, max(day) from counts group by id) order by id;
```

[More about structs](SQL.md#structs) is in the reference.

## Files

A file name in quotes stands for its contents. Nothing is imported:

```sql
copy sightings to 'sightings.parquet';
copy (select * from sightings where birds > 38) to 'large.csv';
```

```sql
select species, count(*) from 'sightings.parquet' group by species order by species;
select count(*), max(birds) from 'large.csv';
```

To keep the data, make a table of it, or add it to one that exists:

```sql
create table kept as from 'sightings.parquet';
copy kept from 'large.csv';
```

**Parquet** is the better choice for anything large. Only the columns and the parts that a query needs
are read.

**CSV** has no types, so BloodyDuck looks at the first 2,000 rows to find the separator, whether there is a
header, and the type of each column. When it guesses wrong, say it:

```sql
from read_csv('large.csv', header=true, delim=',') limit 2;
copy sightings to 'semi.csv' (header false, delimiter ';');
```

If a type is wrong, create the table with the types you want, and `COPY` into it.

## JSON

A JSON file is a table too. This writes one, with an object on each line:

```sql
copy (select 1 as nest, {'x': 3, 'y': 7} as place, ['teal', 'coot'] as seen
      union all select 2, {'x': 5, 'y': 1}, ['teal'] union all select 3, null, []) to 'nests.json';
```

Its fields are columns. Objects inside of objects are [structs](#values-that-belong-together), and arrays are
[lists](#lists-in-a-column):

```sql
select nest, place.x, len(seen) as kinds from 'nests.json' order by nest;
```

```text
┌────────┬────────┬────────┐
│ nest   │ x      │ kinds  │
│ bigint │ bigint │ bigint │
├────────┼────────┼────────┤
│      1 │      3 │      2 │
│      2 │      5 │      1 │
│      3 │   NULL │      0 │
└────────┴────────┴────────┘
3 rows
```

`describe` shows what BloodyDuck made of a file. When that is not what you want, name the fields and their types:

```sql
describe from 'nests.json';
from read_json('nests.json', columns={'nest': 'INT', 'place': 'JSON'}) order by nest;
```

Files of logs often have lines that are cut off or do not fit. `ignore_errors=true` leaves NULL there and goes on.

JSON can also be in a column, for instance out of a CSV file. `->>` takes a value out of it:

```sql
create table events (id int, body varchar);
insert into events values (1, '{"kind": "ringed", "bird": {"species": "teal", "ring": 4711}}'), (2, '{"kind": "lost"}');
select id, body->>'kind' as kind, body->>'$.bird.species' as species from events order by id;
```

```text
┌────────┬─────────┬─────────┐
│ id     │ kind    │ species │
│ bigint │ varchar │ varchar │
├────────┼─────────┼─────────┤
│      1 │ ringed  │ teal    │
│      2 │ lost    │ NULL    │
└────────┴─────────┴─────────┘
2 rows
```

The reference has more about [JSON in a column](SQL.md#json) and all options for [JSON files](SQL.md#reading-files).

## Many files as one table

`PARTITION_BY` writes a folder for each value of a column, or of several:

```sql
copy (select *, year(day) as year from sightings) to 'years' (format parquet, partition_by year);
from glob('years/**');
```

```text
┌────────────────────────────────┐
│ file                           │
│ varchar                        │
├────────────────────────────────┤
│ years/year=2023/data_0.parquet │
│ years/year=2024/data_0.parquet │
└────────────────────────────────┘
2 rows
```

A pattern, or a list of names, reads them all as one table:

```sql
select year, count(*), sum(birds) from 'years/*/*.parquet' group by year order by year;
```

```text
┌────────┬──────────────┬────────────┐
│ year   │ count_star() │ sum(birds) │
│ bigint │ bigint       │ bigint     │
├────────┼──────────────┼────────────┤
│   2023 │        50005 │    1023375 │
│   2024 │        49995 │    1026625 │
└────────┴──────────────┴────────────┘
2 rows
```

The column `year` comes from the names of the folders. A condition on it is cheap, because the other
files are not even opened:

```sql
select count(*) from 'years/*/*.parquet' where year = 2024;
```

| Pattern | Matches |
|---|---|
| `*` | Any part of a name: `years/*/data_0.parquet` |
| `**` | Any number of folders: `years/**/*.parquet` |
| `?` | One character |
| `[0-9]`, `[!0-9]` | One of these characters, or none of them |

`filename` says where a row came from:

```sql
select filename, max(birds) from 'years/*/*.parquet' group by filename order by filename;
```

Files with different columns are an error, so that a wrong file is noticed. Say `union_by_name=true`
when it is meant that way, and missing values are NULL:

```sql
copy (select 1 as id, 'coot' as species, 'reed bed' as spot) to 'coot.parquet';
select id, species, birds, spot from read_parquet(['coot.parquet', 'sightings.parquet'], union_by_name=true) order by id, species limit 3;
```

```text
┌────────┬─────────┬────────┬──────────┐
│ id     │ species │ birds  │ spot     │
│ bigint │ varchar │ bigint │ varchar  │
├────────┼─────────┼────────┼──────────┤
│      0 │ mallard │      1 │ NULL     │
│      1 │ coot    │   NULL │ reed bed │
│      1 │ pintail │     32 │ NULL     │
└────────┴─────────┴────────┴──────────┘
3 rows
```

When new data arrives, `append` puts it next to what is there. Without it, writing to a folder that is not
empty is an error:

```sql
copy (select 100000 as id, date '2025-01-01' as day, 'coot' as species, 3 as birds, 2025 as year) to 'years' (format parquet, partition_by year, append);
select max(year) from 'years/*/*.parquet';
```

The files can also be on a web server or in S3. This works like with a folder on your disk, and fetches only the columns and
row groups that the query needs:

```sql
select species, sum(birds) from 's3://my-birds/year=*/*.parquet' where year = 2024 group by all;
```

The [reference](SQL.md#files-from-the-web-and-from-s3) says how to give it the keys for S3.

CSV and JSON files work the same way. The reference lists all options for [reading](SQL.md#reading-files) and
[writing](SQL.md#writing-files).

## Views and changing tables

A view is a query with a name. It always shows the data of the moment:

```sql
create view ducks_by_day as select day, sum(birds) as birds from sightings where species <> 'teal' group by day;
select * from ducks_by_day order by birds desc, day limit 3;
```

Columns can be added, removed and renamed later. `RETURNING` shows the rows that a statement changed:

```sql
alter table spots add column hides bigint default 1;
update spots set hides = 2 where area > 5 returning name, hides;
create temp table todo as from spots;
```

A temporary table is gone when the program ends, and never gets into the file.

A calculation that you need again and again can have a name as well:

```sql
create or replace function in_dozens(n) as n // 12 || ' dozen and ' || n % 12;
select species, in_dozens(sum(birds)::bigint) as birds from sightings group by species order by species limit 2;
```

```text
┌─────────┬───────────────────┐
│ species │ birds             │
│ varchar │ varchar           │
├─────────┼───────────────────┤
│ mallard │ 30833 dozen and 4 │
│ pintail │ 32500 dozen and 0 │
└─────────┴───────────────────┘
2 rows
```

What SQL cannot do, a program can: an [extension](EXTENSIONS.md) adds functions and file formats written in Python, C or another language.

## Finding and replacing single rows

*Comes with the next release. 0.7 does not have it yet.*

A table knows nothing about its rows unless you say so. With a primary key it refuses a row that is there already, and finds one row
among many at once:

```sql
create table ringed (ring varchar primary key, species varchar, weight int);
insert into ringed values ('NL-1', 'teal', 310), ('NL-2', 'mallard', 1100);
select species from ringed where ring = 'NL-2';
```

When new data comes in, some of it is usually about rows you have. `ON CONFLICT` changes those and adds the others:

```sql
insert into ringed values ('NL-2', 'mallard', 1150), ('NL-3', 'pintail', 800)
on conflict do update set weight = excluded.weight;
from ringed order by ring;
```

```text
┌─────────┬─────────┬────────┐
│ ring    │ species │ weight │
│ varchar │ varchar │ bigint │
├─────────┼─────────┼────────┤
│ NL-1    │ teal    │    310 │
│ NL-2    │ mallard │   1150 │
│ NL-3    │ pintail │    800 │
└─────────┴─────────┴────────┘
3 rows
```

`create index` helps to find rows by other columns. Totals over much of a table do not need one.
The [reference](SQL.md#keys-and-indexes) has the rest, and `MERGE`.

## Keeping mistakes out

*Comes with the next release. 0.7 does not have it yet.*

A table can also number its rows, and refuse values that cannot be right:

```sql
create table catches (
  id serial primary key,
  ring varchar references ringed (ring) on delete cascade,
  wing int check (wing between 50 and 700)
);
insert into catches (ring, wing) values ('NL-1', 187), ('NL-3', 262), ('NL-1', 189);
from catches;
```

```text
┌────────┬─────────┬────────┐
│ id     │ ring    │ wing   │
│ bigint │ varchar │ bigint │
├────────┼─────────┼────────┤
│      1 │ NL-1    │    187 │
│      2 │ NL-3    │    262 │
│      3 │ NL-1    │    189 │
└────────┴─────────┴────────┘
3 rows
```

A wing of 1870 mm, or a ring that is not in `ringed`, gives an error and changes nothing. With `on delete cascade`, a bird that goes takes its
catches along; without it, a bird with catches cannot go. The [reference](SQL.md#rules-and-numbers) has the rest.

## Changing data safely

`INSERT`, `UPDATE` and `DELETE` are saved when the statement ends. To change several things together,
or to try something out, use a transaction:

```sql
begin;
delete from sightings where species = 'teal';
select count(*) from sightings;
rollback;
select count(*) from sightings;
```

After `rollback` everything is as before. `commit` keeps the changes, all of them or, if the machine
loses power, none.

To take back only the last part, set a savepoint before it:

```sql
begin;
insert into sightings(species) values ('teal');
savepoint before_cleaning;
delete from sightings;
rollback to before_cleaning;
rollback;
```

Deleted and replaced data leaves gaps in the file. They are closed by themselves in larger files, or
when you ask:

```sql
checkpoint;
```

## Several databases at once

*Comes with the next release. 0.7 does not have it yet.*

A season can have a file of its own. `attach` opens it next to the one you have, and its name goes in front of its tables:

```sql
attach 'season_2023.bdb' as last;
create or replace table last.sightings as select * from sightings where day < date '2024-01-01';
select count(*) as all_of_them, (select count(*) from last.sightings) as in_2023 from sightings;
detach last;
```

Within a file, a schema keeps tables together, such as those that came in from somewhere and are not clean yet:

```sql
create schema if not exists raw;
create or replace table raw.sightings as select 'Teal' as species, '4' as birds;
select lower(species) as species, birds::int as birds from raw.sightings;
```

The reference has more about [schemas](SQL.md#schemas) and [several files](SQL.md#several-database-files).

## Data larger than memory

The tables of a database can be much larger than memory, because only the parts a query needs are loaded.
Sorts, joins, groups and windows also work when their own data does not fit. They then use a temporary
file next to the database. By default a query aims to stay below 60% of the machine's memory:

```sql
set memory_limit = '2GB';
set temp_directory = '.';
```

The limit is a target, not a wall. Files can be larger than memory too, on the way in and on the way
out, because an import and an export work on a part at a time. The shell prints a large result the
same way.

Three things to know:

- Rows go to the database file while they are imported, but they count only once the statement ends. If
  it fails, the file is as before.
- An `UPDATE` writes the changed parts of the table anew before it gives the old ones back, so it needs
  free space on the disk.
- Temporary tables, and everything in a shell started without a file name, stay in memory.

## Why is it slow?

`EXPLAIN` shows what a query will do, from the bottom up:

```sql
explain select species, sum(birds) from 'years/*/*.parquet' where year = 2024 group by species;
```

```text
┌───────────────────────────────────────────────────────────────────────────────────┐
│ plan                                                                              │
│ varchar                                                                           │
├───────────────────────────────────────────────────────────────────────────────────┤
│ PROJECT species, sum(birds)  (~4 rows)                                            │
│   AGGREGATE 1 functions BY species  (~4 rows)                                     │
│     FILTER (year = 2024)  (~49995 rows)                                           │
│       SCAN years/*/*.parquet (1 of 3 files) [species, birds, year]  (~49995 rows) │
└───────────────────────────────────────────────────────────────────────────────────┘
4 rows
```

- **SCAN** lists the columns that are read. Fewer is faster, so avoid `select *` on wide tables.
- **"1 of 3 files"** means the others were ruled out by their folders.
- **FILTER** right above a scan can skip whole groups of 122,880 rows by their smallest and largest value.
  That works best on columns the data is more or less sorted by, such as a date.
- **An index** finds a few rows wherever they are. The line then ends with `BY INDEX` and its name.
- **A table beats a file** that is read many times. From Parquet, TPC-H takes about twice as long as from
  a database.

`EXPLAIN ANALYZE` runs the query, and shows how long each step took and how many rows came out of it.

## Using it from a script

```bash
bloodyduck birds.bdb -readonly -csv -c "select species, count(*) as n from sightings group by species order by species"
bloodyduck birds.bdb -readonly -json -c "select max(day) as last from sightings"
```

The program ends with a status other than 0 when a statement fails, and writes the message to standard
error. `-c` can be given more than once.

Programs in [Python](PYTHON.md) and [C](C.md) can also have the database inside of them, with no second process.
Those on other computers, `psql`, and tools that draw charts can use a [server](SERVER.md): `bloodyduck serve birds.bdb`.
