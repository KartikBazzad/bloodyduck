// The C side of the library. Each database has a thread that stays in the engine, see src/library.blood. The functions
// of bloodyduck.h hand it a request and wait. The engine calls back the bduck_client_* functions for what
// the request says, and to hand over the rows, which wait here in batches until somebody takes them.
#define BDUCK_API __attribute__((visibility("default")))
#include "bloodyduck.h"
#include "given.h"

#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>

#ifndef BDUCK_VERSION
#define BDUCK_VERSION "unknown"
#endif

// The engine stops working ahead with this many batches, or bytes in them.
#define MOST_BATCHES 8
#define MOST_BYTES (256u << 20)
// When somebody else wants the database, the rest of a result waits here, unless it is more than this.
#define MOST_LEFT (1024u << 20)
// The engine works with nested queries of a depth that the stack of a main thread has room for.
#define STACK (64u << 20)

// From the engine, and what Blood adds to it: a bug ends the call instead of the program.
extern int32_t bduck_serve(uint64_t at);
extern int32_t blood_thread_enter(void);
extern void blood_thread_leave(void);
extern const char *blood_last_trap_msg(void);

// The browser's version of the engine is in the same package and wants these. Nothing here calls it.
void bduck_emit(uint32_t kind, const uint8_t *b, size_t n) { (void)kind; (void)b; (void)n; }
double bduck_clock(void) { return 0; }

enum { CLOSE = 0, LOOK = 1, RUN = 2, ADD = 3, TAKE_BACK = 4 };
enum { IS_NULL, IS_BOOL, IS_INT, IS_REAL, IS_TEXT, IS_CAST, IS_BLOB };

typedef struct {
    char *name, *type, *text;
    size_t size;
    int kind;
    int64_t number;
    double real;
} Value;

typedef struct Field {
    char *name, *format, *type;
    uint32_t kids;
} Field;

// A table that the program has handed in.
typedef struct Table {
    char *name;
    Given *given;
    struct Table *next;
    // What came of the wish to add it or to take it back.
    int done;
    char *why;
} Table;

typedef struct Batch {
    struct ArrowArray array;
    size_t bytes;
    struct Batch *next;
} Batch;

struct bduck {
    pthread_mutex_t lock;
    pthread_cond_t engine, client;
    pthread_t thread;
    int refs, started, closed, gone;
    char *path;
    unsigned flags;
    int stop[2], stopping;
    // What the engine should do, or does. `busy` from when it is asked for until it is done.
    int busy, asked, opening;
    int waiting;
    bduck_query *now;
    // The tables that stay, those that nobody reads any more, and the one that is being added or taken back.
    Table *tables, *old, *change;
    char *error;
    // The array that is being handed over: the ones around it, and how many are missing in each.
    struct ArrowArray *root, *open[256];
    int64_t left[256];
    int deep, buffer, broke;
    size_t bytes;
};

struct bduck_query {
    bduck *db;
    int refs;
    char *sql, *error;
    Value *values;
    int count;
    // Tables that it reads and the database does not have, and the ones that came for them.
    char **missing;
    int all_missing;
    Table *tables;
    // 0 before the first run, 1 while the engine works on it, 2 afterwards.
    int state, cancel, failed;
    // It is not SQL, so it can never run.
    int unfit;
    // It was stopped because too much of its result was left.
    int left;
    int64_t changed;
    Field *fields;
    int all_fields, columns, *tops;
    Batch *first, *last;
    int batches;
    size_t bytes;
    // The batch that bduck_next() is in.
    struct ArrowArray row_of;
    int64_t row;
    char *text;
    size_t text_room;
};

static char *copy(const char *s, size_t n) {
    char *p = malloc(n + 1);
    if (p) { if (n) memcpy(p, s, n); p[n] = 0; }
    return p;
}

static void say(char **to, const char *why) { free(*to); *to = why && *why ? copy(why, strlen(why)) : NULL; }

static void drop_tables(Table **all) {
    while (*all) {
        Table *t = *all;
        *all = t->next;
        given_free(t->given);
        free(t->name);
        free(t->why);
        free(t);
    }
}

// ---- Arrow

typedef struct { void *buffers[3]; struct ArrowArray *kids; struct ArrowArray **list; } Owned;

static void release_array(struct ArrowArray *a) {
    Owned *o = a->private_data;
    for (int64_t i = 0; i < a->n_children; i++) if (a->children[i]->release) a->children[i]->release(a->children[i]);
    for (int i = 0; i < 3; i++) free(o->buffers[i]);
    free(o->kids);
    free(o->list);
    free(o);
    a->release = NULL;
}

static void release_schema(struct ArrowSchema *s) {
    for (int64_t i = 0; i < s->n_children; i++) if (s->children[i]->release) s->children[i]->release(s->children[i]);
    if (s->n_children) free(s->children[0]);
    free(s->children);
    free((void *)s->format);
    free((void *)s->name);
    s->release = NULL;
}

static int make_schema(struct ArrowSchema *out, const char *format, const char *name, int64_t kids) {
    memset(out, 0, sizeof *out);
    out->format = copy(format, strlen(format));
    out->name = copy(name, strlen(name));
    out->flags = ARROW_FLAG_NULLABLE;
    out->release = release_schema;
    struct ArrowSchema *all = kids ? calloc((size_t)kids, sizeof *all) : NULL;
    out->children = kids ? calloc((size_t)kids, sizeof *out->children) : NULL;
    if (!out->format || !out->name || (kids && (!all || !out->children))) { free(all); out->n_children = 0; release_schema(out); return -1; }
    out->n_children = kids;
    for (int64_t i = 0; i < kids; i++) out->children[i] = &all[i];
    return 0;
}

// Fields come before the ones inside them.
static int fill_schema(struct ArrowSchema *out, const Field *f, int *at) {
    const Field *me = &f[(*at)++];
    if (make_schema(out, me->format, me->name, me->kids)) return -1;
    for (uint32_t i = 0; i < me->kids; i++) if (fill_schema(out->children[i], f, at)) { release_schema(out); return -1; }
    // An entry of a map and its key are never null.
    if (!strcmp(me->format, "+m")) out->children[0]->flags = out->children[0]->children[0]->flags = 0;
    return 0;
}

// ---- What the engine calls. Only its own thread does, in the order of src/library.blood.

static bduck *of(uint64_t at) { return (bduck *)(uintptr_t)at; }

static void drain(bduck *db) {
    char b[16];
    while (db->stopping > 0 && read(db->stop[0], b, sizeof b) > 0) {}
    db->stopping = 0;
}

static void drop_rows(bduck_query *q) {
    while (q->first) {
        Batch *b = q->first;
        q->first = b->next;
        if (b->array.release) b->array.release(&b->array);
        free(b);
    }
    q->last = NULL;
    q->batches = 0;
    q->bytes = 0;
}

static void drop_fields(bduck_query *q) {
    for (int i = 0; i < q->all_fields; i++) { free(q->fields[i].name); free(q->fields[i].format); free(q->fields[i].type); }
    free(q->fields);
    free(q->tops);
    q->fields = NULL;
    q->tops = NULL;
    q->all_fields = q->columns = 0;
}

int32_t bduck_client_wait(uint64_t at) {
    bduck *db = of(at);
    pthread_mutex_lock(&db->lock);
    while (!db->busy && !db->closed) pthread_cond_wait(&db->engine, &db->lock);
    int32_t what = db->busy ? db->asked : CLOSE;
    pthread_mutex_unlock(&db->lock);
    return what;
}

static const Value *value_of(uint64_t at, uint32_t part) { return &of(at)->now->values[(part - 1) / 3]; }

static const char *part_of(uint64_t at, uint32_t part, size_t *n) {
    bduck *db = of(at);
    const char *s;
    if (part == 0) s = db->opening ? db->path : db->now->sql;
    else {
        const Value *v = value_of(at, part);
        if ((part - 1) % 3 == 2) { *n = v->text ? v->size : 0; return v->text; }
        s = (part - 1) % 3 == 0 ? v->name : v->type;
    }
    *n = s ? strlen(s) : 0;
    return s;
}

uint32_t bduck_client_parts(uint64_t at) { bduck *db = of(at); return db->opening ? 1 : 1 + 3 * (uint32_t)db->now->count; }
uint64_t bduck_client_size(uint64_t at, uint32_t part) { size_t n; part_of(at, part, &n); return n; }
void bduck_client_take(uint64_t at, uint32_t part, uint8_t *into, size_t room) {
    size_t n;
    const char *s = part_of(at, part, &n);
    if (n <= room && n) memcpy(into, s, n);
}
int32_t bduck_client_kind(uint64_t at, uint32_t part) { return value_of(at, part)->kind; }
int64_t bduck_client_number(uint64_t at, uint32_t part) { return value_of(at, part)->number; }
double bduck_client_real(uint64_t at, uint32_t part) { return value_of(at, part)->real; }
uint32_t bduck_client_flags(uint64_t at) { return of(at)->flags; }
int32_t bduck_client_stop_fd(uint64_t at) { return of(at)->stop[0]; }

// The tables of a request: the one to add, or those that came with the query.
static const Table *table_of(uint64_t at, uint64_t i) {
    const bduck *db = of(at);
    const Table *t = db->change ? db->change : db->now ? db->now->tables : NULL;
    while (t && i--) t = t->next;
    return t;
}
uint64_t bduck_client_tables(uint64_t at) { uint64_t n = 0; while (table_of(at, n)) n++; return n; }
uint64_t bduck_client_table(uint64_t at, uint64_t i) { return (uint64_t)(uintptr_t)table_of(at, i)->given; }
uint64_t bduck_client_table_name_size(uint64_t at, uint64_t i) { return strlen(table_of(at, i)->name); }
void bduck_client_table_name(uint64_t at, uint64_t i, uint8_t *into, size_t n) { memcpy(into, table_of(at, i)->name, n); }

// The arrays are freed by the thread that asked for the change, and not here: they may belong to a language that has rules
// about threads.
void bduck_client_let_go(uint64_t at, uint64_t given) {
    bduck *db = of(at);
    for (Table **p = &db->tables; *p; p = &(*p)->next) if ((*p)->given == (Given *)(uintptr_t)given) {
        Table *t = *p;
        *p = t->next;
        t->next = db->old;
        db->old = t;
        return;
    }
}

void bduck_client_missing(uint64_t at, const uint8_t *name, size_t n) {
    bduck *db = of(at);
    bduck_query *q = db->now;
    char **all = realloc(q->missing, (size_t)(q->all_missing + 1) * sizeof *all);
    if (all) q->missing = all;
    if (!all || !(all[q->all_missing] = copy((const char *)name, n))) { db->broke = 1; return; }
    q->all_missing++;
}

void bduck_client_parameter(uint64_t at, const uint8_t *name, size_t n) {
    bduck *db = of(at);
    bduck_query *q = db->now;
    Value *all = realloc(q->values, (size_t)(q->count + 1) * sizeof *all);
    if (!all) { db->broke = 1; return; }
    q->values = all;
    memset(&all[q->count], 0, sizeof *all);
    all[q->count].kind = -1;
    if (!(all[q->count++].name = copy((const char *)name, n))) db->broke = 1;
}

void bduck_client_field(uint64_t at, const uint8_t *name, size_t n, const uint8_t *format, size_t fn, const uint8_t *type, size_t tn, uint32_t kids) {
    bduck *db = of(at);
    bduck_query *q = db->now;
    // `open` counts the fields that are missing inside others.
    if (db->deep == 0) {
        int *tops = realloc(q->tops, (size_t)(q->columns + 1) * sizeof *tops);
        if (!tops) { db->broke = 1; return; }
        q->tops = tops;
        tops[q->columns++] = q->all_fields;
    }
    if ((q->all_fields & (q->all_fields - 1)) == 0) {
        Field *f = realloc(q->fields, (size_t)(q->all_fields ? q->all_fields * 2 : 1) * sizeof *f);
        if (!f) { db->broke = 1; return; }
        q->fields = f;
    }
    Field *f = &q->fields[q->all_fields++];
    f->name = copy((const char *)name, n);
    f->format = copy((const char *)format, fn);
    f->type = copy((const char *)type, tn);
    f->kids = kids;
    if (!f->name || !f->format || !f->type) db->broke = 1;
    if (db->deep) db->left[db->deep - 1]--;
    if (kids && db->deep < 256) db->left[db->deep++] = kids;
    while (db->deep && db->left[db->deep - 1] == 0) db->deep--;
}

void bduck_client_node(uint64_t at, uint64_t rows, uint64_t nulls, uint32_t buffers, uint32_t kids) {
    bduck *db = of(at);
    if (db->broke) return;
    struct ArrowArray *a;
    if (!db->root) {
        Batch *b = calloc(1, sizeof *b);
        if (!b) { db->broke = 1; return; }
        a = db->root = &b->array;
        db->bytes = 0;
        db->deep = 0;
    } else {
        while (db->left[db->deep - 1] == 0) db->deep--;
        struct ArrowArray *up = db->open[db->deep - 1];
        a = up->children[up->n_children - db->left[db->deep - 1]--];
    }
    Owned *o = calloc(1, sizeof *o);
    if (o && kids) { o->kids = calloc(kids, sizeof *o->kids); o->list = calloc(kids, sizeof *o->list); }
    if (!o || db->deep == 256 || (kids && (!o->kids || !o->list))) { if (o) { free(o->kids); free(o->list); free(o); } db->broke = 1; return; }
    for (uint32_t i = 0; i < kids; i++) o->list[i] = &o->kids[i];
    a->length = (int64_t)rows;
    a->null_count = (int64_t)nulls;
    a->n_buffers = buffers;
    a->n_children = kids;
    a->buffers = (const void **)o->buffers;
    a->children = o->list;
    a->release = release_array;
    a->private_data = o;
    db->open[db->deep] = a;
    db->left[db->deep++] = kids;
    db->buffer = 0;
}

static void put(uint64_t at, const void *b, size_t n) {
    bduck *db = of(at);
    if (db->broke) return;
    struct ArrowArray *a = db->open[db->deep - 1];
    int i = db->buffer++;
    // No bitmap means that nothing is null. Other buffers are never NULL, even if they are empty.
    if (i == 0 && n == 0) return;
    void *p = malloc(n ? n : 8);
    if (!p) { db->broke = 1; return; }
    if (n) memcpy(p, b, n);
    ((Owned *)a->private_data)->buffers[i] = p;
    db->bytes += n;
}

void bduck_client_bytes(uint64_t at, const uint8_t *b, size_t n) { put(at, b, n); }
void bduck_client_shorts(uint64_t at, const int32_t *b, size_t n) { put(at, b, n * sizeof *b); }
void bduck_client_longs(uint64_t at, const int64_t *b, size_t n) { put(at, b, n * sizeof *b); }
void bduck_client_reals(uint64_t at, const double *b, size_t n) { put(at, b, n * sizeof *b); }

static void drop_open(bduck *db) {
    if (!db->root) return;
    if (db->root->release) db->root->release(db->root);
    free(db->root);
    db->root = NULL;
}

int32_t bduck_client_batch(uint64_t at) {
    bduck *db = of(at);
    if (db->broke) return 1;
    pthread_mutex_lock(&db->lock);
    bduck_query *q = db->now;
    if (q->cancel) drop_open(db);
    else {
        Batch *b = (Batch *)db->root;
        db->root = NULL;
        // With something for the structs, so that columns of nothing but NULL do not go on forever.
        b->bytes = db->bytes + 4000;
        if (q->last) q->last->next = b; else q->first = b;
        q->last = b;
        q->batches++;
        q->bytes += b->bytes;
        pthread_cond_broadcast(&db->client);
        // Somebody else who wants the database need not wait until this result is read.
        while (!q->cancel && !db->waiting && !db->closed && (q->batches >= MOST_BATCHES || q->bytes >= MOST_BYTES)) pthread_cond_wait(&db->engine, &db->lock);
        if (db->waiting && q->bytes >= MOST_LEFT) { q->left = q->cancel = 1; drop_rows(q); }
    }
    db->deep = 0;
    int32_t enough = q->cancel;
    pthread_mutex_unlock(&db->lock);
    return enough;
}

void bduck_client_done(uint64_t at, int64_t changed, const uint8_t *problem, size_t n) {
    bduck *db = of(at);
    pthread_mutex_lock(&db->lock);
    drop_open(db);
    char *why = n ? copy((const char *)problem, n) : NULL;
    if (db->broke) { free(why); why = copy("Out of Memory Error: there is no memory for the result", 54); }
    bduck_query *q = db->now;
    Table *t = db->change;
    db->change = NULL;
    if (t && !why && db->asked == ADD) { t->next = db->tables; db->tables = t; }
    if (t) t->done = 1;
    char **to = q ? &q->error : t ? &t->why : &db->error;
    free(*to);
    *to = why;
    if (q) { q->failed = n || db->broke; q->changed = changed; q->state = 2; }
    if (q && q->left && !why) {
        say(to, "Out of Memory Error: another query came when more than 1 GB of this result was not read yet; read it first, or open the database twice with BDUCK_READONLY");
        q->failed = 1;
    }
    db->opening = db->broke = db->deep = 0;
    db->now = NULL;
    drain(db);
    db->busy = 0;
    pthread_cond_broadcast(&db->client);
    pthread_mutex_unlock(&db->lock);
}

// ---- Databases

static void *live(void *p) {
    bduck *db = p;
    blood_thread_enter();
    int32_t fine = bduck_serve((uint64_t)(uintptr_t)db);
    pthread_mutex_lock(&db->lock);
    db->gone = 1;
    if (!fine) {
        // The engine found a bug in itself and stopped. The file has what was saved before.
        const char *what = blood_last_trap_msg();
        char why[400];
        snprintf(why, sizeof why, "Internal Error: the engine stopped because of a bug, so the database has to be opened again (%.200s)", what ? what : "");
        say(&db->error, why);
        if (db->now) { say(&db->now->error, why); db->now->failed = 1; db->now->state = 2; }
        drop_open(db);
        db->now = NULL;
        db->change = NULL;
        db->busy = db->opening = 0;
    }
    pthread_cond_broadcast(&db->client);
    pthread_mutex_unlock(&db->lock);
    blood_thread_leave();
    return NULL;
}

static void let_go(bduck *db) {
    pthread_mutex_lock(&db->lock);
    int left = --db->refs;
    pthread_mutex_unlock(&db->lock);
    if (left) return;
    pthread_mutex_destroy(&db->lock);
    pthread_cond_destroy(&db->engine);
    pthread_cond_destroy(&db->client);
    for (int i = 0; i < 2; i++) if (db->stop[i] >= 0) close(db->stop[i]);
    free(db->path);
    free(db->error);
    free(db);
}

const char *bduck_version(void) { return BDUCK_VERSION; }

int bduck_open(const char *path, unsigned flags, bduck **out) {
    bduck *db = *out = calloc(1, sizeof *db);
    if (!db) return -1;
    pthread_mutex_init(&db->lock, NULL);
    pthread_cond_init(&db->engine, NULL);
    pthread_cond_init(&db->client, NULL);
    db->refs = 1;
    db->flags = flags;
    db->stop[0] = db->stop[1] = -1;
    db->path = copy(path ? path : "", path ? strlen(path) : 0);
    db->busy = db->opening = 1;
    int fine = db->path && !pipe(db->stop);
    for (int i = 0; fine && i < 2; i++) fine = !fcntl(db->stop[i], F_SETFD, FD_CLOEXEC) && !fcntl(db->stop[i], F_SETFL, O_NONBLOCK);
    pthread_attr_t how;
    pthread_attr_init(&how);
    pthread_attr_setstacksize(&how, STACK);
    if (fine) fine = db->started = !pthread_create(&db->thread, &how, live, db);
    pthread_attr_destroy(&how);
    if (!fine) { say(&db->error, "IO Error: cannot start a thread for the database"); db->busy = 0; db->gone = 1; return -1; }
    pthread_mutex_lock(&db->lock);
    while (db->busy) pthread_cond_wait(&db->client, &db->lock);
    int bad = db->error != NULL;
    pthread_mutex_unlock(&db->lock);
    // Nothing can be done with it but to ask for the error, so the engine need not stay.
    if (bad) {
        pthread_mutex_lock(&db->lock);
        db->closed = 1;
        pthread_cond_broadcast(&db->engine);
        pthread_mutex_unlock(&db->lock);
        pthread_join(db->thread, NULL);
        db->started = 0;
    }
    return bad ? -1 : 0;
}

static void stop_now(bduck *db) { if (db->busy && !db->stopping) db->stopping = write(db->stop[1], "x", 1) == 1; }

void bduck_interrupt(bduck *db) {
    if (!db) return;
    pthread_mutex_lock(&db->lock);
    stop_now(db);
    pthread_mutex_unlock(&db->lock);
}

void bduck_close(bduck *db) {
    if (!db) return;
    pthread_mutex_lock(&db->lock);
    int started = db->started;
    db->started = 0;
    db->closed = 1;
    if (db->now) db->now->cancel = 1;
    stop_now(db);
    pthread_cond_broadcast(&db->engine);
    pthread_cond_broadcast(&db->client);
    pthread_mutex_unlock(&db->lock);
    if (started) pthread_join(db->thread, NULL);
    drop_tables(&db->tables);
    let_go(db);
}

const char *bduck_error(bduck *db) { return !db ? "Out of Memory Error: cannot open a database" : db->error ? db->error : ""; }

// Hands the engine a request about `q` as soon as it has time. The lock is held. -1 if it never will.
static int ask(bduck *db, bduck_query *q, int what, char **error) {
    while (db->busy && !db->gone && !db->closed) {
        db->waiting++;
        pthread_cond_broadcast(&db->engine);
        pthread_cond_wait(&db->client, &db->lock);
        db->waiting--;
    }
    if (db->gone || db->closed) {
        if (error != &db->error || !db->error) say(error, db->closed || !db->error ? "Connection Error: the database is closed" : db->error);
        return -1;
    }
    db->busy = 1;
    db->asked = what;
    db->now = q;
    if (q) q->state = 1;
    pthread_cond_broadcast(&db->engine);
    return 0;
}

// ---- Tables of the program

// Only a table that is taken back has no rows.
static Table *new_table(const char *name, struct ArrowArrayStream *rows, int what, char **why) {
    Table *t = calloc(1, sizeof *t);
    if (t) t->name = copy(name ? name : "", name ? strlen(name) : 0);
    if (t && t->name && (what == TAKE_BACK || (t->given = given_from(rows, why)))) return t;
    if (rows && rows->release) rows->release(rows);
    if (!*why) say(why, "Out of Memory Error: there is no memory for a table");
    drop_tables(&t);
    return NULL;
}

// Adds a table that stays, or takes it back if there are no rows.
static int change(bduck *db, const char *name, struct ArrowArrayStream *rows, int what) {
    char *why = NULL;
    Table *t = new_table(name, rows, what, &why);
    pthread_mutex_lock(&db->lock);
    int bad = !t || ask(db, NULL, what, &why);
    if (!bad) {
        db->change = t;
        while (!t->done && !db->gone) pthread_cond_wait(&db->client, &db->lock);
        if (!t->done) say(&why, db->error);
        else { why = t->why; t->why = NULL; }
        bad = !t->done || why;
        if (!bad && what == ADD) t = NULL;
    }
    Table *old = db->old;
    db->old = NULL;
    say(&db->error, bad ? why : NULL);
    pthread_mutex_unlock(&db->lock);
    free(why);
    drop_tables(&old);
    // It is still in no list.
    if (t) { t->next = NULL; drop_tables(&t); }
    return bad ? -1 : 0;
}

int bduck_register(bduck *db, const char *name, struct ArrowArrayStream *rows) { return change(db, name, rows, ADD); }
int bduck_unregister(bduck *db, const char *name) { return change(db, name, NULL, TAKE_BACK); }

// ---- Queries

int bduck_prepare(bduck *db, const char *sql, bduck_query **out) {
    *out = NULL;
    bduck_query *q = calloc(1, sizeof *q);
    if (!q || !(q->sql = copy(sql ? sql : "", sql ? strlen(sql) : 0))) { free(q); return -1; }
    q->refs = 1;
    q->db = db;
    q->changed = -1;
    pthread_mutex_lock(&db->lock);
    db->refs++;
    int bad = ask(db, q, LOOK, &q->error);
    while (!bad && q->state == 1) pthread_cond_wait(&db->client, &db->lock);
    bad = bad || q->failed;
    q->unfit = bad;
    q->state = bad ? 2 : 0;
    q->failed = bad;
    pthread_mutex_unlock(&db->lock);
    *out = q;
    return bad ? -1 : 0;
}

int bduck_exec(bduck *db, const char *sql) {
    bduck_query *q;
    int got = bduck_prepare(db, sql, &q) || bduck_start(q) ? -1 : 0;
    struct ArrowArray a;
    while (!got && (got = bduck_batch(q, &a)) == 1) { a.release(&a); got = 0; }
    pthread_mutex_lock(&db->lock);
    say(&db->error, got < 0 ? bduck_query_error(q) : NULL);
    pthread_mutex_unlock(&db->lock);
    bduck_finish(q);
    return got < 0 ? -1 : 0;
}

int bduck_parameters(bduck_query *q) { return q->count; }
const char *bduck_missing(bduck_query *q, int i) { return i >= 0 && i < q->all_missing ? q->missing[i] : NULL; }
const char *bduck_parameter_name(bduck_query *q, int i) { return i >= 0 && i < q->count ? q->values[i].name : NULL; }

// The engine may still be reading the values of the last run.
static void settle(bduck_query *q) {
    bduck *db = q->db;
    if (q->state != 1) return;
    q->cancel = 1;
    if (db->now == q) stop_now(db);
    pthread_cond_broadcast(&db->engine);
    while (q->state == 1) pthread_cond_wait(&db->client, &db->lock);
}

static void drop_row(bduck_query *q) {
    if (q->row_of.release) q->row_of.release(&q->row_of);
    memset(&q->row_of, 0, sizeof q->row_of);
    q->row = 0;
}

// Forgets the last run. The lock is held.
static void rewind_query(bduck_query *q) {
    settle(q);
    drop_row(q);
    drop_rows(q);
    drop_fields(q);
    say(&q->error, NULL);
    q->state = q->cancel = q->failed = q->left = 0;
    q->changed = -1;
}

static int bind(bduck_query *q, const char *name, Value v) {
    if (q->unfit) return -1;
    pthread_mutex_lock(&q->db->lock);
    rewind_query(q);
    int at = 0;
    while (at < q->count && strcmp(q->values[at].name, name ? name : "")) at++;
    if (at == q->count) {
        char why[200];
        snprintf(why, sizeof why, "Binder Error: the query has no parameter \"%s\"", name ? name : "");
        say(&q->error, why);
    } else {
        Value *old = &q->values[at];
        free(old->type);
        free(old->text);
        v.name = old->name;
        *old = v;
    }
    int bad = at == q->count;
    pthread_mutex_unlock(&q->db->lock);
    return bad ? -1 : 0;
}

int bduck_bind_table(bduck_query *q, const char *name, struct ArrowArrayStream *rows) {
    int at = 0;
    while (at < q->all_missing && strcasecmp(q->missing[at], name ? name : "")) at++;
    char *why = NULL;
    Table *t = NULL;
    // The rows come first, as they may be the result of this very query.
    if (at < q->all_missing) t = new_table(name = q->missing[at], rows, ADD, &why);
    else {
        char text[300];
        snprintf(text, sizeof text, "Binder Error: the query reads no table \"%s\" that is missing", name ? name : "");
        say(&why, text);
        if (rows && rows->release) rows->release(rows);
    }
    pthread_mutex_lock(&q->db->lock);
    rewind_query(q);
    Table *old = NULL;
    for (Table **p = &q->tables; t && *p; p = &(*p)->next) if (!strcmp((*p)->name, name)) { old = *p; *p = old->next; old->next = NULL; break; }
    if (t) { t->next = q->tables; q->tables = t; }
    else say(&q->error, why);
    pthread_mutex_unlock(&q->db->lock);
    free(why);
    drop_tables(&old);
    return t ? 0 : -1;
}

int bduck_bind_null(bduck_query *q, const char *name) { return bind(q, name, (Value){.kind = IS_NULL}); }
int bduck_bind_bool(bduck_query *q, const char *name, int value) { return bind(q, name, (Value){.kind = IS_BOOL, .number = value != 0}); }
int bduck_bind_int64(bduck_query *q, const char *name, int64_t value) { return bind(q, name, (Value){.kind = IS_INT, .number = value}); }
int bduck_bind_double(bduck_query *q, const char *name, double value) { return bind(q, name, (Value){.kind = IS_REAL, .real = value}); }
int bduck_bind_text(bduck_query *q, const char *name, const char *text, size_t length) {
    if (!text) return bduck_bind_null(q, name);
    return bind(q, name, (Value){.kind = IS_TEXT, .text = copy(text, length), .size = length});
}
int bduck_bind_blob(bduck_query *q, const char *name, const void *bytes, size_t length) {
    if (!bytes && length) return bduck_bind_null(q, name);
    return bind(q, name, (Value){.kind = IS_BLOB, .text = copy(bytes ? bytes : "", length), .size = length});
}
int bduck_bind_as(bduck_query *q, const char *name, const char *type, const char *text) {
    if (!text) return bduck_bind_null(q, name);
    return bind(q, name, (Value){.kind = IS_CAST, .type = copy(type, strlen(type)), .text = copy(text, strlen(text)), .size = strlen(text)});
}

int bduck_start(bduck_query *q) {
    bduck *db = q->db;
    if (q->unfit) return -1;
    pthread_mutex_lock(&db->lock);
    rewind_query(q);
    for (int i = 0; i < q->count && !q->failed; i++) if (q->values[i].kind < 0) {
        char why[200];
        snprintf(why, sizeof why, "Binder Error: there is no value for the parameter \"%s\"", q->values[i].name);
        say(&q->error, why);
        q->failed = 1;
        q->state = 2;
    }
    if (!q->failed) {
        if (ask(db, q, RUN, &q->error)) { q->failed = 1; q->state = 2; }
        while (q->state == 1 && !q->first) pthread_cond_wait(&db->client, &db->lock);
    }
    int bad = q->failed && !q->first;
    pthread_mutex_unlock(&db->lock);
    return bad ? -1 : 0;
}

const char *bduck_query_error(bduck_query *q) { return !q ? "Out of Memory Error: there is no query" : q->error ? q->error : ""; }

int64_t bduck_changed(bduck_query *q) {
    pthread_mutex_lock(&q->db->lock);
    int64_t n = q->state == 2 && !q->failed ? q->changed : -1;
    pthread_mutex_unlock(&q->db->lock);
    return n;
}

void bduck_finish(bduck_query *q) {
    if (!q) return;
    bduck *db = q->db;
    pthread_mutex_lock(&db->lock);
    int left = --q->refs;
    if (!left) settle(q);
    pthread_mutex_unlock(&db->lock);
    if (left) return;
    drop_row(q);
    drop_rows(q);
    drop_fields(q);
    for (int i = 0; i < q->count; i++) { free(q->values[i].name); free(q->values[i].type); free(q->values[i].text); }
    for (int i = 0; i < q->all_missing; i++) free(q->missing[i]);
    free(q->missing);
    drop_tables(&q->tables);
    free(q->values);
    free(q->sql);
    free(q->error);
    free(q->text);
    free(q);
    let_go(db);
}

// ---- Results

// Runs the query if it has not run. -1 if there is no result to look at.
static int begun(bduck_query *q) {
    pthread_mutex_lock(&q->db->lock);
    int state = q->state, bad = q->failed && !q->first && !q->row_of.release;
    pthread_mutex_unlock(&q->db->lock);
    return state == 0 ? bduck_start(q) : bad ? -1 : 0;
}

int bduck_columns(bduck_query *q) { return begun(q) ? 0 : q->columns; }
const char *bduck_column_name(bduck_query *q, int i) { return i >= 0 && i < bduck_columns(q) ? q->fields[q->tops[i]].name : NULL; }
const char *bduck_column_type(bduck_query *q, int i) { return i >= 0 && i < bduck_columns(q) ? q->fields[q->tops[i]].type : NULL; }

int bduck_schema(bduck_query *q, struct ArrowSchema *out) {
    memset(out, 0, sizeof *out);
    if (begun(q) || make_schema(out, "+s", "", q->columns)) return -1;
    out->flags = 0;
    int at = 0;
    for (int i = 0; i < q->columns; i++) if (fill_schema(out->children[i], q->fields, &at)) { release_schema(out); return -1; }
    return 0;
}

int bduck_batch(bduck_query *q, struct ArrowArray *out) {
    memset(out, 0, sizeof *out);
    if (begun(q)) return -1;
    bduck *db = q->db;
    pthread_mutex_lock(&db->lock);
    while (!q->first && q->state == 1) pthread_cond_wait(&db->client, &db->lock);
    Batch *b = q->first;
    if (b) {
        q->first = b->next;
        if (!q->first) q->last = NULL;
        q->batches--;
        q->bytes -= b->bytes;
        *out = b->array;
        free(b);
        pthread_cond_broadcast(&db->engine);
    }
    int got = b ? 1 : q->failed ? -1 : 0;
    pthread_mutex_unlock(&db->lock);
    return got;
}

int bduck_next(bduck_query *q) {
    if (q->row_of.release && ++q->row < q->row_of.length) return 1;
    do {
        drop_row(q);
        int got = bduck_batch(q, &q->row_of);
        if (got != 1) return got;
    } while (q->row_of.length == 0);
    return 1;
}

static const struct ArrowArray *cell(bduck_query *q, int i) {
    if (!q->row_of.release || i < 0 || i >= q->row_of.n_children) return NULL;
    const struct ArrowArray *a = q->row_of.children[i];
    if (a->n_buffers == 0) return NULL;
    const uint8_t *valid = a->buffers[0];
    return valid && !(valid[q->row / 8] >> (q->row % 8) & 1) ? NULL : a;
}

int bduck_is_null(bduck_query *q, int i) { return cell(q, i) == NULL; }

__extension__ typedef __int128 Big;

// The value as both kinds of number.
static void number(bduck_query *q, int i, int64_t *n, double *x) {
    *n = 0;
    *x = 0;
    const struct ArrowArray *a = cell(q, i);
    if (!a) return;
    const char *f = q->fields[q->tops[i]].format;
    const void *b = a->n_buffers > 1 ? a->buffers[1] : NULL;
    if (*f == 'l') *n = ((const int64_t *)b)[q->row];
    else if (*f == 'b') *n = ((const uint8_t *)b)[q->row / 8] >> (q->row % 8) & 1;
    else if (*f == 'g') {
        *x = ((const double *)b)[q->row];
        *n = *x >= 9223372036854775808.0 ? INT64_MAX : *x < -9223372036854775808.0 ? INT64_MIN : *x != *x ? 0 : (int64_t)*x;
        return;
    } else if (!strncmp(f, "td", 2)) *n = ((const int32_t *)b)[q->row];
    else if (!strncmp(f, "ts", 2) || !strncmp(f, "tt", 2)) *n = ((const int64_t *)b)[q->row];
    else if (*f == 'd') {
        const int64_t *half = (const int64_t *)b + q->row * 2;
        Big v = (Big)half[1] << 64 | (uint64_t)half[0], by = 1;
        for (int s = atoi(strchr(f, ',') + 1); s > 0; s--) by *= 10;
        Big whole = v / by;
        *n = whole > INT64_MAX ? INT64_MAX : whole < INT64_MIN ? INT64_MIN : (int64_t)whole;
        // A short number is exact as a double, and of a long one only the end is rounded.
        *x = v < 1LL << 53 && v > -(1LL << 53) ? (double)v / (double)by : (double)whole + (double)(v % by) / (double)by;
        return;
    }
    *x = (double)*n;
}

int64_t bduck_int64(bduck_query *q, int i) { int64_t n; double x; number(q, i, &n, &x); return n; }
double bduck_double(bduck_query *q, int i) { int64_t n; double x; number(q, i, &n, &x); return x; }

const char *bduck_text(bduck_query *q, int i, size_t *length) {
    if (length) *length = 0;
    const struct ArrowArray *a = cell(q, i);
    if (!a || a->n_buffers != 3) return NULL;
    const int32_t *ends = a->buffers[1];
    size_t n = (size_t)(ends[q->row + 1] - ends[q->row]);
    // The texts of a column stand side by side, without zeros between them. One buffer has room for all of a row.
    size_t before = 0, all = 0;
    for (int k = 0; k < q->row_of.n_children; k++) {
        const struct ArrowArray *c = q->row_of.children[k];
        if (c->n_buffers != 3) continue;
        const int32_t *e = c->buffers[1];
        if (k < i) before += (size_t)(e[q->row + 1] - e[q->row]) + 1;
        all += (size_t)(e[q->row + 1] - e[q->row]) + 1;
    }
    if (all > q->text_room) {
        // Texts of this row that were given out before have to stay where they are, and a new row starts anew.
        char *p = malloc(all * 2);
        if (!p) return NULL;
        free(q->text);
        q->text = p;
        q->text_room = all * 2;
    }
    memcpy(q->text + before, (const char *)a->buffers[2] + ends[q->row], n);
    q->text[before + n] = 0;
    if (length) *length = n;
    return q->text + before;
}

// ---- Streams

static int stream_schema(struct ArrowArrayStream *s, struct ArrowSchema *out) { return bduck_schema(s->private_data, out) ? EIO : 0; }
static int stream_next(struct ArrowArrayStream *s, struct ArrowArray *out) { return bduck_batch(s->private_data, out) < 0 ? EIO : 0; }
static const char *stream_error(struct ArrowArrayStream *s) { return bduck_query_error(s->private_data); }
static void stream_release(struct ArrowArrayStream *s) { bduck_finish(s->private_data); s->release = NULL; }

int bduck_stream(bduck_query *q, struct ArrowArrayStream *out) {
    memset(out, 0, sizeof *out);
    if (begun(q)) return -1;
    pthread_mutex_lock(&q->db->lock);
    q->refs++;
    pthread_mutex_unlock(&q->db->lock);
    *out = (struct ArrowArrayStream){stream_schema, stream_next, stream_error, stream_release, q};
    return 0;
}
