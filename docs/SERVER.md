# Server

`bloodyduck serve` lets other programs use a database over the network. It speaks the protocol of PostgreSQL, so
`psql`, the drivers of most languages, and many tools that draw charts can talk to it.

```bash
bloodyduck serve birds.bdb
```

```text
BloodyDuck 0.7.0 serves "birds.bdb" at 127.0.0.1:5432
```

It runs until Ctrl-C. Then, from another terminal:

```bash
psql -h 127.0.0.1 -c "select species, count(*) from sightings group by species"
```

Any user name and any database name will do: there is one database, the file, and one kind of user. Only programs on
the same computer can connect until you say otherwise.

The SQL is that of BloodyDuck, as in the [SQL reference](SQL.md), and not that of PostgreSQL.

## Options

| | |
|---|---|
| `-port N` | The port, 5432 if nothing else is said. 0 takes one that is free |
| `-listen ADDRESS` | The address to listen on. `0.0.0.0` is for everyone who can reach the computer, and needs a password |
| `-password-file FILE` | The password is the first line of the file |
| `-connections N` | How many can be connected at a time, 100 if nothing else is said |
| `-files` | Statements may read and write files of the server's computer, and read files [from the web](SQL.md#files-from-the-web-and-from-s3) |
| `-load X` | Loads an [extension](EXTENSIONS.md) for all connections, as `LOAD` does. Can be there several times |
| `-readonly` | Nobody can change the database |
| `-memory SIZE` | Memory for the query of one connection, such as `2GB`. Otherwise it is 15% of the machine's |

The password can also be in the environment variable `BLOODYDUCK_PASSWORD`. It has at least 8 characters, and only ASCII ones.

## From a program

Python, with `psycopg`:

```python
import psycopg

with psycopg.connect("host=127.0.0.1 user=me") as con:
    con.execute("create table if not exists birds (name varchar, seen timestamptz, weight decimal(6, 2))")
    con.execute("insert into birds values (%s, now(), %s)", ["wren", 9.5])
    print(con.execute("select * from birds").fetchall())
```

`asyncpg` and SQLAlchemy work too, and each change of the server is tested with all three. SQLAlchemy's ORM can
leave the numbers of its rows to the database, with the `SERIAL` or `IDENTITY` that it writes by itself, and its foreign keys and checks hold.

Go, with `pgx`:

```go
con, err := pgx.Connect(ctx, "postgres://me@127.0.0.1:5432/birds")
rows, err := con.Query(ctx, "select name from birds where weight < $1", 12)
```

Many rows go in fastest with `COPY`, which most drivers have a function for:

```bash
psql -h 127.0.0.1 -c "\copy birds from 'birds.csv' csv header"
```

## Who can do what

- **From other computers** clients need the password. It never crosses the network, but everything after it does,
  without encryption: there is no TLS. On a network that you do not trust, leave the server at `127.0.0.1` and
  use a tunnel, such as `ssh -L 5432:127.0.0.1:5432 the.server`.
- **On the same computer** every program can connect, whoever runs it, unless there is a password.
- **Files** of the server cannot be read or written by statements such as `FROM 'x.csv'` or `COPY t TO 'x.csv'`,
  unless it runs with `-files`. Then everyone who can connect can read whatever the server can, also on the web, in its own network and with the keys for S3 in its environment. The same goes for `ATTACH`, which opens another database file for one connection.
- **Extensions** come with `-load`, for all connections. Clients cannot use `LOAD`. What an [extension](EXTENSIONS.md) does, the server does, so one that
  reads files lets clients read files.
- **Everyone who can connect can change everything**, unless it runs with `-readonly`.

## Many at once

Each connection has a process of its own, which takes about 4 MB while it has nothing to do. If one fails, the others go on.

They share the file as [several programs](SQL.md#several-programs) do. Reading never waits. Writers take turns, and a
transaction that has read something old fails at its first change with the code `40001`, which tells a program to run it again. As every
commit waits for the disk, some hundred small ones fit in a second. Put many inserts into one transaction, or use `COPY`.

The shell and other programs can use the file while the server runs.

- **Ctrl-C** in `psql`, and the cancel function of a driver, stop a statement within a moment.
- **`SET statement_timeout = '30s'`** stops the statements of a connection that take longer, and `SET lock_timeout` those that wait for other writers.
- **When a client is gone**, its transaction is rolled back, and a query that still runs is stopped.

## Types

| BloodyDuck | What clients see |
|---|---|
| `BIGINT` and the other whole numbers | `int8` |
| `DOUBLE` | `float8` |
| `DECIMAL` | `numeric` |
| `VARCHAR` | `text` |
| `BLOB` | `bytea` |
| `BOOLEAN`, `DATE`, `TIME`, `TIMESTAMP`, `INTERVAL`, `JSON` | The same |
| `TIMESTAMP WITH TIME ZONE` | `timestamptz` |
| A list of any of these | An array of it |
| Structs, maps, lists in lists | `json` |

They go over the wire as text or in binary, as the client asks.

## What works, and what does not

- **Prepared statements** with `$1`, whose types follow from the statement, and rows taken a few at a time.
- **Savepoints**, which drivers use for a transaction within a transaction.
- **Cursors** that go forward: `DECLARE`, `FETCH` and `CLOSE`, in a transaction. Their rows are all worked out at the start.
- **`COPY`** from and to the client, as text, CSV or binary.
- **Looking around:** `\d`, `\dt`, `\l`, `\dn` and `\du` in `psql`, and the tables of `pg_catalog` and `information_schema`
  that tools read, with keys, indexes, checks, foreign keys and sequences. Tables are in the schema `main`, and `public.birds` finds them too.
- **Schemas**, as many tools want them for their tables. `SET search_path TO raw, public` works, but with only one schema besides `public`.
- **Not there:** TLS, users with different rights, `LISTEN` and `NOTIFY`, `DEFERRABLE`, functions in PL/pgSQL, and
  advisory locks. A tool that needs one of them gets an error.
