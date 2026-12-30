// Uses the library as a C program would, and checks what lib/bloodyduck.h promises. tests/library.py builds and runs it.
#include "bloodyduck.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static _Atomic int checks, bad;
#define CHECK(x) do { checks++; if (!(x)) { bad++; printf("line %d: %s\n", __LINE__, #x); } } while (0)
#define FINE(db, x) do { checks++; if ((x) != 0) { bad++; printf("line %d: %s: %s\n", __LINE__, #x, bduck_error(db)); } } while (0)

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec / 1e9; }

// The only number that a query gives, or -1.
static int64_t one(bduck *db, const char *sql) {
    bduck_query *q;
    if (bduck_prepare(db, sql, &q)) { bduck_finish(q); return -1; }
    int64_t n = bduck_next(q) == 1 ? bduck_int64(q, 0) : -1;
    if (bduck_next(q) != 0) n = -1;
    bduck_finish(q);
    return n;
}

static void values(void) {
    bduck *db;
    bduck_query *q;
    size_t n;
    FINE(db, bduck_open("", 0, &db));
    FINE(db, bduck_prepare(db, "select true, 42, -1.5::double, 'duck', date '1970-01-03', timestamp '1970-01-01 00:00:01', 12.34, null, 'a' || chr(0) || 'b', '{\"a\":1}'::json, [1], -0.5", &q));
    CHECK(bduck_columns(q) == 12 && bduck_changed(q) == -1);
    CHECK(!strcmp(bduck_column_type(q, 6), "DECIMAL(4,2)") && !strcmp(bduck_column_type(q, 10), "BIGINT[]") && !bduck_column_type(q, 12) && !bduck_column_name(q, -1));
    CHECK(bduck_next(q) == 1);
    CHECK(bduck_int64(q, 0) == 1 && bduck_int64(q, 1) == 42 && bduck_double(q, 1) == 42.0);
    CHECK(bduck_double(q, 2) == -1.5 && bduck_int64(q, 2) == -1);
    const char *duck = bduck_text(q, 3, &n);
    CHECK(duck && !strcmp(duck, "duck") && n == 4);
    CHECK(bduck_int64(q, 4) == 2 && bduck_int64(q, 5) == 1000000);
    CHECK(bduck_double(q, 6) == 12.34 && bduck_int64(q, 6) == 12 && bduck_double(q, 11) == -0.5);
    CHECK(bduck_is_null(q, 7) && bduck_int64(q, 7) == 0 && !bduck_text(q, 7, &n) && n == 0 && !bduck_is_null(q, 1));
    const char *zero = bduck_text(q, 8, &n);
    CHECK(zero && n == 3 && !memcmp(zero, "a\0b", 4) && !strcmp(duck, "duck"));
    CHECK(!strcmp(bduck_text(q, 9, NULL), "{\"a\":1}") && !bduck_text(q, 1, NULL) && !bduck_text(q, 10, NULL) && !bduck_text(q, 99, NULL) && bduck_is_null(q, 99));
    CHECK(bduck_next(q) == 0 && bduck_next(q) == 0 && !*bduck_query_error(q));
    bduck_finish(q);
    FINE(db, bduck_prepare(db, "select 'a\\x00\\xFF'::blob, time '00:00:01.5', timestamptz '1970-01-01 01:00:02+01', interval '1 day', map([1], ['x']), ? as given, typeof(given)", &q));
    CHECK(!bduck_bind_blob(q, "1", "\0\xfe", 2) && bduck_next(q) == 1);
    const char *raw = bduck_text(q, 0, &n);
    CHECK(raw && n == 3 && !memcmp(raw, "a\0\xff", 4) && bduck_int64(q, 1) == 1500000 && bduck_int64(q, 2) == 2000000 && bduck_double(q, 2) == 2e6);
    CHECK(bduck_int64(q, 3) == 0 && !bduck_is_null(q, 3) && !bduck_text(q, 3, NULL) && !bduck_text(q, 4, NULL));
    raw = bduck_text(q, 5, &n);
    CHECK(raw && n == 2 && !memcmp(raw, "\0\xfe", 3) && !strcmp(bduck_text(q, 6, NULL), "BLOB"));
    struct ArrowSchema types;
    CHECK(!bduck_schema(q, &types) && !strcmp(types.children[3]->format, "tin") && !strcmp(types.children[4]->format, "+m"));
    CHECK(types.children[4]->flags == 2 && types.children[4]->children[0]->flags == 0 && types.children[4]->children[0]->children[0]->flags == 0 && types.children[4]->children[0]->children[1]->flags == 2);
    types.release(&types);
    CHECK(!bduck_bind_blob(q, "1", NULL, 0) && bduck_next(q) == 1 && !bduck_is_null(q, 5) && !bduck_bind_blob(q, "1", NULL, 1) && bduck_next(q) == 1 && bduck_is_null(q, 5));
    bduck_finish(q);
    // DECIMALs beyond 64 bits: cut to what fits, as a whole number.
    FINE(db, bduck_prepare(db, "select 12345678901234567890123.75, -12345678901234567890123.75, 9223372036854775807.99, -4611686018427387904.5, -0.00000000000000000000000000000000000005, 99999999999999999999999999999999999999", &q));
    CHECK(bduck_next(q) == 1 && !strcmp(bduck_column_type(q, 0), "DECIMAL(25,2)"));
    CHECK(bduck_int64(q, 0) == INT64_MAX && bduck_int64(q, 1) == INT64_MIN && bduck_int64(q, 2) == INT64_MAX && bduck_int64(q, 3) == -4611686018427387904 && bduck_int64(q, 4) == 0);
    CHECK(bduck_double(q, 0) == 12345678901234567890123.75 && bduck_double(q, 1) == -12345678901234567890123.75 && bduck_double(q, 4) == -5e-38 && bduck_double(q, 5) == 1e38);
    bduck_finish(q);
    bduck_close(db);
}

static void parameters(void) {
    bduck *db;
    bduck_query *q;
    FINE(db, bduck_open(NULL, 0, &db));
    FINE(db, bduck_prepare(db, "select ? + $2, $name || '!', $name, ?::date, [$2]", &q));
    CHECK(bduck_parameters(q) == 3 && !strcmp(bduck_parameter_name(q, 0), "1") && !strcmp(bduck_parameter_name(q, 2), "name") && !bduck_parameter_name(q, 3));
    CHECK(bduck_next(q) == -1 && strstr(bduck_query_error(q), "no value"));
    CHECK(!bduck_bind_int64(q, "1", 40) && bduck_bind_int64(q, "3", 1) == -1 && strstr(bduck_query_error(q), "\"3\""));
    bduck_bind_as(q, "2", "DATE", "2026-01-01");
    bduck_bind_text(q, "name", "Ann's", 5);
    CHECK(bduck_next(q) == 1 && bduck_int64(q, 0) == 20454 + 40 && !strcmp(bduck_text(q, 1, NULL), "Ann's!"));
    bduck_bind_null(q, "name");
    bduck_bind_as(q, "2", "DATE", "no date");
    CHECK(bduck_next(q) == -1 && *bduck_query_error(q));
    bduck_bind_as(q, "2", "DATE", "1970-01-02");
    CHECK(bduck_next(q) == 1 && bduck_int64(q, 0) == 41 && bduck_is_null(q, 1));
    CHECK(!bduck_start(q) && bduck_next(q) == 1 && bduck_next(q) == 0);
    bduck_finish(q);
    CHECK(bduck_exec(db, "create view v as select ?") == -1 && bduck_exec(db, "select $a") == -1 && strstr(bduck_error(db), "no value"));
    FINE(db, bduck_exec(db, "create table t(a int, b varchar)"));
    FINE(db, bduck_prepare(db, "insert into t values (?, ?)", &q));
    for (int i = 0; i < 100; i++) { bduck_bind_int64(q, "1", i); bduck_bind_text(q, "2", "x", 1); CHECK(!bduck_start(q) && bduck_changed(q) == 1); }
    bduck_finish(q);
    CHECK(one(db, "select sum(a) from t") == 4950);
    CHECK(bduck_prepare(db, "selec ?", &q) == -1 && strstr(bduck_query_error(q), "selec"));
    CHECK(bduck_start(q) == -1 && bduck_next(q) == -1 && bduck_columns(q) == 0 && bduck_bind_null(q, "1") == -1 && strstr(bduck_query_error(q), "selec"));
    bduck_finish(q);
    CHECK(bduck_exec(db, "selec") == -1 && strstr(bduck_error(db), "selec") && !bduck_exec(db, "select 1") && !*bduck_error(db));
    bduck_close(db);
}

// A result that would not fit in memory comes while it is worked out.
static void streams(void) {
    bduck *db;
    bduck_query *q, *r;
    FINE(db, bduck_open(NULL, 0, &db));
    double t = now();
    FINE(db, bduck_prepare(db, "select range from range(20000000000)", &q));
    for (int64_t i = 0; i < 300000; i++) if (bduck_next(q) != 1 || bduck_int64(q, 0) != i) { CHECK(!"a row of a long result"); break; }
    bduck_finish(q);
    CHECK(now() - t < 5);
    // Another query does not wait until the first one is read, and does not disturb it.
    FINE(db, bduck_exec(db, "create table t as from range(3000000)"));
    FINE(db, bduck_prepare(db, "from t", &q));
    CHECK(bduck_next(q) == 1);
    CHECK(one(db, "select count(*) from t") == 3000000);
    FINE(db, bduck_exec(db, "delete from t"));
    int64_t sum = 0, rows = 1;
    while (bduck_next(q) == 1) { sum += bduck_int64(q, 0); rows++; }
    CHECK(rows == 3000000 && sum == 4499998500000 && one(db, "select count(*) from t") == 0);
    bduck_finish(q);
    // Leaving a result early does not harm the transaction.
    FINE(db, bduck_exec(db, "begin; insert into t values (7)"));
    FINE(db, bduck_prepare(db, "select * from range(100000000)", &r));
    CHECK(bduck_next(r) == 1);
    bduck_finish(r);
    FINE(db, bduck_exec(db, "commit"));
    CHECK(one(db, "select range from t") == 7);
    // An error can come late.
    FINE(db, bduck_prepare(db, "select case when range < 2900000 then 1 else cast('x' || range as int) end from range(3000000)", &q));
    int got;
    while ((got = bduck_next(q)) == 1) {}
    CHECK(got == -1 && strstr(bduck_query_error(q), "x29"));
    bduck_finish(q);
    bduck_close(db);
}

static void arrow(void) {
    bduck *db;
    bduck_query *q;
    struct ArrowArrayStream s;
    struct ArrowSchema schema;
    struct ArrowArray a, b;
    FINE(db, bduck_open(NULL, 0, &db));
    FINE(db, bduck_prepare(db, "select range as i, [range, null] as l, {'a': 'x' || range, 'b': [{'c': 1.5}]} as s from range(200000)", &q));
    CHECK(!bduck_stream(q, &s));
    bduck_finish(q);
    bduck_close(db);
    CHECK(!s.get_schema(&s, &schema) && schema.n_children == 3 && !strcmp(schema.children[0]->format, "l") && !strcmp(schema.children[1]->format, "+l") && !strcmp(schema.children[2]->children[1]->children[0]->children[0]->format, "d:2,1"));
    schema.release(&schema);
    CHECK(!schema.release);
    int64_t rows = 0;
    // The database is closed, so there are only the batches that were ready.
    if (!s.get_next(&s, &a) && a.release) {
        const int64_t *in = a.children[1]->children[0]->buffers[1];
        const int32_t *ends = a.children[1]->buffers[1];
        rows = a.length;
        CHECK(a.children[1]->children[0]->length == 2 * rows && a.children[1]->children[0]->null_count == rows && ends[rows] == 2 * rows && in[2 * (rows - 1)] == rows - 1);
        // A part can be taken out and freed on its own, as Arrow wants.
        b = *a.children[0];
        a.children[0]->release = NULL;
        a.release(&a);
        CHECK(((const int64_t *)b.buffers[1])[rows - 1] == rows - 1);
        b.release(&b);
    }
    CHECK(rows > 0);
    s.release(&s);
    CHECK(!s.release);
}

typedef struct { bduck *db; int what; } Job;

static void *work(void *p) {
    Job *j = p;
    char sql[100];
    if (j->what < 0) { usleep(300000); bduck_interrupt(j->db); return NULL; }
    for (int i = 0; i < 50; i++) {
        snprintf(sql, sizeof sql, "insert into t values (%d)", j->what * 1000 + i);
        FINE(j->db, bduck_exec(j->db, sql));
        CHECK(one(j->db, "select count(*) from t where a >= 0") > 0);
    }
    return NULL;
}

static void threads(void) {
    bduck *db;
    bduck_query *q;
    pthread_t t[8];
    Job jobs[8];
    FINE(db, bduck_open(NULL, 0, &db));
    FINE(db, bduck_exec(db, "create table t(a int)"));
    for (int i = 0; i < 8; i++) { jobs[i] = (Job){db, i}; pthread_create(&t[i], NULL, work, &jobs[i]); }
    for (int i = 0; i < 8; i++) pthread_join(t[i], NULL);
    CHECK(one(db, "select count(distinct a) from t") == 400);
    jobs[0].what = -1;
    double from = now();
    pthread_create(&t[0], NULL, work, &jobs[0]);
    CHECK(bduck_exec(db, "select count(*) from range(3000000) a, range(3000000) b where a.range + b.range = -1") == -1 && !strcmp(bduck_error(db), "Interrupted"));
    pthread_join(t[0], NULL);
    CHECK(now() - from < 3);
    bduck_interrupt(db);
    CHECK(one(db, "select 5") == 5);
    // Closing stops what runs, and the query says so.
    FINE(db, bduck_prepare(db, "select * from range(20000000000)", &q));
    CHECK(bduck_next(q) == 1);
    bduck_close(db);
    while (bduck_next(q) == 1) {}
    CHECK(bduck_start(q) == -1 && strstr(bduck_query_error(q), "closed"));
    bduck_finish(q);
}

// ---- Tables of the program

static _Atomic int alive;  // Arrays, schemas and streams that nobody has released yet.

typedef struct { struct ArrowArray *kids[2], kid[2]; const void *buffers[3][3]; int64_t *a; int32_t *ends; char *text; } Batch;
typedef struct { int batches, rows, next, fail; const char *format; } Source;

static void drop_schema(struct ArrowSchema *s) { alive--; if (s->children) { for (int i = 0; i < s->n_children; i++) { s->children[i]->release(s->children[i]); free(s->children[i]); } free(s->children); } s->release = NULL; }
static void drop_kid(struct ArrowArray *a) { a->release = NULL; }
static void drop_batch(struct ArrowArray *a) { Batch *b = a->private_data; alive--; memset(b->a, 255, 8 * (size_t)a->length); free(b->a); free(b->ends); free(b->text); free(b); a->release = NULL; }

static int get_schema(struct ArrowArrayStream *s, struct ArrowSchema *to) {
    const Source *x = s->private_data;
    memset(to, 0, sizeof *to);
    alive++;
    *to = (struct ArrowSchema){.format = "+s", .n_children = 2, .children = malloc(2 * sizeof(void *)), .release = drop_schema};
    for (int i = 0; i < 2; i++) {
        alive++;
        to->children[i] = malloc(sizeof(struct ArrowSchema));
        *to->children[i] = (struct ArrowSchema){.format = i ? "u" : x->format, .name = i ? "s" : "a", .flags = 2, .release = drop_schema};
    }
    return 0;
}

// Row i has the number i in "a", and i % 100 as text in "s".
static int get_next(struct ArrowArrayStream *s, struct ArrowArray *to) {
    Source *x = s->private_data;
    memset(to, 0, sizeof *to);
    if (x->next == x->fail) return 5;
    if (x->next == x->batches) return 0;
    int64_t n = x->rows, from = n * x->next++;
    Batch *b = calloc(1, sizeof *b);
    b->a = malloc(8 * (size_t)n); b->ends = malloc(4 * (size_t)(n + 1)); b->text = malloc(3 * (size_t)n);
    b->ends[0] = 0;
    for (int64_t i = 0; i < n; i++) { b->a[i] = from + i; b->ends[i + 1] = b->ends[i] + snprintf(b->text + b->ends[i], 3, "%d", (int)((from + i) % 100)); }
    b->buffers[0][1] = b->a; b->buffers[1][1] = b->ends; b->buffers[1][2] = b->text;
    for (int i = 0; i < 2; i++) { b->kid[i] = (struct ArrowArray){.length = n, .n_buffers = 2 + i, .buffers = b->buffers[i], .release = drop_kid}; b->kids[i] = &b->kid[i]; }
    *to = (struct ArrowArray){.length = n, .n_buffers = 1, .buffers = b->buffers[2], .n_children = 2, .children = b->kids, .release = drop_batch, .private_data = b};
    alive++;
    return 0;
}

static const char *last_error(struct ArrowArrayStream *s) { (void)s; return "the source is broken"; }
static void drop_source(struct ArrowArrayStream *s) { alive--; free(s->private_data); s->release = NULL; }

static struct ArrowArrayStream source(int batches, int rows, int fail, const char *format) {
    Source *x = malloc(sizeof *x);
    *x = (Source){batches, rows, 0, fail, format};
    alive++;
    return (struct ArrowArrayStream){get_schema, get_next, last_error, drop_source, x};
}

static bduck *shared_db;

static void *reader(void *p) {
    for (int i = 0; i < 60; i++) {
        bduck_query *q;
        CHECK(!bduck_prepare(shared_db, "select count(*), sum(a), count(distinct s), min(a) from big", &q));
        if (bduck_next(q) == 1) {
            int64_t n = bduck_int64(q, 0);
            CHECK(n % 1000 == 0 && bduck_int64(q, 1) == n * (n - 1) / 2 && bduck_int64(q, 2) == 100 && bduck_int64(q, 3) == 0);
        } else CHECK(!"rows");
        bduck_finish(q);
    }
    return p;
}

static void tables(void) {
    bduck *db;
    bduck_query *q;
    struct ArrowArrayStream s = source(5, 30000, -1, "l");
    FINE(db, bduck_open(NULL, 0, &db));
    FINE(db, bduck_register(db, "Birds", &s));
    CHECK(!s.release && alive == 8);
    CHECK(one(db, "select sum(a) from birds where s = '7'") == 1500 * 7 + 100LL * 1500 * 1499 / 2);
    FINE(db, bduck_exec(db, "create table copy as from birds"));
    CHECK(bduck_exec(db, "create table birds (a int)") == -1 && bduck_exec(db, "delete from birds") == -1 && strstr(bduck_error(db), "table of your program"));
    // What cannot be a table is released all the same, and what was there stays.
    s = source(5, 10, 3, "l");
    CHECK(bduck_register(db, "birds", &s) == -1 && strstr(bduck_error(db), "the source is broken") && !s.release && alive == 8);
    s = source(5, 10, -1, "d:50,2,256");
    CHECK(bduck_register(db, "birds", &s) == -1 && strstr(bduck_error(db), "more than 38 digits") && !s.release && alive == 8);
    s = source(5, 10, -1, "nonsense");
    CHECK(bduck_register(db, "birds", &s) == -1 && alive == 8);
    s = source(1, 10, -1, "l");
    CHECK(bduck_register(db, "copy", &s) == -1 && !s.release && bduck_register(db, "birds", &s) == -1 && bduck_register(db, "birds", NULL) == -1 && alive == 8);
    // Its place is taken while somebody reads it.
    FINE(db, bduck_prepare(db, "select a from birds order by a", &q));
    CHECK(bduck_next(q) == 1 && bduck_int64(q, 0) == 0);
    s = source(0, 0, -1, "l");
    FINE(db, bduck_register(db, "birds", &s));
    CHECK(one(db, "select count(*) from birds") == 0 && one(db, "select count(*) from copy") == 150000);
    int64_t n = 1;
    while (bduck_next(q) == 1) CHECK(bduck_int64(q, 0) == n++);
    CHECK(n == 150000);
    bduck_finish(q);
    FINE(db, bduck_unregister(db, "BIRDS"));
    FINE(db, bduck_unregister(db, "birds"));
    CHECK(alive == 0 && one(db, "select count(*) from birds") == -1);
    // A table for one query
    CHECK(!bduck_prepare(db, "with w as (from copy) select count(*) from w, theirs, THEIRS x, \"more\"", &q));
    CHECK(!strcmp(bduck_missing(q, 0), "theirs") && !strcmp(bduck_missing(q, 1), "more") && !bduck_missing(q, 2) && !bduck_missing(q, -1));
    CHECK(bduck_next(q) == -1 && strstr(bduck_query_error(q), "\"theirs\" does not exist"));
    bduck_finish(q);
    CHECK(!bduck_prepare(db, "select sum(a) from theirs where a > ?", &q));
    s = source(2, 10, -1, "l");
    CHECK(bduck_bind_table(q, "nobody", &s) == -1 && !s.release);
    for (int i = 0; i < 3; i++) {
        s = source(2, 10 * i, -1, "l");
        CHECK(!bduck_bind_table(q, "Theirs", &s) && !bduck_bind_int64(q, "1", 1) && !s.release);
        CHECK(bduck_next(q) == 1 && bduck_int64(q, 0) == (i ? 20 * i * (20 * i - 1) / 2 - 1 : 0));
        CHECK(one(db, "select count(*) from theirs") == -1);
    }
    CHECK(alive == 5);
    bduck_finish(q);
    CHECK(alive == 0);
    // Threads read it, and it changes all the time.
    pthread_t t[4];
    shared_db = db;
    s = source(1, 1000, -1, "l");
    FINE(db, bduck_register(db, "big", &s));
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, reader, NULL);
    for (int i = 0; i < 100; i++) { s = source(1 + i % 7, 1000 + 1000 * (i % 30), -1, "l"); FINE(db, bduck_register(db, "big", &s)); }
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    bduck_close(db);
    CHECK(alive == 0);
}

static void files(const char *folder) {
    bduck *db, *other;
    char path[1000], sql[1200];
    snprintf(path, sizeof path, "%s/a.db", folder);
    FINE(db, bduck_open(path, 0, &db));
    FINE(db, bduck_exec(db, "create table t as select 1 as a; insert into t values (2)"));
    FINE(other, bduck_open(path, 0, &other));
    FINE(other, bduck_exec(other, "insert into t values (5)"));
    CHECK(one(db, "select sum(a) from t") == 8);
    FINE(db, bduck_exec(db, "delete from t where a = 5"));
    CHECK(one(other, "select sum(a) from t") == 3);
    FINE(db, bduck_exec(db, "begin; insert into t values (5)"));
    CHECK(one(other, "select sum(a) from t") == 3 && bduck_exec(other, "set lock_timeout = '10ms'; insert into t values (6)") == -1);
    FINE(db, bduck_exec(db, "rollback"));
    bduck_close(other);
    FINE(db, bduck_exec(db, "begin; insert into t values (3)"));
    bduck_close(db);
    FINE(db, bduck_open(path, BDUCK_READONLY, &db));
    CHECK(one(db, "select sum(a) from t") == 3 && bduck_exec(db, "insert into t values (4)") == -1);
    FINE(other, bduck_open(path, BDUCK_READONLY, &other));
    CHECK(one(other, "select count(*) from t") == 2);
    bduck_close(other);
    bduck_close(db);
    CHECK(bduck_open("/no/such/folder/a.db", BDUCK_READONLY, &db) == -1 && *bduck_error(db));
    bduck_close(db);
    FINE(db, bduck_open(path, 0, &db));
    snprintf(sql, sizeof sql, "checkpoint; copy t to '%s/t.parquet'; set memory_limit = '10MB'", folder);
    FINE(db, bduck_exec(db, sql));
    bduck_query *q;
    FINE(db, bduck_prepare(db, "select sum(a) from read_parquet(?)", &q));
    snprintf(sql, sizeof sql, "%s/t.parquet", folder);
    bduck_bind_text(q, "1", sql, strlen(sql));
    CHECK(bduck_next(q) == 1 && bduck_int64(q, 0) == 3);
    bduck_finish(q);
    bduck_close(db);
    bduck_close(NULL);
    bduck_finish(NULL);
}

int main(int n, char **args) {
    CHECK(strlen(bduck_version()) >= 5);
    values();
    parameters();
    streams();
    arrow();
    threads();
    tables();
    files(n > 1 ? args[1] : ".");
    printf("%d of %d checks passed\n", checks - bad, checks);
    return bad > 0;
}
