# BloodyDuck design

BloodyDuck is an embedded analytical SQL database in the style of DuckDB, written in Blood.
It runs in one process, stores tables by column, and executes queries in small vectors on
every core. This document explains how it works inside. To use it, read the [guide](GUIDE.md) and the
[SQL reference](SQL.md), which also lists [what is missing](SQL.md#not-supported).

- [Layers](#layers) · [Where things are](#where-things-are)
- [Storage](#storage) · [Transactions](#transactions) · [Larger than memory](#larger-than-memory)
- [Subqueries](#subqueries) · [Recursion and ASOF joins](#recursion-and-asof-joins) · [Regular expressions](#regular-expressions) · [Views and defaults](#views-and-defaults)
- [Parquet](#parquet) · [Many files as one table](#many-files-as-one-table) · [Files from the web](#files-from-the-web)
- [Shell](#shell) · [The library](#the-library) · [How it is tested](#how-it-is-tested) · [Known weak spots](#known-weak-spots)
- [Measurements that started it](#measurements-that-started-it)

## Layers

```text
SQL text -> lexer -> parser -> binder -> optimizer -> pipelines -> result
                                 |                        |
                              catalog  <-------------  storage
```

- **Types:** BOOLEAN, BIGINT, DOUBLE, VARCHAR, BLOB, DECIMAL, DATE, TIME, TIMESTAMP with and without time zone, INTERVAL, lists, structs, maps and JSON.
  Smaller integer names map to BIGINT.
- **TIMESTAMP WITH TIME ZONE** is a 64-bit integer, microseconds in UTC, so filters, joins and skipping are those of a TIMESTAMP. The zone
  of the session is part of the type while a statement runs, as a few bytes with its rules, so whoever writes, reads or cuts a value has them. Two such types are the same type whatever their zones, and
  a table keeps none. The rules come from the files of the operating system. The browser build gets those of the browser's zone.
- **INTERVAL** is a text of 18 bytes in a column: its length in microseconds, with 30 days to a month, and then months, days and microseconds. Its first bytes sort, compare and group it
  with the code for text.
- **MAP** is a list of structs with `key` and `value` under another name, and **BLOB** a text that need not be UTF-8.
- **DECIMAL(w,s)** is a 64-bit integer times 10^s, so it uses the integer code for filters,
  joins, grouping, sorting and min/max skipping. Types, rounding and overflow follow DuckDB:
  numbers written with a point are DECIMAL, `/` gives DOUBLE, products add their scales, and sums
  widen to 38 digits. A constant in a comparison is rewritten to the column's scale when that is
  exact, so row groups can still be skipped.
- **DECIMAL with more than 18 digits** may need 128 bits. A vector of such a column still holds 64-bit integers as long as
  all its values fit, and has 128 bits for each only when one does not. Most columns declared `DECIMAL(38,2)`, and
  most sums, therefore go through the fast code. These columns have no min/max.
- **Columns:** one flat struct holding typed vectors plus a validity vector that is empty when
  nothing is null. Tables are split into row groups of 122,880 rows with min/max per column.
- **Expressions:** a tree evaluated one vector (2,048 rows) at a time. Column references borrow
  the stored data and copy nothing.
- **Pipelines:** workers take row groups from a shared counter and push vectors through filters,
  projections and join probes into a sink. Aggregation, join build and sort end a pipeline. The last
  row groups of an aggregation are handed out in parts of 32,768 rows, so that all workers finish at
  about the same time.
- **Arithmetic** on integers and DECIMALs is checked for overflow. The min/max of a row group often
  shows that a whole expression cannot overflow, and then its loops leave the checks out.
- **Filters** copy the rows that pass. When only few are dropped, the stretches between them are
  copied as a whole.
- **Aggregation:** each worker has its own table.
  - A table has at most about 32,768 groups, so that it fits in the cache of one core. When it is full,
    its groups are ordered by the first 8 bits of their hash and put aside, and a new table is
    started. At the end those 256 partitions are merged in parallel, each from its places in all
    tables, which are read from front to back. With millions of groups this takes about a third of the
    time of one large table for each worker.
  - Rows find their groups by a tag in the table, one vector at a time. Then the keys are compared one
    column at a time.
  - Aggregates that keep text, lists or whole rows do not put tables aside. Their groups are split by
    hash into 64 partitions at the end.
  - An expression that contains another one, as `a * b * c` contains `a * b`, uses its result.
  - `sum(x)` and `avg(x)` share one state.
  - With 16 groups or fewer, the rows of a vector are ordered by group first, and each group is
    summed up in four running totals that take turns, because adding to a single total has to wait
    for the addition before it.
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
  - `IN (SELECT ...)` and `EXISTS` only drop rows. They are checked at the table that they are
    about, before it is joined to others, unless those joins leave far fewer rows than it has.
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
  [subqueries](#subqueries) turned into joins. A common table expression read more than once runs once, which
  is also needed for correctness: two runs can add floating-point numbers in different orders.

## Where things are

| Files in `src/` | What they do |
|---|---|
| `lexer` `parser` `ast` | Text to syntax tree |
| `binder` `funcs` `plan` | Names, types and functions; the plan and its optimizer |
| `subquery` `recursive` `asof` `pivot` | Subqueries, recursive queries, ASOF joins, PIVOT and UNPIVOT |
| `types` `exec` `eval` `kernels` | Columns, pipelines, expressions, and the loops over vectors |
| `agg` `stats` `lists` `sort` `window` `window_lists` | The operators that need all of their input |
| `spill` `large` | The temporary file, and what to do when an operator does not fit |
| `text_funcs` `date_funcs` `math_funcs` `dates` `decimal` | Functions and number formats |
| `catalog` `store` `pack` `codec` `words` `txn` | Tables, the database file, its encodings, transactions |
| `nested` `list_funcs` `structs` | [Lists and structs](#lists-and-structs) and their functions |
| `regex` `pattern` `automaton` `unicode` | [Regular expressions](#regular-expressions) |
| `load` | Rows on their way into a table, and out of memory |
| `parquet` `parquet_nested` `csv` `texts` `files` | Reading other files, one or many |
| `json` `json_files` `json_funcs` | [JSON](#json): values, files and functions |
| `far` `remote` `s3` | [Files from the web](#files-from-the-web): what to fetch, how, and with which keys |
| `export` `parquet_write` `partition` | Writing files, and folders of them |
| `session` `changes` `views` | Statements, ALTER and RETURNING, views and temporary tables |
| `keys` `merge` | [Indexes and keys](#indexes-and-keys); ON CONFLICT and MERGE |
| `rules` `refs` `sequences` | [Rules](#rules): CHECK, foreign keys, and sequences with SERIAL and IDENTITY |
| `names` `schemas` `attach` | [Schemas and databases](#schemas-and-databases): what a name means, and several files at once |
| `looking` `trace` | SUMMARIZE, DESCRIBE and information_schema; EXPLAIN ANALYZE |
| `recipes` `extend` `crew` | [Functions of your own](#functions-of-your-own): written in SQL, those of extensions, and the programs that these are |
| `main` `shell` `editor` `render` `web` | The program, the shell, results, the browser |
| `library` `arrow` `given` | [The library](#the-library), results as Arrow arrays, and tables that come in as such |
| `share` | Several programs on one file: the lock, and finding what others have saved |
| `server` `talk` `wire` | [The server](#the-server): connections, what a client wants, and the bytes in between |
| `dialect` `asking` `pgtypes` `pgcatalog` `login` | What PostgreSQL has and we do not: settings, types of parameters, its types and catalog, passwords |
| `host` | What the program and the library need from the machine: memory, the clock, saving |

`lib/` has the C side of the library, `python/` the package on top of it, and `extensions/` what helps to write extensions.

## Storage

A database is one file, at format version `BDUCK002`, or `BDUCK003` if it has views or defaults, `BDUCK004` with
lists, `BDUCK005` with structs, `BDUCK006` with JSON, `BDUCK007` with DECIMALs of more than 18 digits, `BDUCK008` with a BLOB, TIME,
INTERVAL, MAP or TIMESTAMP WITH TIME ZONE, `BDUCK009` with an index, `BDUCK00A`
with a check, a foreign key or a sequence, and `BDUCK00B` with something in a schema other than `main`. An older program that wrote to such a file would not keep to its rules, so it must not open it:

```text
header slot 0 | header slot 1 | column blocks ... | catalog | more blocks ... | catalog
```

- **Saving** appends new blocks, then a new catalog, syncs, and only then writes the older of the
  two header slots and syncs again. A header is valid only if its checksum matches, so an
  interrupted save leaves the previous version in place.
- **A failed save** is forgotten: the next one writes all its blocks again, because a disk that
  reports an error may have dropped them. It also never reuses the space of a catalog that a header
  on disk might already point at.
- **The first save** and **compaction** write a temporary file and rename it when it is complete.
  Compaction runs on `CHECKPOINT`, and by itself once a file over 32 MB is more than half
  unused.
- **Blocks:** one column of one row group each, encoded in whichever way is smallest unless that
  would cost speed for little. Nothing needs a general-purpose compressor.
  - **Whole numbers**, which are also what dates, decimals, dictionary codes and text lengths come
    down to, lose what they have in common: their minimum and their greatest common divisor. Then
    every 1,024 values pick one of three shapes: plain values, differences from the value before,
    or runs, each at the exact number of bits its values need. Runs are used only when they are 8
    long on average, because short ones decode slowly. Values up to 32 bits wide are laid out in
    lanes, so that one instruction unpacks several. DECIMALs with 128 bits are two such series, the upper
    halves and the lower ones.
  - **Doubles** are stored as whole numbers over a power of ten when that gives back the same
    bits, with a list of the exceptions, and otherwise as their bits.
  - **Text** uses a dictionary of whole texts when that is smaller. What is left, long and mostly
    unique, is written as codes for up to 4,096 words of 1 to 16 bytes, learned from a sample of
    the block. That takes a quarter of the space of `l_comment` and decodes by copying 16 bytes
    per word. Text that would not shrink by a quarter stays as it is.
  - **Nulls** repeat the value before them, so they cost next to nothing.
- **Reading** maps the file into memory and decodes the columns a query needs, into the memory of
  the row group before. Numbers and dictionary codes are decoded 8,192 rows at a time, so that they are
  still in the cache when they are used. A table with few row groups has its columns decoded in parallel. Each
  block's checksum is verified the first time a session reads it, and decoding checks its input
  too, so even a block with a matching checksum cannot lead it outside its memory.
- **Files of format `BDUCK001`** open as before, and reading leaves them alone. The first save
  rewrites the whole file, through a temporary one like compaction, because blocks of both formats
  behind an old header would be misread by an older program. Older programs refuse the new format,
  and this one refuses later formats by name. A file is only marked `BDUCK003` while it has a view or a default,
  so version 0.1 can open all others, and `BDUCK004` while a table has a list, which versions up to 0.3 refuse,
  `BDUCK005` while one has a struct, which 0.4 refuses as well, and `BDUCK006` while one has a column of JSON, which 0.5 refuses.
  `BDUCK007` is for a table with a DECIMAL of more than 18 digits, of which 0.6 would read half, and `BDUCK008` for the types that 0.6 does not know.
- **Locking:** whoever writes holds a lock on the file until the change is saved. Reading needs none. See [Several programs](#several-programs).

The browser build uses the same format in memory, so a database made there opens in the shell.

## Larger than memory

A query may use 60% of the machine's memory, or what `SET memory_limit = '4GB'` or `-memory 4GB`
says. The limit is a target, not a wall: a few chunks per worker and the program itself come on top,
which shows when the limit is small. What does not fit goes to one temporary file.

- **Budgets go down the plan.** An operator gets some room and may leave a quarter of it filled with
  its result. Workers count the bytes they produce, and past the budget each writes its finished
  chunks to the file itself. Until then nothing is different, so a query that fits pays only for
  the counting.
- **Scatter, then do the usual.** If the input of a sort, join, aggregate or window went to the file, its
  rows are scattered into bins that do fit, and the ordinary operator runs on each bin as a small
  plan of its own. Bins are key ranges for a sort, cut at places found in a sample, and hashes of
  the keys otherwise. A bin that is still too large is scattered again by another hash.
- **Ties.** Rows get a column with their place in the input where that matters, so a sort keeps the
  order of ties and `first()` finds the same row as in memory. Other than that, rows without an ORDER BY can
  come out in another order.
- **Groups** start in hash tables as usual. When those outgrow their budget they are dropped, and
  the input is read again and scattered.
- **DISTINCT inside aggregates** is turned into two steps when all aggregates are over the same
  expression: group by the different values, then aggregate those. It splits well, and it is also
  usually 2 to 10 times as fast in memory.
- **One key with too many rows** cannot be split by a hash. After three rounds, or at once when most
  rows are in one bin, a join takes the hashed side piece by piece. That works for joins where a
  left row need not know about all its partners. The others then use the memory they need.
- **The file** sits next to the database, or in the system's folder for temporary files, or in
  `temp_directory`. It loses its name as soon as it is open, so a crash leaves nothing behind.
  Freed parts are used again. Numbers are packed as in the database file; text is stored plainly, because
  packing it took longer than writing it.

**In and out.** A plan can hand over its result in rounds. The workers stop when they hold about a gigabyte, or
less with a low limit, the rows go where they should, and the workers carry on where they stopped.

- **Into a table** (`load.blood`), each round becomes row groups. A worker encodes a block and writes it to the
  database file at once, after the last thing that a header points at. The rows of a statement count when its
  catalog is written, so an import that fails or loses power leaves only unused space behind, and that is cut off.
  The same holds for the groups an `UPDATE` rewrites.
- **Into a file** (`export.blood`), each round is written to a temporary file next to the target, which is renamed
  at the end. A target that cannot be renamed, such as a pipe, is written directly.
- **Onto the screen**, rows are printed as they come. A table shows its first and last rows, and nothing else is kept.
- **From CSV** (`texts.blood`), the file is mapped and cut into pieces of whole lines. Whether a line break ends a
  line depends on all quotes before it, so the workers count the quotes of their pieces first. The cuts follow from
  the counts and are then checked. A file with stray quotes fails the check and is cut from the start by one
  thread. Pieces are parsed when a query gets to them, and only in the columns it needs.

Six million rows of `lineitem` as CSV, 775 MB, take 0.86 s to import, and 1.59 s with a limit of 200 MB, where the
program never uses more than 209 MB. DuckDB takes 2.85 s and 1.5 GB without a limit.

## Subqueries

A subquery is planned like any query. Where it reads a column of the query around it, the plan keeps a reference to that
column, and the subquery waits until the tables it reads are joined. Then it becomes a join, in one of two ways:

- **Unlink.** Conditions that link it to the outside, such as `b.k = a.k`, move up through the plan and become the
  condition of the join. An aggregate on the way is grouped by `b.k` as well. This is the fast way and takes most of
  them.
- **Widen.** If a link cannot move up, for instance because it is an inequality below an aggregate, the subquery is worked out
  for all different outer values at once. Those values are joined in at the bottom, become extra group keys and window
  partitions on the way up, and link the result to the outer rows. `LIMIT` becomes a `row_number()` for each value.

What is left is the kind of join. `EXISTS` and `IN` in a `WHERE` are a semi join. Inside an `OR` or `CASE` they become a value,
with NULL where SQL wants it. `ANY` and `ALL` compare with a minimum or maximum and two counts. A scalar subquery is a
left join, and `count(*)` over no rows gives 0. `LATERAL` is the same with more columns. A subquery that reads nothing
from outside runs once, before the rest.

## Recursion and ASOF joins

**A recursive query** runs its first half, then the second half on the rows that were new in the last round, until
there are none. With `UNION`, a hash table of all rows seen says what is new. The second half is planned
again in every round, so the join order fits the number of new rows. 100,000 rounds of one row take 0.27 s.

**An ASOF join** sorts the right side by the equal columns and then by the one to compare. A hash table, the one
that aggregation uses, says where the rows with the same equal columns are, and each left row finds the nearest of
them by binary search. Other conditions move it on from there. The left side is worked through in parallel. Five million rows against three million take 0.22 s.

## Regular expressions

Blood's library has none, so this is an engine of our own. It understands the syntax of RE2, as DuckDB does, and gives
the same matches.

- **A pattern becomes a program over bytes** (`pattern.blood`, `automaton.blood`). A character class turns into the byte
  ranges of its UTF-8 form, put together so that each byte leaves one way to go on.
- **The program runs as an automaton.** A set of places in the program is a state, and a table says which state follows on
  which byte. So a search is one lookup per byte, whatever the pattern is. Most tables are small and are finished when the
  query is prepared, so all workers share them. The others are filled in while searching, by each worker for itself, and
  start over when they reach a million entries.
- **Order decides.** `a|ab` takes `a`, as the first alternative that fits. A state therefore keeps its places in their
  order, and stops at the first that is a match.
- **`$` and `\b`** depend on the next byte. A state with such a check is worked out again, from the places that led to it,
  once that byte is known.
- **Where a match starts** comes from a second automaton, which reads backwards from its end. Only if a group is asked for,
  a third pass tries the ways through this one match. It notes what it has tried, so it cannot take long either.
- **Shortcuts:** a pattern that starts with fixed letters looks for those first, and texts in a dictionary are looked at
  once each.
- **Unicode:** the tables for `\p{...}` and for ignoring case come from asking DuckDB about every character.

On the 6 million comments of `lineitem`, `regexp_matches` takes 14 to 41 ms where DuckDB takes 34 to 87 ms, and removing
all vowels with `regexp_replace` 208 ms against 656 ms.

## Views and defaults

A view is kept as its text and planned again each time, so it follows changes to its tables. Defaults are text as well.
`ALTER TABLE` renames and drops columns in place. A new column or another type rewrites the table, like an `UPDATE`.
`ROLLBACK` undoes all of it. Temporary tables and views are ordinary ones that a save leaves out.

`PIVOT` runs a small query for the values first, and is then a `GROUP BY` with one filtered aggregate for each. `ROLLUP`
and its kin run one aggregate for each set of columns. If the input is more than a table with a filter, such as a join,
it is worked out once and kept for all of them. `corr`, `regr_*`, `skewness` and others
are formulas over simpler aggregates, which share their sums.

## Functions of your own

**In SQL.** A function is kept as its text, like a view. Before a statement is planned, each call is replaced by the body. The parameters
become holes, and what fills them is bound first and apart, with the names that the caller knows. The body is bound with none of these names. So no
column can be mistaken for another, and an argument that is a subquery or `random()` is worked out once.

**Extensions** are programs, not libraries that are loaded into this one. A crash there is an error message here, any language will do, and nothing
depends on the memory layout of this version. What it costs is a copy of each column through a pipe, about 20 ns for a call.

An expression cannot wait for another program, nor fail halfway through a vector. So once the plan is made, every call moves out into a step of its own below
the one that uses it, `CALL` in `EXPLAIN`, which adds a column. Calls inside of arguments go into a step further down. One in a branch of `CASE` takes the conditions before it along, and is only made for rows in which these hold.
Conditions with calls run after all others. Equal calls share a column, unless they are volatile.

`crew.blood` keeps the programs. A worker takes one that has nothing to do, or starts another, and gives it back after the answer. While it waits, it looks for Ctrl-C and the
end of the client. A program that fails to answer as it should is stopped and never used again. Those that wait end when their input does, which happens
whatever way this program ends. All that comes from one is checked: lengths, types, order of offsets, UTF-8.

A function in `FROM` is opened while the statement is planned, as its columns have to be known, and read when it runs. Its rows go where those of any operator go that has to be read to its end, to memory or the temporary file.

## Transactions

`BEGIN`, `COMMIT` and `ROLLBACK` group statements, including `CREATE` and `DROP`. Outside of them,
every statement stands alone. The code is in `src/txn.blood`.

- **Changes happen in place**, and each one notes how to undo it: the number of row groups before
  an insert, or the old table for an `UPDATE`, `DELETE`, `DROP` or `CREATE OR REPLACE`. `ROLLBACK`
  goes through the notes from the last to the first. At most two old versions of a table are kept,
  however many statements change it, unless a `DROP` comes between them.
- **A savepoint** is a name for a place in the notes, and `ROLLBACK TO` goes through them back to there. After a savepoint
  changes are noted again, even of a table that was noted before. `RELEASE` forgets the notes that only the savepoint needed, so
  a program that puts every row in a transaction of its own within another does not collect old versions.
- **Isolation:** a transaction reads one version of the file from its first statement on, see below.
- **`COMMIT`** is one save, so a crash leaves all of the transaction or none of it. If the save
  fails, the transaction is rolled back in memory too. The exception is a disk error in the very
  last step, the sync of the header: then nobody can know which version the next start will find.
- **Errors** work as in DuckDB. A statement that fails leaves nothing to do but to end the
  transaction or to go back to a savepoint. Without a savepoint `COMMIT` rolls back as well. A syntax error does no harm. `CHECKPOINT` is
  refused after a change. A transaction still open when the program ends is rolled back.
- **A statement by itself** is a small transaction in the interactive shell and in the library, so a failed save takes it back. A script saves once, at its end.

## Files from the web

`FROM 'https://…'` and `s3://` go through the same readers as files on the disk. A file from the web is a temporary file
without a name that has the size of the real one and is empty at first. What a query needs is written into it at the place
where it belongs, and the readers take it from there.

- **curl does the talking.** Every macOS and almost every Linux has it. It brings TLS that people have looked at closely, the
  certificates and the proxies of the system. Blood has TLS of its own, but its authors say that nobody has checked it yet.
  Each worker starts one curl, gives it a list of requests on its standard input, where other programs cannot see them, and
  reads the answers from its standard output. All requests of one curl go over the same connection.
  So there are as many connections as the computer has cores, and with one core one request is made after the other.
- **Parquet:** the last 64 KB of a file come first. They say how large the file is, and nearly always hold all of the
  footer. The scan then fetches the columns that the query reads, only of row groups that statistics and join keys do not rule out.
  Neighbouring pieces with less than 64 KB between them are one request.
- **Order:** a worker that gets to a row group which is not there yet fetches it together with some that follow. One that
  finds that somebody else is fetching its row group fetches later ones in the meantime. With few row groups they are cut
  into pieces, and all workers fetch those before the scan starts. With `LIMIT`, nothing is fetched ahead.
- **CSV and JSON** need the whole file. It comes in pieces of 8 MB on several connections, if the server can do that.
- **A server without ranges** sends the whole file, and that is then used. A file that changes while a query reads it has
  another `ETag`, and the query fails instead of mixing the two.
  An answer that does not say how long it is counts as whole only if curl ended without an error.
- **S3:** requests are signed with version 4 of Amazon's signatures (`s3.blood`). Patterns such as `s3://bucket/year=*/*.parquet`
  list the bucket from the part before the first `*` on. A bucket in another region says which one it is, and the request is
  made again there. A secret without a server of its own uses the one that the settings name, so that no key goes to another one.
- **Secrets** live in memory, and never in the database file, the history of the shell, an error message or the arguments of a program.
- **Trying again:** connections that break, and the answers 429, 500, 502, 503 and 504, are tried four times with longer and
  longer breaks. Ctrl-C and `statement_timeout` work while waiting.
- **Between statements** nothing is kept, so the next one sees the file as it is then.
- **Not through a map:** on macOS a file that is mapped into memory goes on showing what it had when it was mapped. The footer is
  mapped after it has come, and columns are read from the temporary file instead.

## Indexes and keys

An index is a hidden table with two columns: a 64-bit code for the key, and the number of the row. The code is in `src/keys.blood`.

- **Codes, not keys.** A single whole number or date is its own code. Everything else is hashed. Whoever finds a row by its code compares the key with the row itself.
- **Runs.** What a statement adds is sorted by code and becomes a run of row groups. A lookup skips row groups by the smallest and largest code, as any scan does,
  and searches the rest by halves. When the later runs together are as large as the one before them, they are merged, in parts that run side by side. So there are few runs, and each entry is
  written a few times only. As the hidden table is a table like others, its blocks are packed, saved, checked and undone like theirs.
- **Row numbers** stay true. Each row group has a number that is never given again, and the number of a row is that of its group and its place in there.
  An `UPDATE` leaves both alone, and enters only the rows whose key it changes. A group that loses rows gets a new number, and its rows are entered again. Entries that are not true any more are passed over,
  and dropped when their run is merged.
- **Refusing duplicates.** The new codes are sorted and compared with each other and with the index before anything is changed.
- **Finding rows.** A filter right above a scan that compares all columns of an index with constants uses it. So does the scan on the larger side of a join, once the
  other side is known and has at most 10,000 keys. If too many rows match, the scan goes on as if there were no index.
- **`ON CONFLICT` and `MERGE`** first find the row of the table for each new row, then work out all that changes, and only then change it.

`check_indexes()` compares every index with its table and counts the mistakes. The tests call it after everything they do.

## Rules

Every change of a table goes through an `Edit`, which notes the rows that are new or have another value in some column. That is all that the rules need.

- **`CHECK`** is kept as it was written, and worked out for the noted rows that have another value in one of its columns. It is the same code as that of a filter.
- **Foreign keys.** New keys are looked up in the index of the other table, all at once. For the other direction the `Edit` notes the keys that rows
  had before, and a join finds who refers to them. What `ON DELETE` and `ON UPDATE` do is another `Edit`, whose changes wait in a queue until nothing follows from them any more.
  A key that is missing is only a doubt until the end, as a later change may bring it back or remove the row that needs it.
- **All or nothing.** As several tables can change, such a statement runs in a transaction of its own if there is none.
- **Sequences** are kept among the tables. While a statement runs they are lent to a service that its steps share, and the new numbers come back
  even if it fails. `ROLLBACK` does not touch them. Programs that share a file draw numbers while they hold the lock for writing, so no number comes twice.
- **SERIAL and IDENTITY** are a sequence that belongs to the column, and a `DEFAULT` that asks it.

## Schemas and databases

- **One key for everything.** Each table, view, index, sequence and function has a key with its database, its schema and its name, and only keys are compared. What a
  statement says is turned into a key in one place, `names.blood`, which depends on what is in use and, for names inside of a view or a rule, on where that is. The file
  says nothing about its own name, so it can be renamed and attached under any.
- **One file is in front.** Each open file has its own map, lock, version and list of verified blocks, and everything that writes works on the one in front. Before
  a statement that changes something, its file is brought there. Scans ask for the bytes of the file that their table is in, so a query can read all of them.
- **One file for each transaction.** Saving is atomic for one file, because it ends with one header. Two headers cannot be written at the same moment, and a journal for both
  would have to live in one of them, where the other is not found without it. So a transaction that has changed one file is refused a second, as in DuckDB. A script, which
  saves at its end, also saves before it turns to another file.
- **Other programs** are looked at for every file before each statement, and a transaction keeps the version that it has of each. It takes the lock of a file only when it changes it, so
  never two, and two programs cannot wait for each other.

## Several programs

Any number of programs can have a database file open, and the file itself is all they share. The code is in `src/share.blood`.

- **Reading** takes no lock. A save only adds to the file, and then points a header at the new catalog, so what an earlier version
  points at stays where it is. Before each statement a program reads the two headers, which takes some microseconds, and loads the
  catalog if there is a newer one. What it knew about blocks that are still there, it keeps. While one header is being written its checksum is wrong,
  and the other one has the version before.
- **Writing** takes a lock (`flock`) before the statement starts, then looks for a newer version once more, and gives the lock back when the change is saved
  or taken back. So nobody changes a version that is not the last. Others wait, up to `lock_timeout`. The operating system releases the lock of a program that dies, and the next one cuts off
  the rows that nothing points at.
- **Transactions** take the lock with their first change and keep it. A transaction that has read before may have read something that is not
  true any more. If there is a newer version, it fails instead of writing. This makes all transactions behave as if they had run one after the other. It also refuses some that would have been fine, because it
  does not look at which tables were read.
- **Compacting** puts a new file in the place of the old one. Those who still have the old one can read it to the end. Before each statement a program compares the
  file it has with the one of that name, and changes over. Whoever got the lock of a file that was replaced meanwhile does the same.
- **Earlier versions** of BloodyDuck, up to 0.6, keep the lock as long as they are open. The file can be read then, but not changed.
- **Network drives** often do not lock files as they should. There, only one program should write.

## The server

`bloodyduck serve FILE` answers clients of PostgreSQL. [Server](SERVER.md) says how to use it.

- **A process for each connection.** The main process only listens, and forks for everyone who comes. The new process opens the database
  file for itself, and as [several programs](#several-programs) can share a file, nothing more is needed for a hundred clients. Every
  one has its own memory limit, temporary file and settings, and a crash ends one connection. A connection takes 2 to 5 ms to open. The price is that each knows for
  itself what it has verified and cached, though the pages of the file are in memory once for all.
- **Two pairs of sockets** join the main process with the others. A byte on the way down stops the statement, and the end of it is the end of the server. A client that wants to stop a statement comes on a
  connection of its own, with a number and a key. Its process sends both up, and the main one finds the statement they belong to.
- **Between protocol and engine** stands `dialect`. It works on tokens: settings, cursors and `COPY` through the connection never reach the parser, and
  `pg_catalog.` before a function disappears.
- **Types of parameters.** A client may ask what `$1` is before it has a value. `asking` plans the statement with values that have no type
  yet, and looks at which casts the binder puts around them.
- **The catalog** of PostgreSQL is made when it is read, from the tables there are, and most of its tables are empty. Tables have numbers there, which come from their names, so
  that they are the same in every process.
- **`COPY` from a client** first goes to a file next to the database, because the reader of CSV starts in several places at once.
- **Logins** use SCRAM-SHA-256, so the password is not sent, and the server proves that it knows it too.

Each commit waits until it is on the disk, about 7 ms here, and the lock is held until then. So the server commits around 130 times a second, however many clients there are. Committing
several transactions with one wait would be the next step.

## Parquet

`FROM 'x.parquet'` and `COPY ... FROM` map the file and read its footer. The rest is the ordinary
scan: a Parquet row group is a row group, its min/max statistics skip it, and only the columns a
query needs are decoded. Dictionary-coded text keeps its codes. The number of entries in a
dictionary tells the optimizer how many distinct texts there are.

- **Reads** all page versions and encodings, with no compression, Snappy, Gzip,
  Zstandard or LZ4_RAW. Snappy and LZ4 are written here; the other two come from Blood's library.
- **Refuses** Brotli and encrypted files, and timestamps and times finer than a microsecond when a query uses them. Writing refuses
  negative intervals, which the format cannot hold.
- **Changes** FLOAT and half floats to DOUBLE and UUIDs to text. Binary columns that the file does not call text are BLOB, unless `binary_as_string=true`.
- **Writes** version 1 pages with Snappy, a dictionary where it is smaller, and min/max for
  integers, dates, timestamps and decimals of up to 18 digits.
- **Nested columns** are flat ones in a file, one for each leaf of the type. With each value come two small numbers:
  how much of the way down to it is there, and which of the lists around it goes on. `parquet_nested` puts the leaves
  back together in the bytes that [lists and structs](#lists-and-structs) are made of, and takes them apart for writing.
  There are several ways to write a list down in a schema, and it knows those that the format describes. A query for one field still reads the whole struct, and
  no block is skipped by what is inside one.

## JSON

- **A column of JSON is text that has been checked.** So the functions can walk over it without looking for errors, and
  storage, sorting and grouping treat it as text. What comes from elsewhere, such as a Parquet file, is checked first.
- **One pass per value.** The type of a column is turned into a tree of nodes, and each of them reads its part of the text
  straight into the column, or into the bytes that [lists and structs](#lists-and-structs) are made of. Fields are
  expected in the order of the row before, and only looked up by name when that is wrong. Texts are searched eight bytes
  at a time for their end.
- **Types** are guessed by reading the first values into one description of everything that occurred, for each file by
  itself and in parallel. These descriptions are then joined.
- **Files are cut into pieces** that are read in parallel. With one value per line, any line end will do. In an array or
  between values on several lines, a bracket or quote says nothing by itself, because it may be inside a text. So all
  cores first count the quotes in their stretch, which tells the next one whether it starts inside a text. Then they count
  the brackets outside of texts, and so know where the depth is zero. That is why an array takes longer than lines.

On three million objects of 150 bytes, importing them into a new database takes 0.22 s, or 0.35 s if they are in one array. DuckDB
takes 0.64 and 1.48 s. Writing them takes 0.45 s against 0.43 s, and gives the same bytes. `bench/json_import.py` repeats this.

## Many files as one table

`files.blood` finds the files and lines up their columns. The [reference](SQL.md#reading-files) says what
the rules are; this is how they are kept.

- **A set of files is one scan.** Its input is the list of the row groups of all files, so workers share many
  small files as well as one large one. For each file the set knows where each column comes from: a
  column of the file, which is cast if its type differs, a value that is the same in the whole file, or
  nowhere, which is NULL. Values from folder names count as minimum and maximum too, so
  joins and filters skip row groups by them like by any column.
- **Files are ruled out before they are opened.** The conditions of `WHERE` and `ON` that read only folder
  values and `filename` are checked against the list of names, all files at once. Conditions count only if
  every row of the file has to pass them: `WHERE` says nothing about the side of an outer join that is
  filled with NULL, but `ON` does. The first file is always opened, as it says what the columns are. With
  `union_by_name` all are, because each could add a column.
- **Conditions from further out**, such as a `WHERE` around a subquery, arrive after the files are open. They
  still skip a file before any of its data is read.
- **CSV files** that are ruled out are still opened, but only their first 2,000 rows are looked at. The types
  depend on all files, and a condition should not change a type.
- **`filename`** is only built when a query mentions it, and stored once per file.

On 2,406 files, a query for one month takes 29 ms, 26 of which go into listing the folders. Reading all of the
files takes 79 ms. An error in one file of many names the file.

**Writing folders** (`partition.blood`) sorts the rows by the columns of `PARTITION_BY`, so it works for
as many rows as a sort does, and equal rows keep their order. Each run of rows with the same folder name is a
piece of a file. The files are then built in parallel, a batch at a time: with a memory limit, a batch may take a
sixth of it, and a folder of more than 16 MB or a batch, whichever is larger, is split over several files. All
folders are made before the first file is written. That is when two names turn out to be the same folder on a disk
that ignores capital letters. Every file is written under another name and renamed, and an error removes what the
statement has made.

Five million rows into 12 folders take 0.18 s as Parquet and 0.21 s as CSV, against 0.52 and 0.92 s in DuckDB. Two
million rows into 1,000 folders take 0.15 s, against 0.27 s.

## Shell

`src/editor.blood` turns keys into edits and lays the statement out for the width of the terminal;
it does no input or output. `src/shell.blood` does the rest.

- **Raw mode** is on only while a statement is typed. A query runs with the user's own settings. The
  exit hooks of Blood's library restore the terminal after a signal or a crash.
- **Ctrl-C** makes a file descriptor readable: a kqueue on macOS, a signalfd on Linux. The workers
  call `Spill.check` for every batch of rows, and between the phases of a sort, join, window or file.
  It looks at the descriptor at most every 10 ms, and then fails the statement like any other error,
  so tables, files and transactions are left as after one. Most queries stop within 0.1 s. A phase
  that is a single step, such as the median of one very large group, finishes first, and so does
  saving. The signal is watched only in a session with the line editor. Scripts end at Ctrl-C.
- **Enter** runs the text once every statement in it ends with `;` outside quotes and comments, and
  otherwise starts a new line. Pasted text never runs by itself if the terminal marks it as pasted.
- **History** is appended to `~/.bloodyduck_history` before a statement runs. The file is cut back
  to 1,000 statements or 1 MB when it reaches twice that. If it cannot be used, history lasts for
  the session.
- **Plain lines** are read, as before, when input or output is not a terminal or `TERM` is `dumb`.

## The library

`lib/bloodyduck.c` is a thin layer of C around the engine, and `lib/bloodyduck.h` is all that others see of it. Blood wants to own
the thread it runs in, and a program that calls a library owns its threads itself. So each open database has a thread
of its own, which never leaves Blood. It waits for a statement, runs it with the workers it always uses, and hands
over the rows as Arrow arrays.

- **Rows** go through a queue that holds 8 batches or 256 MB. When it is full the engine waits, so a result can be larger than
  memory. Tables have no locks for readers, so only one statement can run. When another one comes, the rest of the
  first result is moved out of the way into memory, up to 1 GB.
- **Leaving early** is not an error: a program that reads ten rows of a million and goes on keeps its transaction.
- **Stopping** uses the file descriptor of the shell's Ctrl-C, here a pipe that `bduck_interrupt()` writes to.
- **Open values** are constants by the time the query is planned. The parser puts them in, so row groups and folders are
  skipped as if the value had been typed. Nothing is pasted into the SQL text. The query is parsed and planned anew for each run, which takes well under a millisecond for most.
- **Tables of the program**, such as DataFrames, stay in the memory of the program. `given` makes a list of chunks that only have a place, and the
  workers copy the columns of a chunk when they get to it, as they would unpack one from the database file. `lib/given.c` knows the many
  layouts that Arrow has. When such a table comes in, a sample of 1,024 rows tells the planner how many different values each column has. TPC-H over
  Arrow tables takes 0.39 s in all, and 0.29 s over the database file, whose text is already in dictionaries. Without the sample it took 1.1 s.
- **Who frees them:** always a thread of the program, never the engine's own, since Python's memory needs Python's lock. A table that is
  taken back while a query reads it goes when the query is done.
- **Python** reaches the library with `ctypes`, so one package fits every version of Python, and there is no compiler or
  other package in the way. Columns are copied as a whole and taken apart by Python's own C code: a million rows of tuples take about 0.1 s.
  Ctrl-C needs a trick, as Python cannot react while it waits for C: a thread reads the signals from
  `signal.set_wakeup_fd()` and interrupts the query.

## Linux

The library for Linux needs glibc 2.28 or newer, since Python needs a C library too. The program for Linux is one static file, linked with the musl C library, so it does not matter which
distribution runs it, or how old it is. `tools/build-linux.sh` makes it on Linux and on macOS: Blood and
clang compile, and `zig cc` links. The x86-64 build needs a processor with AVX2.

The memory limit is 60% of the machine's memory. In a container it is 60% of what the container may use.

## Lists and structs

A list is stored as bytes, in the same columns as text, and written so that comparing the bytes compares the lists. Each
element is a tag for a value or NULL, and then the value: numbers with the most significant byte first and the sign
flipped, text up to a zero, and a list as its elements up to a zero. So sorting, grouping, joining, `DISTINCT`, dictionaries, the
database file and the temporary file did not have to learn anything about lists.

The price is that a function on a list first has to take it apart, which copies its elements into a plain column. A
lambda then runs once over all elements of 2,048 lists, not once per list, with the same kernels as any other
expression. What it reads from around the list is repeated for each element.

`unnest` is a step in a pipeline: it passes each row on once per element. In `FROM`, where it reads the table before it,
no join is needed. A subquery over `unnest` runs once for each different list, like any other
[subquery](#subqueries).

A struct is written the same way: its fields one after the other, each with its tag, without names or an end, since both
follow from the type. The type itself is a few bytes too, which say what is inside. The code that walks over values reads
them, so no list or struct needs a tree of objects. Taking one field out steps over the
ones before it without decoding them.

`(a, b) IN (SELECT x, y ...)` never makes structs. It is a join on two keys.

## How it is tested

`python3 tests/all.py` runs everything below. GitHub runs it for every push, on macOS and on Linux with both
kinds of processor.

| Check | What it covers |
|---|---|
| `blood test` | Units; every block encoding with extremes, random round trips and damaged blocks; and power loss: a simulated disk is cut before and after every write, sync and rename of a first save, a save, a commit, a compaction, a large import, a change of two attached files and the upgrade of an old file, 16 ways each. Failed writes and syncs too, two in a row, followed by a power cut. |
| `tests/compare.py sql` | Edge cases of the SQL dialect, compared with DuckDB. `stored` reads the tables from a database file instead of memory. |
| `tests/compare.py tpch` | The 22 TPC-H answers, compared with DuckDB digit for digit. |
| `tests/fuzz.py` | Random queries over most functions, aggregates and joins, compared with DuckDB. At the end of the command, `windows` runs only random window frames, `sorts` full sorts compared row by row, `lists` list columns, their functions, lambdas and `unnest`, `structs` and `json` the same for those, and `wider` linked subqueries, `LATERAL`, `ASOF`, recursion, grouping sets, statistics and `PIVOT`. |
| `tests/several.py` | Writers that move money between accounts, readers, and programs that compact the file, all on one file at the same time. Every now and then one is killed. Nothing that was committed may be lost, the money must add up, and nobody may see half a change or go back to an earlier version. |
| `tests/attach.py` | Several files at once: random scripts over three files with schemas, compared with DuckDB after each statement and after opening the files again in another order; many programs that change two files which they attach either way round, some of them killed; and files that are moved, replaced, read-only, or attached twice. |
| `tests/server.py` | A client written for it says all that a driver could, and much that none would: logins, values of every type as text and in binary, transactions, `COPY`, cursors, stopping, broken messages. 100 connections move money while some are killed. Every edge case of SQL, asked through the server, must give what the shell gives. And what `psql`, SQLAlchemy and others ask about the catalog must have an answer. |
| `tests/drivers.py` | The server with `psql`, psycopg, asyncpg and SQLAlchemy, a hundred connections at a time. |
| `tests/transactions.py` | Random statements in and out of transactions, many of which fail, one at a time in the shell and in DuckDB. Every answer must match, also after opening the file again. DuckDB has no savepoints, so it starts over and repeats what came before them. |
| `tests/keys.py` | Random statements on tables with keys and indexes, compared with a model in Python: what is refused, what `ON CONFLICT` and `MERGE` make of each row, and what is found by a key, in transactions and after opening the file again. At the end every index must match its table. |
| `tests/rules.py` | What `CHECK`, foreign keys, sequences, SERIAL and IDENTITY do beyond DuckDB. Random changes of four tables that refer to each other and to themselves, with every `ON DELETE` and `ON UPDATE`, compared with a model in Python. Programs that share a sequence, some of them killed. And that what `.schema` prints makes the same database again. |
| `tests/limits.py` | 51 queries with limits of 20 KB, 1 MB and 8 MB against the same without one and against DuckDB: ties, skewed keys, every kind of join. Also that a limit really saves memory, that a file several times the size of it can be read, imported, changed and exported, and what is left when any of that cannot be written. And that deep nesting and long chains never run out of stack. `MEMORY=1KB` in front of `compare.py` or `fuzz.py` runs those under a limit too. |
| `tests/regex.py` | Random patterns, options and texts, with patterns as constants and out of a column, compared with DuckDB. Also that what DuckDB refuses is refused. |
| `tests/durability.py` | Kills the real program mid-write and between transactions over two tables, damages every block of a file in turn, and opens and upgrades files written before DECIMAL and before the packed blocks existed. |
| `tests/parquet.py` | Files from DuckDB in every codec and page version; our files, read here and by DuckDB; hand-made files for encodings DuckDB does not write; and files damaged at random, which must give an answer or an error, never a crash. |
| `tests/parquet_nested.py` | The same for lists and structs. The hand-made files have random types, nested up to four deep, in the layouts that other programs use, with rows that go on in the next page. The values that went in must come out, also after a copy. |
| `tests/json_files.py` | JSON files in every layout, with odd white space, texts full of quotes and brackets, and types that differ from row to row, compared with DuckDB. Also options, files written here and there, files larger than the memory limit, and files damaged at random, which must be refused when DuckDB does. |
| `tests/remote.py` | Files from the web and from S3 against the same files on the disk. Its servers know no ranges, send you elsewhere, break off, are busy or slow, or give a file that changes; its S3 checks every signature and answers in pages. Also which bytes a query asks for, that it asks for none twice, that keys show up nowhere, Ctrl-C, and the same queries in DuckDB. |
| `tests/files.py` | Patterns, lists, folders and options, and random sets of files whose columns differ in order, type and presence, as Parquet and CSV, compared with DuckDB. |
| `tests/partition.py` | Folders written with `PARTITION_BY`: random tables in both formats, with and without a memory limit, must give the same files as DuckDB, and the same rows whoever reads them. Also every option, odd names, and what is left after a failure. |
| `tests/library.py` | A C program that uses the library as its header promises: values, parameters, results larger than memory, Arrow, several threads, stopping, files, and tables of the program that are replaced while they are read. Then the Python package: values of every type out and back in, errors, transactions, Ctrl-C, threads, `fork()` results that are left unread, and tables from pandas, numpy, pyarrow, polars and plain lists, also as if pyarrow were not there. At last the 3,295 edge cases of SQL against DuckDB, read through plain Python, pyarrow and pandas, and those that read tables once more over Arrow arrays in all kinds of layouts. |
| `tests/extensions.py` | 35 kinds of queries in which a function of an extension must give what the same formula gives in SQL, with much and little memory. Values of every type there and back. Programs that end, hang, or send messages that are cut off, too long, or of the wrong kind. That none is left running, however the shell, a client or the server ends. And the helpers for Python and C, the latter with the checks of clang for memory errors. |
| `tests/docs.py` | Runs every example in the guide, the reference and the pages for Python, C and extensions, compares the output that is shown, and checks that the reference names every function. |
| `tests/shell.py` | Types into the real program through a pseudo-terminal and compares the screen and cursor with what a small terminal emulator expects: random edits at several widths, history files that are missing, damaged or locked, and the terminal's settings after every way to leave, including signals and a crash. |

## Known weak spots

- Grouping six million rows by keys that are all different takes 1.3 times as long as in DuckDB, and Q21 of TPC-H,
  which joins `lineitem` with itself twice, 1.2 times.
- Queries on Parquet take 1.2 times as long, and writing it 1.3 times. With lists and structs it is 1.1 to 1.7 times.
- Temporary tables and the hashed side of some joins have to fit in memory. The
  [reference](SQL.md#not-supported) lists the cases.
- Importing into a table with a key takes 1.4 to 2.3 times as long as without. A key in no order is the slowest.
- The first change to a file of an older version rewrites all of it, and needs the space for both.
- The shell cannot search its history.
- In a container with less than about 400 MB, a large sort can still use more memory than there is.
- The web page has been tested in Chrome, not in Safari or Firefox.

## Measurements that started it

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
