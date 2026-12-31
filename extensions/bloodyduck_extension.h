/* Write extensions for BloodyDuck in C or C++. This one file is all it takes, and it needs nothing but the C library.

    #include "bloodyduck_extension.h"

    static void add_one(bdx_call *c) {
        for (uint64_t i = 0; i < bdx_rows(c); i++) bdx_put_int(c, 0, bdx_int(c, 0, i) + 1);
    }

    int main(void) {
        bdx_extension *x = bdx_new("numbers", "1.0", "Adds one");
        bdx_function *f = bdx_add(x, "add_one", "BIGINT", add_one, "The next number");
        bdx_param(f, "n", "BIGINT", NULL);
        return bdx_run(x);
    }

Then, in a shell:   cc -O2 -o numbers numbers.c
and in BloodyDuck:  LOAD './numbers'; SELECT add_one(41);

docs/EXTENSIONS.md says more. https://github.com/KartikBazzad/bloodyduck */
#ifndef BLOODYDUCK_EXTENSION_H
#define BLOODYDUCK_EXTENSION_H

#include <errno.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "bloodyduck_extension.h needs a computer that stores the lowest byte first"
#endif
#if defined(__GNUC__)
#define BDX_FN static __attribute__((unused))
#define BDX_TEXT __attribute__((unused, format(printf, 2, 3)))
#else
#define BDX_FN static
#define BDX_TEXT
#endif

typedef struct { uint8_t *p; uint64_t len, room; } bdx_buffer;
typedef struct bdx_call bdx_call;
typedef struct { char *name, *type, *given; } bdx_parameter;

/* A function for values has `run`. One for FROM has `open`, `read` and `close`. */
typedef struct bdx_function {
    char *name, *about, *type;
    uint64_t flags, nparams, nendings;
    bdx_parameter *params;
    char **endings;
    void (*run)(bdx_call *), (*open)(bdx_call *), (*read)(bdx_call *, void *), (*close)(void *);
    struct bdx_function *next;
} bdx_function;

typedef struct { char *name, *version, *about; bdx_function *first, *last; uint64_t count; int out; } bdx_extension;

typedef struct { const char *type; uint64_t type_len, kind; const uint8_t *valid; const void *data; const char *bytes; } bdx_argument;
typedef struct { char *name, *type; uint64_t kind, rows; int wanted, nulls; bdx_buffer valid, data, bytes; } bdx_column;

struct bdx_call {
    uint64_t rows, nargs, ncols, most, given, estimate;
    bdx_argument *args;
    bdx_column *cols;
    void *state;
    char error[1000];
};

/* ---- what a function gets ---- */

/* How many rows there are. A function in FROM has one in `open`. */
BDX_FN uint64_t bdx_rows(const bdx_call *c) { return c->rows; }
BDX_FN uint64_t bdx_args(const bdx_call *c) { return c->nargs; }
/* Whether argument `k` has the type, such as "DOUBLE". For parameters of the type ANY. */
BDX_FN int bdx_is(const bdx_call *c, uint64_t k, const char *type) { return strlen(type) == c->args[k].type_len && memcmp(type, c->args[k].type, c->args[k].type_len) == 0; }
/* Only functions with bdx_wants_nulls(), and those in FROM, ever see NULL. */
BDX_FN int bdx_is_null(const bdx_call *c, uint64_t k, uint64_t row) { return c->args[k].valid && !c->args[k].valid[row]; }
/* Integers. A DATE is the number of days since 1970, TIME and TIMESTAMP are microseconds. */
BDX_FN int64_t bdx_int(const bdx_call *c, uint64_t k, uint64_t row) { return ((const int64_t *)c->args[k].data)[row]; }
BDX_FN double bdx_double(const bdx_call *c, uint64_t k, uint64_t row) { return ((const double *)c->args[k].data)[row]; }
BDX_FN int bdx_bool(const bdx_call *c, uint64_t k, uint64_t row) { return ((const uint8_t *)c->args[k].data)[row]; }
/* VARCHAR in UTF-8, and BLOB. There is no 0 behind it. DECIMAL and INTERVAL are text too, and a list, struct or map is JSON. */
BDX_FN const char *bdx_text(const bdx_call *c, uint64_t k, uint64_t row, uint64_t *len) {
    const uint64_t *ends = (const uint64_t *)c->args[k].data;
    *len = ends[row + 1] - ends[row];
    return c->args[k].bytes + ends[row];
}
/* The same as a string of C, to be freed. */
BDX_FN char *bdx_string(const bdx_call *c, uint64_t k, uint64_t row) {
    uint64_t n;
    const char *p = bdx_text(c, k, row, &n);
    char *s = (char *)malloc(n + 1);
    if (!s) exit(1);
    memcpy(s, p, n);
    s[n] = 0;
    return s;
}

/* ---- what it gives ----
   One value for each row, in their order. A function for values has only column 0. */

BDX_FN void bdx_add_bytes(bdx_buffer *b, const void *p, uint64_t n) {
    if (b->len + n > b->room) {
        b->room = (b->len + n) * 2 + 64;
        b->p = (uint8_t *)realloc(b->p, b->room);
        if (!b->p) { fprintf(stderr, "there is not enough memory\n"); exit(1); }
    }
    if (n) memcpy(b->p + b->len, p, n);
    b->len += n;
}
BDX_FN void bdx_add_number(bdx_buffer *b, uint64_t x) { bdx_add_bytes(b, &x, 8); }
BDX_FN void bdx_fill_up(bdx_buffer *b) { static const char zeros[8] = {0}; if (b->len % 8) bdx_add_bytes(b, zeros, 8 - b->len % 8); }
BDX_FN void bdx_add_text(bdx_buffer *b, const char *s, uint64_t n) { bdx_add_number(b, n); bdx_add_bytes(b, s, n); bdx_fill_up(b); }

/* The statement fails with this message. */
BDX_TEXT static void bdx_fail(bdx_call *c, const char *message, ...) {
    va_list a;
    va_start(a, message);
    vsnprintf(c->error, sizeof c->error, message, a);
    va_end(a);
    if (!c->error[0]) strcpy(c->error, "the function has failed");
}

/* Whether the query needs column `k`. Values for others are thrown away. */
BDX_FN int bdx_wants(const bdx_call *c, uint64_t k) { return k < c->ncols && c->cols[k].wanted; }

BDX_FN bdx_column *bdx_next(bdx_call *c, uint64_t k, uint64_t kind, uint64_t other) {
    if (k >= c->ncols) { bdx_fail(c, "there is no column %llu", (unsigned long long)k); return NULL; }
    if (!c->cols[k].wanted) return NULL;
    if (kind && c->cols[k].kind != kind && c->cols[k].kind != other) { bdx_fail(c, "a value for %s is of another type", c->cols[k].type); return NULL; }
    uint8_t ok = kind != 0;
    bdx_add_bytes(&c->cols[k].valid, &ok, 1);
    c->cols[k].rows++;
    return &c->cols[k];
}
BDX_FN void bdx_put_int(bdx_call *c, uint64_t k, int64_t x) { bdx_column *o = bdx_next(c, k, 2, 2); if (o) bdx_add_bytes(&o->data, &x, 8); }
BDX_FN void bdx_put_double(bdx_call *c, uint64_t k, double x) { bdx_column *o = bdx_next(c, k, 3, 3); if (o) bdx_add_bytes(&o->data, &x, 8); }
BDX_FN void bdx_put_bool(bdx_call *c, uint64_t k, int x) { uint8_t b = x != 0; bdx_column *o = bdx_next(c, k, 1, 1); if (o) bdx_add_bytes(&o->data, &b, 1); }
/* For everything that is not a number or a BOOLEAN: UTF-8, or the bytes of a BLOB. */
BDX_FN void bdx_put_text(bdx_call *c, uint64_t k, const char *s, uint64_t len) {
    bdx_column *o = bdx_next(c, k, 4, 5);
    if (o) { bdx_add_bytes(&o->bytes, s, len); bdx_add_number(&o->data, o->bytes.len); }
}
BDX_FN void bdx_put_string(bdx_call *c, uint64_t k, const char *s) { bdx_put_text(c, k, s, strlen(s)); }
BDX_FN void bdx_put_null(bdx_call *c, uint64_t k) {
    bdx_column *o = bdx_next(c, k, 0, 0);
    if (!o) return;
    o->nulls = 1;
    if (o->kind >= 4) bdx_add_number(&o->data, o->bytes.len);
    else if (o->kind == 1) { uint8_t b = 0; bdx_add_bytes(&o->data, &b, 1); }
    else bdx_add_number(&o->data, 0);
}

/* ---- functions in FROM ----
   `open` looks at the arguments, says which columns there are, and keeps what `read` needs. `read` puts some rows, each
   with bdx_end_row() after it, while there is bdx_room(). It is called again until it puts none. Then, or sooner if
   nobody needs more, comes `close`. */

BDX_FN uint64_t bdx_kind(const char *t) {
    static const char *text[] = {"VARCHAR", "TEXT", "STRING", "CHAR", "DECIMAL", "NUMERIC", "INTERVAL", "JSON", "STRUCT", "MAP", 0};
    static const char *bytes[] = {"BLOB", "BYTEA", "BINARY", "VARBINARY", 0};
    static const char *real[] = {"DOUBLE", "FLOAT", "REAL", 0};
    char up[16];
    uint64_t i, n = strlen(t);
    for (i = 0; i < 15 && t[i]; i++) up[i] = t[i] >= 'a' && t[i] <= 'z' ? (char)(t[i] - 32) : t[i];
    up[i] = 0;
    if (n && t[n - 1] == ']') return 4;
    for (i = 0; text[i]; i++) if (!strncmp(up, text[i], strlen(text[i]))) return 4;
    for (i = 0; bytes[i]; i++) if (!strncmp(up, bytes[i], strlen(bytes[i]))) return 5;
    for (i = 0; real[i]; i++) if (!strncmp(up, real[i], strlen(real[i]))) return 3;
    return strncmp(up, "BOOL", 4) ? 2 : 1;
}
BDX_FN char *bdx_copy(const char *s) {
    char *p = (char *)malloc(strlen(s ? s : "") + 1);
    if (!p) exit(1);
    return strcpy(p, s ? s : "");
}
BDX_FN void bdx_column_is(bdx_call *c, const char *name, const char *type) {
    c->cols = (bdx_column *)realloc(c->cols, (c->ncols + 1) * sizeof *c->cols);
    if (!c->cols) exit(1);
    bdx_column *o = &c->cols[c->ncols++];
    memset(o, 0, sizeof *o);
    o->name = bdx_copy(name);
    o->type = bdx_copy(type);
    o->kind = bdx_kind(type);
}
BDX_FN void bdx_keep(bdx_call *c, void *state) { c->state = state; }
/* About how many rows there will be. It helps to plan joins. */
BDX_FN void bdx_expect(bdx_call *c, uint64_t rows) { c->estimate = rows; }
BDX_FN int bdx_room(const bdx_call *c) { return c->given < c->most && !c->error[0]; }
BDX_FN void bdx_end_row(bdx_call *c) { c->given++; }

/* ---- what there is ---- */

BDX_FN bdx_extension *bdx_new(const char *name, const char *version, const char *about) {
    bdx_extension *x = (bdx_extension *)calloc(1, sizeof *x);
    if (!x) exit(1);
    x->name = bdx_copy(name); x->version = bdx_copy(version); x->about = bdx_copy(about);
    return x;
}
BDX_FN bdx_function *bdx_enlist(bdx_extension *x, const char *name, const char *type, const char *about) {
    bdx_function *f = (bdx_function *)calloc(1, sizeof *f);
    if (!f) exit(1);
    f->name = bdx_copy(name); f->type = bdx_copy(type); f->about = bdx_copy(about);
    if (x->last) x->last->next = f; else x->first = f;
    x->last = f;
    x->count++;
    return f;
}
/* A function that gives a value of the type for each row. */
BDX_FN bdx_function *bdx_add(bdx_extension *x, const char *name, const char *type, void (*run)(bdx_call *), const char *about) {
    bdx_function *f = bdx_enlist(x, name, type, about);
    f->run = run;
    return f;
}
/* A function for FROM. `close` can be NULL. */
BDX_FN bdx_function *bdx_add_table(bdx_extension *x, const char *name, void (*open)(bdx_call *), void (*read)(bdx_call *, void *), void (*close)(void *), const char *about) {
    bdx_function *f = bdx_enlist(x, name, "", about);
    f->open = open; f->read = read; f->close = close; f->flags = 1;
    return f;
}
/* The next parameter. `given` is its default in SQL, such as "0" or "'x'", or NULL if there has to be a value. */
BDX_FN void bdx_param(bdx_function *f, const char *name, const char *type, const char *given) {
    f->params = (bdx_parameter *)realloc(f->params, (f->nparams + 1) * sizeof *f->params);
    if (!f->params) exit(1);
    bdx_parameter p = {bdx_copy(name), bdx_copy(type), given ? bdx_copy(given) : NULL};
    f->params[f->nparams++] = p;
}
/* The last parameter can be there any number of times. */
BDX_FN void bdx_repeats(bdx_function *f) { f->flags |= 8; }
/* The result can be another one each time, as with random(). */
BDX_FN void bdx_is_volatile(bdx_function *f) { f->flags |= 2; }
/* It is called for NULL too. Otherwise the result is NULL when an argument is. */
BDX_FN void bdx_wants_nulls(bdx_function *f) { f->flags |= 4; }
/* FROM 'file.xyz' calls it too, with the path as the first argument, if the ending is ".xyz". */
BDX_FN void bdx_reads(bdx_function *f, const char *ending) {
    f->endings = (char **)realloc(f->endings, (f->nendings + 1) * sizeof *f->endings);
    if (!f->endings) exit(1);
    f->endings[f->nendings++] = bdx_copy(ending);
}

/* ---- the messages ---- */

typedef struct { const uint8_t *p; uint64_t at, len; } bdx_mail;

BDX_FN const uint8_t *bdx_take(bdx_mail *m, uint64_t n) {
    uint64_t left = m->len - m->at;
    if (n > left) { fprintf(stderr, "a message is not complete\n"); exit(1); }
    const uint8_t *p = m->p + m->at;
    n = (n + 7) / 8 * 8;
    m->at += n < left ? n : left;
    return p;
}
BDX_FN uint64_t bdx_number(bdx_mail *m) { uint64_t x; memcpy(&x, bdx_take(m, 8), 8); return x; }

BDX_FN int bdx_whole(int fd, uint8_t *p, uint64_t n, int writing) {
    while (n) {
        size_t most = n > (1u << 30) ? (1u << 30) : (size_t)n;
        ssize_t k = writing ? write(fd, p, most) : read(fd, p, most);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0) return 0;
        p += k;
        n -= (uint64_t)k;
    }
    return 1;
}

BDX_FN void bdx_take_args(bdx_call *c, bdx_mail *m) {
    c->nargs = bdx_number(m);
    c->args = (bdx_argument *)calloc(c->nargs + 1, sizeof *c->args);
    if (!c->args) exit(1);
    for (uint64_t k = 0; k < c->nargs; k++) {
        bdx_argument *a = &c->args[k];
        a->type_len = bdx_number(m);
        a->type = (const char *)bdx_take(m, a->type_len);
        a->kind = bdx_number(m);
        if (bdx_number(m)) a->valid = bdx_take(m, c->rows);
        if (a->kind == 1) a->data = bdx_take(m, c->rows);
        else if (a->kind < 4) a->data = bdx_take(m, c->rows * 8);
        else {
            a->data = bdx_take(m, (c->rows + 1) * 8);
            a->bytes = (const char *)bdx_take(m, ((const uint64_t *)a->data)[c->rows]);
        }
    }
}
BDX_FN void bdx_ready(bdx_column *o) {
    o->rows = 0; o->nulls = 0; o->valid.len = o->data.len = o->bytes.len = 0;
    if (o->kind >= 4) bdx_add_number(&o->data, 0);
}
BDX_FN void bdx_add_column(bdx_buffer *b, bdx_column *o) {
    bdx_add_text(b, o->type, strlen(o->type));
    bdx_add_number(b, o->kind);
    bdx_add_number(b, (uint64_t)o->nulls);
    if (o->nulls) { bdx_add_bytes(b, o->valid.p, o->valid.len); bdx_fill_up(b); }
    bdx_add_bytes(b, o->data.p, o->data.len);
    bdx_fill_up(b);
    if (o->kind >= 4) { bdx_add_bytes(b, o->bytes.p, o->bytes.len); bdx_fill_up(b); }
}
BDX_FN void bdx_drop_columns(bdx_call *c) {
    for (uint64_t k = 0; k < c->ncols; k++) { bdx_column *o = &c->cols[k]; free(o->name); free(o->type); free(o->valid.p); free(o->data.p); free(o->bytes.p); }
    free(c->cols);
    c->cols = NULL;
    c->ncols = 0;
}
BDX_FN void bdx_describe(bdx_extension *x, bdx_buffer *b) {
    bdx_add_number(b, 1);
    bdx_add_text(b, x->name, strlen(x->name));
    bdx_add_text(b, x->version, strlen(x->version));
    bdx_add_text(b, x->about, strlen(x->about));
    bdx_add_number(b, x->count);
    for (bdx_function *f = x->first; f; f = f->next) {
        bdx_add_text(b, f->name, strlen(f->name));
        bdx_add_text(b, f->about, strlen(f->about));
        bdx_add_number(b, f->flags);
        bdx_add_text(b, f->type, strlen(f->type));
        bdx_add_number(b, f->nparams);
        for (uint64_t i = 0; i < f->nparams; i++) {
            bdx_add_text(b, f->params[i].name, strlen(f->params[i].name));
            bdx_add_text(b, f->params[i].type, strlen(f->params[i].type));
            bdx_add_number(b, f->params[i].given != NULL);
            if (f->params[i].given) bdx_add_text(b, f->params[i].given, strlen(f->params[i].given));
        }
        bdx_add_number(b, f->nendings);
        for (uint64_t i = 0; i < f->nendings; i++) bdx_add_text(b, f->endings[i], strlen(f->endings[i]));
    }
}

/* Answers BloodyDuck until it has no more questions. */
BDX_FN int bdx_run(bdx_extension *x) {
    static bdx_call table;       /* what is open in FROM */
    bdx_function *from = NULL;
    bdx_buffer out = {0, 0, 0};
    uint8_t head[16], *body = NULL;
    uint64_t room = 0;
    if (isatty(0)) { printf("This is %s, an extension for BloodyDuck. Use it there with LOAD.\n", x->name); return 0; }
    /* What printf() writes must not get between the messages. */
    x->out = dup(1);
    if (x->out < 0 || dup2(2, 1) < 0) return 1;
    while (bdx_whole(0, head, 16, 0)) {
        uint32_t kind;
        bdx_mail m = {NULL, 0, 0};
        static bdx_call c;
        memset(&c, 0, sizeof c);
        memcpy(&kind, head + 4, 4);
        memcpy(&m.len, head + 8, 8);
        if (memcmp(head, "BDUX", 4)) return 1;
        if (m.len > room) { free(body); room = m.len; body = (uint8_t *)malloc(room); if (!body) return 1; }
        if (!bdx_whole(0, body, m.len, 0)) return 0;
        m.p = body;
        out.len = 0;
        bdx_add_bytes(&out, head, 16);
        char *error = c.error;
        bdx_function *f = NULL;
        if (kind == 2 || kind == 3) {
            uint64_t n = bdx_number(&m);
            const char *name = (const char *)bdx_take(&m, n);
            for (f = x->first; f; f = f->next) if (strlen(f->name) == n && !memcmp(f->name, name, n)) break;
            c.rows = kind == 2 ? bdx_number(&m) : 1;
            bdx_take_args(&c, &m);
            if (!f || !(kind == 2 ? f->run != NULL : f->open != NULL)) { bdx_fail(&c, "there is no such function"); kind = 0; }
        }
        if (kind == 1) { bdx_describe(x, &out); kind = 101; }
        else if (kind == 2) {
            bdx_column_is(&c, "", f->type);
            c.cols[0].wanted = 1;
            bdx_ready(c.cols);
            f->run(&c);
            if (!c.error[0] && c.cols[0].rows != c.rows) bdx_fail(&c, "%s() got %llu rows and gave %llu values", f->name, (unsigned long long)c.rows, (unsigned long long)c.cols[0].rows);
            bdx_add_number(&out, c.rows);
            bdx_add_column(&out, c.cols);
            bdx_drop_columns(&c);
            kind = 102;
        } else if (kind == 3) {
            f->open(&c);
            bdx_add_number(&out, c.ncols);
            for (uint64_t k = 0; k < c.ncols; k++) { bdx_add_text(&out, c.cols[k].name, strlen(c.cols[k].name)); bdx_add_text(&out, c.cols[k].type, strlen(c.cols[k].type)); }
            bdx_add_number(&out, c.estimate);
            if (c.error[0]) { if (f->close && c.state) f->close(c.state); bdx_drop_columns(&c); }
            else {
                bdx_drop_columns(&table);
                table = c;
                table.args = NULL;
                table.nargs = 0;
                from = f;
            }
            kind = 103;
        } else if (kind == 4 && from) {
            table.most = bdx_number(&m);
            table.given = 0;
            table.error[0] = 0;
            uint64_t n = bdx_number(&m);
            const uint64_t *want = (const uint64_t *)bdx_take(&m, n * 8);
            for (uint64_t k = 0; k < table.ncols; k++) { table.cols[k].wanted = 0; bdx_ready(&table.cols[k]); }
            for (uint64_t i = 0; i < n; i++) if (want[i] < table.ncols) table.cols[want[i]].wanted = 1;
            from->read(&table, table.state);
            error = table.error;
            bdx_add_number(&out, table.given);
            for (uint64_t i = 0; i < n && !error[0]; i++) {
                if (want[i] >= table.ncols || table.cols[want[i]].rows != table.given) { bdx_fail(&table, "%s() gave %llu rows, and another number of values for a column", from->name, (unsigned long long)table.given); break; }
                if (table.given) bdx_add_column(&out, &table.cols[want[i]]);
            }
            kind = 104;
            if (error[0] || !table.given) { if (from->close) from->close(table.state); from = NULL; }
        } else if (kind == 5) {
            if (from && from->close) from->close(table.state);
            from = NULL;
            kind = 105;
        } else if (!c.error[0]) bdx_fail(&c, "there is nothing to read");
        if (error[0]) { kind = 199; out.len = 16; bdx_add_text(&out, error, strlen(error)); }
        memcpy(out.p + 4, &kind, 4);
        uint64_t size = out.len - 16;
        memcpy(out.p + 8, &size, 8);
        if (!bdx_whole(x->out, out.p, out.len, 1)) return 0;
        free(c.args);
    }
    return 0;
}
#endif
