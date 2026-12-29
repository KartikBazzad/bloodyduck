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

static void files(const char *folder) {
    bduck *db, *other;
    char path[1000], sql[1200];
    snprintf(path, sizeof path, "%s/a.db", folder);
    FINE(db, bduck_open(path, 0, &db));
    FINE(db, bduck_exec(db, "create table t as select 1 as a; insert into t values (2)"));
    CHECK(bduck_open(path, 0, &other) == -1 && *bduck_error(other));
    CHECK(bduck_exec(other, "select 1") == -1);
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
    files(n > 1 ? args[1] : ".");
    printf("%d of %d checks passed\n", checks - bad, checks);
    return bad > 0;
}
