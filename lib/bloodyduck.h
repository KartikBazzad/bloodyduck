// BloodyDuck, an analytical SQL database in one library. https://kartikbazzad.github.io/bloodyduck/
//
//     bduck *db;
//     bduck_query *q;
//     if (bduck_open("birds.db", 0, &db)) die(bduck_error(db));
//     if (bduck_prepare(db, "select species, count(*) from birds where day > ? group by all", &q)) die(bduck_query_error(q));
//     bduck_bind_as(q, "1", "DATE", "2026-01-01");
//     while ((more = bduck_next(q)) == 1) printf("%s %lld\n", bduck_text(q, 0, NULL), (long long)bduck_int64(q, 1));
//     if (more < 0) die(bduck_query_error(q));
//     bduck_finish(q);
//     bduck_close(db);
//
// Functions that return int give 0 when all went well and -1 when not, unless they say otherwise. All
// text is UTF-8. A database can be used from any thread. It runs one statement at a time, on all cores,
// and other threads wait for their turn. A query should be used by one thread at a time.
#ifndef BLOODYDUCK_H
#define BLOODYDUCK_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#ifndef BDUCK_API
#define BDUCK_API
#endif

typedef struct bduck bduck;
typedef struct bduck_query bduck_query;

// The version of the library, such as "0.7.0".
BDUCK_API const char *bduck_version(void);

// ---- Databases

// Others may read the file at the same time, and nothing is ever written to it.
#define BDUCK_READONLY 1u

// Opens a database file, which is made when something is first saved in it. With NULL or "" the database is in
// memory. *db is set even if this fails, unless memory ran out, so that bduck_error() can say why.
// It must be closed then too.
BDUCK_API int bduck_open(const char *path, unsigned flags, bduck **db);

// Stops what is running, rolls an open transaction back, and closes the file. Queries of this
// database still have to be finished, before or after.
BDUCK_API void bduck_close(bduck *db);

// Why bduck_open() or the last bduck_exec() failed, or "". Valid until the next bduck_exec(), so threads that
// share a database should use queries, which have their own errors.
BDUCK_API const char *bduck_error(bduck *db);

// Stops the statement that is running, from any thread. It fails with the error "Interrupted".
BDUCK_API void bduck_interrupt(bduck *db);

// ---- Tables of the program

struct ArrowArrayStream;

// Makes Arrow arrays a table that every query can read, until bduck_unregister() or bduck_close(). Another one with this
// name is replaced. SQL cannot change it, and it is never saved. `rows` is a stream of structs with a field for each column. It is read to its end
// and released here, also if this fails, and bduck_error() says why. The arrays themselves are not copied. So nobody
// may change what is in them, and they are released when nobody needs them any more, by the thread that calls
// bduck_unregister(), bduck_register() with the same name, or bduck_close().
BDUCK_API int bduck_register(bduck *db, const char *name, struct ArrowArrayStream *rows);

// Takes a table back. It is no error if there is none with this name.
BDUCK_API int bduck_unregister(bduck *db, const char *name);

// ---- Queries

// Runs one or more statements and throws their rows away.
BDUCK_API int bduck_exec(bduck *db, const char *sql);

// Checks how `sql` is written, and gets it ready to run. Values can be left open as ? or $1, which count from 1,
// or as $name. When there are several statements, the result is that of the last. *q is set even if this
// fails, unless memory ran out, so that bduck_query_error() can say why. It must be finished then too.
BDUCK_API int bduck_prepare(bduck *db, const char *sql, bduck_query **q);

// How many different values are open, and what they are called: "1", "2" or a name. NULL if there is no such one.
BDUCK_API int bduck_parameters(bduck_query *q);
BDUCK_API const char *bduck_parameter_name(bduck_query *q, int i);

// The tables that the query reads and the database did not have when it was prepared. NULL if there is no such one. The
// program can give their rows with bduck_bind_table(), or make them until the query runs.
BDUCK_API const char *bduck_missing(bduck_query *q, int i);

// Fills in a value by its name, and ends the result there is. Values stay for the next run. Fails if
// there is no such name.
BDUCK_API int bduck_bind_null(bduck_query *q, const char *name);
BDUCK_API int bduck_bind_bool(bduck_query *q, const char *name, int value);
BDUCK_API int bduck_bind_int64(bduck_query *q, const char *name, int64_t value);
BDUCK_API int bduck_bind_double(bduck_query *q, const char *name, double value);
BDUCK_API int bduck_bind_text(bduck_query *q, const char *name, const char *text, size_t length);
BDUCK_API int bduck_bind_blob(bduck_query *q, const char *name, const void *bytes, size_t length);
// The value that CAST(text AS type) gives, for all other types: "DATE", "DECIMAL(9,2)", "INTERVAL", "VARCHAR[]" and so on.
BDUCK_API int bduck_bind_as(bduck_query *q, const char *name, const char *type, const char *text);

// The rows of a missing table, for this query only. They are kept until others come or the query is finished. What
// bduck_register() says about `rows` is true here too.
BDUCK_API int bduck_bind_table(bduck_query *q, const char *name, struct ArrowArrayStream *rows);

// Runs the query, and returns once the first rows are there. bduck_next() does this too when it is needed. The others are worked out while you
// read, so a result can be larger than memory. Running it again starts over. When another query of the same
// database comes before all is read, the rest is kept in memory. This one fails if that is more than 1 GB.
BDUCK_API int bduck_start(bduck_query *q);

// Why the last call with this query failed, or "".
BDUCK_API const char *bduck_query_error(bduck_query *q);

// Rows that an INSERT, UPDATE, DELETE or COPY changed, or -1 for other statements.
BDUCK_API int64_t bduck_changed(bduck_query *q);

// Frees the query. If it is still running, it is stopped.
BDUCK_API void bduck_finish(bduck_query *q);

// ---- Results

// These run the query if that has not happened yet. A statement without a result has no columns.
BDUCK_API int bduck_columns(bduck_query *q);
BDUCK_API const char *bduck_column_name(bduck_query *q, int column);
// The type as SQL writes it, such as "DECIMAL(9,2)".
BDUCK_API const char *bduck_column_type(bduck_query *q, int column);

// Goes to the next row: 1 if there is one, 0 after the last, -1 if the query failed.
BDUCK_API int bduck_next(bduck_query *q);

// The values of the current row. Columns count from 0. For NULL they give 0, 0.0 and NULL.
BDUCK_API int bduck_is_null(bduck_query *q, int column);
// BOOLEAN and BIGINT, the days since 1970 of a DATE, the microseconds since 1970 of a TIMESTAMP, which count in UTC
// if it has a time zone, the microseconds since midnight of a TIME, and DOUBLE and DECIMAL without what is behind the point.
BDUCK_API int64_t bduck_int64(bduck_query *q, int column);
// All the types of bduck_int64().
BDUCK_API double bduck_double(bduck_query *q, int column);
// VARCHAR, JSON and the bytes of a BLOB, and NULL for other types: use CAST(x AS VARCHAR) in the query to get them as text. There is a
// 0 behind it, but there can also be some inside, so *length says how long it is. Valid until the next row.
BDUCK_API const char *bduck_text(bduck_query *q, int column, size_t *length);

// ---- Results as Arrow, the fast way for many rows and the only one for lists, structs, maps and intervals
//
// https://arrow.apache.org/docs/format/CDataInterface.html

#ifndef ARROW_C_DATA_INTERFACE
#define ARROW_C_DATA_INTERFACE
#define ARROW_FLAG_DICTIONARY_ORDERED 1
#define ARROW_FLAG_NULLABLE 2
#define ARROW_FLAG_MAP_KEYS_SORTED 4
struct ArrowSchema {
    const char *format;
    const char *name;
    const char *metadata;
    int64_t flags;
    int64_t n_children;
    struct ArrowSchema **children;
    struct ArrowSchema *dictionary;
    void (*release)(struct ArrowSchema *);
    void *private_data;
};
struct ArrowArray {
    int64_t length;
    int64_t null_count;
    int64_t offset;
    int64_t n_buffers;
    int64_t n_children;
    const void **buffers;
    struct ArrowArray **children;
    struct ArrowArray *dictionary;
    void (*release)(struct ArrowArray *);
    void *private_data;
};
#endif
#ifndef ARROW_C_STREAM_INTERFACE
#define ARROW_C_STREAM_INTERFACE
struct ArrowArrayStream {
    int (*get_schema)(struct ArrowArrayStream *, struct ArrowSchema *out);
    int (*get_next)(struct ArrowArrayStream *, struct ArrowArray *out);
    const char *(*get_last_error)(struct ArrowArrayStream *);
    void (*release)(struct ArrowArrayStream *);
    void *private_data;
};
#endif

// The columns, as a struct with a field for each.
BDUCK_API int bduck_schema(bduck_query *q, struct ArrowSchema *out);
// The next rows that bduck_next() has not started on: 1 if there are some, 0 after the last, -1 if the query
// failed. They are yours, also after the query is finished, until you call their release().
BDUCK_API int bduck_batch(bduck_query *q, struct ArrowArray *out);
// All of that as a stream. It keeps what it needs, so the query can be finished before the stream is.
BDUCK_API int bduck_stream(bduck_query *q, struct ArrowArrayStream *out);

#ifdef __cplusplus
}
#endif
#endif
