# Install

BloodyDuck is one program of 4.9 MB, with nothing to install beside it. It runs on macOS 15 or newer with Apple silicon, and
on any Linux on arm64 or x86-64 with AVX2, which processors have had since about 2013.

- [With one line](#with-one-line)
- [A first query](#a-first-query)
- [In Python and C](#in-python-and-c)
- [Updating](#updating)
- [By hand, or from source](#by-hand-or-from-source)
- [Removing it](#removing-it)

## With one line

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh
```

[The script](https://github.com/KartikBazzad/bloodyduck/blob/main/site/install.sh) downloads the newest release, checks its hash, and puts the program in `~/.local/bin`. It tells
you if that folder is not in your `PATH` yet. It needs no administrator.

To put it somewhere else, or to get an older version, say so:

```sh
curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | BLOODYDUCK_DIR=/opt/tools BLOODYDUCK_VERSION=0.6.0 sh
```

## A first query

Any CSV, JSON or Parquet file will do. Nothing is imported:

```sh
bloodyduck -c "summarize 'sightings.csv'"
```

Without `-c` you get a shell. Name a file to keep your tables in, and it is made when there is something to save:

```sh
bloodyduck birds.bdb
```

The [guide](GUIDE.md) goes on from here, with made-up data that you can create yourself.

## In Python and C

The Python package has the whole database in it, and so does the library for C. Both are among the files of each
[release](https://github.com/KartikBazzad/bloodyduck/releases). [Python](PYTHON.md#install-it) and [C](C.md#get-it) say how to use them. Programs in other languages can reach a
database through the [server](SERVER.md).

## Updating

Run the line again. A program that is running goes on with the old version until you restart it.

Each version reads the database files of all versions before it. An older version may not be able to open a file
once it uses something new. [What's new](NEWS.md) says for each version what that is. BloodyDuck is young, and Blood, the language it
is written in, is pre-alpha, so keep your original data.

## By hand, or from source

Each [release](https://github.com/KartikBazzad/bloodyduck/releases) has an archive for each system, and a file `SHA256SUMS` with their hashes. An archive holds the one program.

To build the newest source you need only Blood. The [README](../README.md#work-on-it) says how.

## Removing it

Delete the program, and the history of the shell if there is one:

```sh
rm ~/.local/bin/bloodyduck ~/.bloodyduck_history
```

Your databases are wherever you put them. Nothing else is left.
