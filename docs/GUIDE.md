# Guide

This walks through BloodyDuck from the first table to a folder full of files. Every example works in
the order it is written. For the details of the language, see the [SQL reference](SQL.md).

- [Running SQL](#running-sql)
- [The shell](#the-shell)
- [Making a table](#making-a-table)
- [Asking questions](#asking-questions)
- [Files](#files)
- [Many files as one table](#many-files-as-one-table)
- [Changing data safely](#changing-data-safely)
- [Data larger than memory](#data-larger-than-memory)
- [Why is it slow?](#why-is-it-slow)
- [Using it from a script](#using-it-from-a-script)

## Running SQL

The examples start the program as `bin/bloodyduck`, which is where a build puts it. If you installed it,
type `bloodyduck`.

There are three ways:

```bash
bin/bloodyduck birds.bdb -c "select 40 + 2 as answer"
echo "select 40 + 2 as answer" | bin/bloodyduck birds.bdb
```

or `bin/bloodyduck birds.bdb` for the shell. The file is created when there is something to save. Without a
file name the database lives in memory and is gone afterwards.

One process can write to a database file. With `-readonly`, several can read it at the same time.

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
┌─────────────┬─────────────┬─────────┐
│ column_name │ column_type │ null    │
│ varchar     │ varchar     │ varchar │
├─────────────┼─────────────┼─────────┤
│ id          │ BIGINT      │ YES     │
│ day         │ DATE        │ YES     │
│ species     │ VARCHAR     │ YES     │
│ birds       │ BIGINT      │ YES     │
└─────────────┴─────────────┴─────────┘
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

CSV files work the same way. The reference lists all options for [reading](SQL.md#reading-files) and
[writing](SQL.md#writing-files).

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

Deleted and replaced data leaves gaps in the file. They are closed by themselves in larger files, or
when you ask:

```sql
checkpoint;
```

## Data larger than memory

The tables of a database can be much larger than memory, because only the parts a query needs are loaded.
Sorts, joins, groups and windows also work when their own data does not fit. They then use a temporary
file next to the database. By default a query aims to stay below 60% of the machine's memory:

```sql
set memory_limit = '2GB';
set temp_directory = '.';
```

The limit is a target, not a wall. A single import, and a result that is written to a file, still have
to fit in memory.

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
- **A table beats a file** that is read many times. From Parquet, TPC-H takes about twice as long as from
  a database.

## Using it from a script

```bash
bin/bloodyduck birds.bdb -readonly -csv -c "select species, count(*) as n from sightings group by species order by species"
bin/bloodyduck birds.bdb -readonly -json -c "select max(day) as last from sightings"
```

The program ends with a status other than 0 when a statement fails, and writes the message to standard
error. `-c` can be given more than once.
