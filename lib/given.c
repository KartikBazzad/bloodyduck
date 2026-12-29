// Tables that a program hands in as Arrow arrays. They stay where they are, in the memory of whoever made
// them. The engine asks for the rows of one column at a time, and gets them in the one form it has for each type:
// 64 bits for whole numbers, dates, timestamps and DECIMAL, doubles, a byte for each boolean, and text with 32-bit offsets.
#include "given.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// The layouts, in the order of what the engine makes of them.
enum {
    NOTHING, BOOL, I8, U8, I16, U16, I32, U32, I64, U64, F16, F32, F64, TEXT32, TEXT64, TEXTS_APART, DATE32, DATE64, SECONDS, MILLIS, MICROS, NANOS,
    DEC32, DEC64, DEC128, DEC256, LIST32, LIST64, LISTS_OF, STRUCT
};
// As `Type.shape` in src/types.blood starts.
enum { S_NULL, S_BOOL, S_INT, S_FLOAT, S_TEXT, S_DATE, S_TIME, S_DECIMAL, S_LIST, S_STRUCT };

// One array of one batch, or only its type if `a` is NULL.
typedef struct View {
    const struct ArrowArray *a;
    const char *name;
    int layout, digits, scale;
    // Where row 0 is in the buffers.
    int64_t at;
    int64_t each; // LISTS_OF: elements in each list.
    int count;
    struct View *kids, *dict;
} View;

struct Given {
    struct ArrowSchema schema;
    int count;
    struct ArrowArray *arrays;
    View shape, *views;
};

static int fail(char **why, const char *text, ...) {
    va_list args;
    if (*why) return -1;
    *why = malloc(500);
    if (!*why) return -1;
    va_start(args, text);
    vsnprintf(*why, 500, text, args);
    va_end(args);
    return -1;
}

// ---- What there is

static int layout_of(const char *f, View *v) {
    static const struct { const char *format; int layout; } known[] = {
        {"n", NOTHING}, {"b", BOOL}, {"c", I8}, {"C", U8}, {"s", I16}, {"S", U16}, {"i", I32}, {"I", U32}, {"l", I64}, {"L", U64}, {"e", F16}, {"f", F32}, {"g", F64},
        {"u", TEXT32}, {"U", TEXT64}, {"vu", TEXTS_APART}, {"tdD", DATE32}, {"tdm", DATE64}, {"+l", LIST32}, {"+L", LIST64}, {"+m", LIST32}, {"+s", STRUCT},
    };
    for (size_t i = 0; i < sizeof known / sizeof *known; i++) if (!strcmp(f, known[i].format)) return known[i].layout;
    // A time zone only says how to show a timestamp. It is always kept in UTC.
    if (!strncmp(f, "ts", 2) && f[2] && f[3] == ':') return f[2] == 's' ? SECONDS : f[2] == 'm' ? MILLIS : f[2] == 'u' ? MICROS : f[2] == 'n' ? NANOS : -1;
    if (!strncmp(f, "+w:", 3)) { v->each = atoll(f + 3); return v->each >= 0 ? LISTS_OF : -1; }
    int bits = 128;
    if (sscanf(f, "d:%d,%d,%d", &v->digits, &v->scale, &bits) >= 2) {
        if (v->digits < 1 || v->digits > 38 || v->scale < 0 || v->scale > v->digits) return -1;
        return bits == 32 ? DEC32 : bits == 64 ? DEC64 : bits == 128 ? DEC128 : bits == 256 ? DEC256 : -1;
    }
    return -1;
}

static const char *in_words(const char *f) {
    if (*f == 'z' || *f == 'Z' || *f == 'w' || !strcmp(f, "vz")) return "binary data";
    if (!strncmp(f, "tt", 2)) return "times without a date";
    if (!strncmp(f, "tD", 2) || !strncmp(f, "ti", 2)) return "intervals";
    if (*f == 'd') return "decimals of more than 38 digits";
    return "a type that BloodyDuck does not have";
}

static void drop_view(View *v) {
    for (int i = 0; v->kids && i < v->count; i++) drop_view(&v->kids[i]);
    if (v->dict) drop_view(v->dict);
    free(v->kids);
    free(v->dict);
}

// `column` is the name to complain about. `at` is where the struct around it starts.
static int look(View *v, const struct ArrowSchema *s, const struct ArrowArray *a, int64_t at, const char *column, char **why) {
    memset(v, 0, sizeof *v);
    v->a = a;
    v->name = s->name ? s->name : "";
    if (!column) column = v->name;
    if (a && (a->length < 0 || a->offset < 0 || a->n_children != s->n_children || !a->dictionary != !s->dictionary)) return fail(why, "Invalid Input Error: column \"%s\" is not what the schema says", column);
    v->at = at + (a ? a->offset : 0);
    v->layout = s->format ? layout_of(s->format, v) : -1;
    if (v->layout < 0) return fail(why, "Not implemented: column \"%s\" holds %s (Arrow's \"%s\")", column, in_words(s->format ? s->format : ""), s->format ? s->format : "");
    if (s->dictionary) {
        if (v->layout < I8 || v->layout > U64) return fail(why, "Invalid Input Error: column \"%s\" has a dictionary without numbers", column);
        if (!(v->dict = calloc(1, sizeof *v->dict))) return fail(why, "Out of Memory Error: there is no memory for a table");
        if (look(v->dict, s->dictionary, a ? a->dictionary : NULL, 0, column, why)) return -1;
        if (v->dict->layout >= LIST32 || v->dict->dict) return fail(why, "Not implemented: column \"%s\" has a dictionary of lists or structs", column);
        return 0;
    }
    int kids = v->layout == STRUCT ? (int)s->n_children : v->layout >= LIST32 ? 1 : 0;
    if (s->n_children != kids) return fail(why, "Invalid Input Error: column \"%s\" has the wrong number of children", column);
    if (v->layout == STRUCT && kids == 0) return fail(why, "Not implemented: column \"%s\" has a STRUCT without fields", column);
    if (kids && !(v->kids = calloc((size_t)kids, sizeof *v->kids))) return fail(why, "Out of Memory Error: there is no memory for a table");
    for (int i = 0; i < kids; i++) {
        v->count = i + 1;
        if (look(&v->kids[i], s->children[i], a ? a->children[i] : NULL, v->layout == STRUCT ? v->at : 0, column, why)) return -1;
    }
    return 0;
}

// The columns of a table, or of one batch. The struct around them may not be null anywhere.
static int look_all(View *v, const struct ArrowSchema *s, const struct ArrowArray *a, char **why) {
    memset(v, 0, sizeof *v);
    if (!s->format || strcmp(s->format, "+s")) return fail(why, "Invalid Input Error: this is one column, not a table");
    if (s->n_children == 0) return fail(why, "Invalid Input Error: a table needs at least one column");
    if (a && a->n_children != s->n_children) return fail(why, "Invalid Input Error: a batch does not have the columns of the schema");
    v->a = a;
    v->layout = STRUCT;
    v->at = a ? a->offset : 0;
    if (!(v->kids = calloc((size_t)s->n_children, sizeof *v->kids))) return fail(why, "Out of Memory Error: there is no memory for a table");
    for (int i = 0; i < s->n_children; i++) {
        v->count = i + 1;
        if (look(&v->kids[i], s->children[i], a ? a->children[i] : NULL, v->at, NULL, why)) return -1;
    }
    return 0;
}

Given *given_from(struct ArrowArrayStream *s, char **why) {
    *why = NULL;
    Given *g = calloc(1, sizeof *g);
    int bad = !g || !s || !s->release;
    if (bad) fail(why, g ? "Invalid Input Error: there is no stream" : "Out of Memory Error: there is no memory for a table");
    #define THEIRS(call) if (!bad && (call)) { const char *e = s->get_last_error(s); bad = fail(why, "%s", e && *e ? e : "Invalid Input Error: the stream failed"); }
    THEIRS(s->get_schema(s, &g->schema))
    if (!bad) bad = look_all(&g->shape, &g->schema, NULL, why);
    while (!bad) {
        struct ArrowArray a = {0};
        THEIRS(s->get_next(s, &a))
        if (bad || !a.release) break;
        if (a.length == 0) { a.release(&a); continue; }
        if ((g->count & (g->count - 1)) == 0) {
            struct ArrowArray *all = realloc(g->arrays, (size_t)(g->count ? g->count * 2 : 1) * sizeof *all);
            if (!all) { a.release(&a); bad = fail(why, "Out of Memory Error: there is no memory for a table"); break; }
            g->arrays = all;
        }
        g->arrays[g->count++] = a;
    }
    #undef THEIRS
    if (s && s->release) s->release(s);
    if (!bad && g->count && !(g->views = calloc((size_t)g->count, sizeof *g->views))) bad = fail(why, "Out of Memory Error: there is no memory for a table");
    // Only now do the arrays stay in their places.
    for (int i = 0; !bad && i < g->count; i++) bad = look_all(&g->views[i], &g->schema, &g->arrays[i], why);
    if (!bad) return g;
    given_free(g);
    return NULL;
}

void given_free(Given *g) {
    if (!g) return;
    drop_view(&g->shape);
    for (int i = 0; i < g->count; i++) {
        if (g->views) drop_view(&g->views[i]);
        if (g->arrays[i].release) g->arrays[i].release(&g->arrays[i]);
    }
    if (g->schema.release) g->schema.release(&g->schema);
    free(g->views);
    free(g->arrays);
    free(g);
}

// ---- What the engine asks for. Its workers do so side by side, and nothing here changes anything.

static const View *of(uint64_t v) { return (const View *)(uintptr_t)v; }

uint64_t bduck_given_shape(uint64_t given) { return (uint64_t)(uintptr_t)&((Given *)(uintptr_t)given)->shape; }
uint64_t bduck_given_batch(uint64_t given, uint64_t i) { Given *g = (Given *)(uintptr_t)given; return i < (uint64_t)g->count ? (uint64_t)(uintptr_t)&g->views[i] : 0; }
uint64_t bduck_given_rows(uint64_t v) { return (uint64_t)of(v)->a->length; }
uint32_t bduck_given_kids(uint64_t v) { return (uint32_t)of(v)->count; }
uint64_t bduck_given_kid(uint64_t v, uint64_t i) { return (uint64_t)(uintptr_t)&of(v)->kids[i]; }
// 0 if the values are not in a dictionary.
uint64_t bduck_given_dict(uint64_t v) { return (uint64_t)(uintptr_t)of(v)->dict; }
uint32_t bduck_given_digits(uint64_t v) { const View *x = of(v)->dict ? of(v)->dict : of(v); return (uint32_t)(x->digits << 8 | x->scale); }
uint64_t bduck_given_name_size(uint64_t v) { return strlen(of(v)->name); }
void bduck_given_name(uint64_t v, uint8_t *into, size_t n) { memcpy(into, of(v)->name, n); }

uint32_t bduck_given_type(uint64_t v) {
    const View *x = of(v)->dict ? of(v)->dict : of(v);
    int l = x->layout;
    return l == NOTHING ? S_NULL : l == BOOL ? S_BOOL : l <= U64 ? S_INT : l <= F64 ? S_FLOAT : l <= TEXTS_APART ? S_TEXT : l <= DATE64 ? S_DATE
         : l <= NANOS ? S_TIME : l <= DEC256 ? S_DECIMAL : l <= LISTS_OF ? S_LIST : S_STRUCT;
}

static int bit(const void *bits, int64_t i) { return ((const uint8_t *)bits)[i >> 3] >> (i & 7) & 1; }

static int64_t index_of(const View *v, int64_t row) {
    const void *b = v->a->buffers[1];
    switch (v->layout) {
        case I8: return ((const int8_t *)b)[row];
        case U8: return ((const uint8_t *)b)[row];
        case I16: return ((const int16_t *)b)[row];
        case U16: return ((const uint16_t *)b)[row];
        case I32: return ((const int32_t *)b)[row];
        case U32: return ((const uint32_t *)b)[row];
        default: return ((const int64_t *)b)[row];
    }
}

// A 1 for each row that is not null, and 0 for the others. Returns how many are null.
uint64_t bduck_given_valid(uint64_t at, uint64_t from, uint8_t *ok, size_t n) {
    const View *v = of(at);
    if (v->layout == NOTHING) { memset(ok, 0, n); return n; }
    const uint8_t *bits = v->a->null_count == 0 ? NULL : v->a->n_buffers > 0 ? v->a->buffers[0] : NULL;
    int64_t row = v->at + (int64_t)from;
    size_t good = n;
    if (!bits) memset(ok, 1, n);
    else {
        good = 0;
        for (size_t i = 0; i < n; i++) { ok[i] = (uint8_t)bit(bits, row + (int64_t)i); good += ok[i]; }
    }
    // A number may also stand for a null.
    if (v->dict && v->dict->layout == NOTHING) { memset(ok, 0, n); return n; }
    if (v->dict && v->dict->a->null_count != 0 && v->dict->a->buffers[0])
        for (size_t i = 0; i < n; i++) if (ok[i] && !bit(v->dict->a->buffers[0], v->dict->at + index_of(v, row + (int64_t)i))) { ok[i] = 0; good--; }
    return n - good;
}

// Whole numbers and all that is kept as one. `ok` is empty if nothing is null. Returns 0, or what is wrong:
// 1 a number is too large, 2 a timestamp is finer than a microsecond.
uint32_t bduck_given_ints(uint64_t at, uint64_t from, const uint8_t *ok, size_t oks, int64_t *out, size_t n) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from;
    uint32_t bad = 0;
    if (v->dict) {
        uint64_t dict = (uint64_t)(uintptr_t)v->dict;
        for (size_t i = 0; i < n; i++) {
            out[i] = 0;
            if (!oks || ok[i]) bad |= bduck_given_ints(dict, (uint64_t)index_of(v, row + (int64_t)i), NULL, 0, &out[i], 1);
        }
        return bad;
    }
    const void *b = v->a->buffers[1];
    // What is in the place of a null can be anything.
    #define HAS (!oks || ok[i])
    #define ALL(type, expr) { const type *x = (const type *)b + row; \
        if (!oks) for (size_t i = 0; i < n; i++) out[i] = (expr); else for (size_t i = 0; i < n; i++) out[i] = ok[i] ? (expr) : 0; break; }
    #define SCALED(by) { const int64_t *x = (const int64_t *)b + row; \
        for (size_t i = 0; i < n; i++) { out[i] = 0; if (HAS && __builtin_mul_overflow(x[i], (int64_t)(by), &out[i])) bad = 1; } break; }
    switch (v->layout) {
        case I8: ALL(int8_t, x[i])
        case U8: ALL(uint8_t, x[i])
        case I16: ALL(int16_t, x[i])
        case U16: ALL(uint16_t, x[i])
        case I32: case DATE32: case DEC32: ALL(int32_t, x[i])
        case U32: ALL(uint32_t, x[i])
        case I64: case MICROS: case DEC64: ALL(int64_t, x[i])
        case U64: {
            const int64_t *x = (const int64_t *)b + row;
            for (size_t i = 0; i < n; i++) { out[i] = HAS ? x[i] : 0; bad |= out[i] < 0; }
            break;
        }
        case DATE64: case NANOS: {
            const int64_t *x = (const int64_t *)b + row, by = v->layout == NANOS ? 1000 : 86400000;
            for (size_t i = 0; i < n; i++) {
                int64_t y = HAS ? x[i] : 0;
                out[i] = y / by;
                if (y % by) { if (v->layout == NANOS) bad = 2; else if (y < 0) out[i]--; }
            }
            break;
        }
        case SECONDS: SCALED(1000000)
        case MILLIS: SCALED(1000)
        case DEC128: case DEC256: {
            int words = v->layout == DEC128 ? 2 : 4;
            const int64_t *x = (const int64_t *)b + row * words;
            for (size_t i = 0; i < n; i++, x += words) {
                out[i] = HAS ? x[0] : 0;
                for (int k = 1; k < words && HAS; k++) if (x[k] != x[0] >> 63) bad = 1;
            }
            break;
        }
        default: memset(out, 0, n * sizeof *out);
    }
    return bad;
}

// DECIMALs with 128 bits, the lower half of each first. `twice` is twice the number of rows. Returns 1
// when a value has more bits.
uint32_t bduck_given_longs(uint64_t at, uint64_t from, const uint8_t *ok, size_t oks, int64_t *out, size_t twice) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from;
    uint32_t bad = 0;
    for (size_t i = 0; i < twice / 2; i++) {
        const View *x = v;
        int64_t k = row + (int64_t)i;
        out[i * 2] = out[i * 2 + 1] = 0;
        if (!HAS) continue;
        if (v->dict) { x = v->dict; k = x->at + index_of(v, k); }
        if (x->layout == DEC128 || x->layout == DEC256) {
            int words = x->layout == DEC128 ? 2 : 4;
            const int64_t *y = (const int64_t *)x->a->buffers[1] + k * words;
            out[i * 2] = y[0];
            out[i * 2 + 1] = y[1];
            for (int j = 2; j < words; j++) if (y[j] != y[1] >> 63) bad = 1;
        } else {
            bad |= bduck_given_ints((uint64_t)(uintptr_t)x, (uint64_t)(k - x->at), NULL, 0, &out[i * 2], 1);
            out[i * 2 + 1] = out[i * 2] >> 63;
        }
    }
    return bad;
}

static double half(uint16_t h) {
    int e = h >> 10 & 31, m = h & 1023;
    double x = e == 31 ? (m ? __builtin_nan("") : __builtin_inf()) : __builtin_ldexp(e ? m + 1024 : m, (e ? e : 1) - 25);
    return h >> 15 ? -x : x;
}

void bduck_given_reals(uint64_t at, uint64_t from, const uint8_t *ok, size_t oks, double *out, size_t n) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from;
    if (v->dict) {
        for (size_t i = 0; i < n; i++) { out[i] = 0; if (HAS) bduck_given_reals((uint64_t)(uintptr_t)v->dict, (uint64_t)index_of(v, row + (int64_t)i), NULL, 0, &out[i], 1); }
        return;
    }
    const void *b = v->a->buffers[1];
    switch (v->layout) {
        case F64: ALL(double, x[i])
        case F32: ALL(float, x[i])
        default: ALL(uint16_t, half(x[i]))
    }
}

void bduck_given_bools(uint64_t at, uint64_t from, const uint8_t *ok, size_t oks, uint8_t *out, size_t n) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from;
    for (size_t i = 0; i < n; i++) {
        const View *x = v->dict ? v->dict : v;
        out[i] = HAS ? (uint8_t)bit(x->a->buffers[1], v->dict ? x->at + index_of(v, row + (int64_t)i) : row + (int64_t)i) : 0;
    }
}

// Positions in the dictionary.
void bduck_given_codes(uint64_t at, uint64_t from, const uint8_t *ok, size_t oks, uint32_t *out, size_t n) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from;
    for (size_t i = 0; i < n; i++) out[i] = HAS ? (uint32_t)index_of(v, row + (int64_t)i) : 0;
}

static const char *text_at(const View *v, int64_t row, int64_t *n) {
    if (v->dict) { row = v->dict->at + index_of(v, row); v = v->dict; }
    const void *const *b = v->a->buffers;
    if (v->layout == TEXT32) { const int32_t *o = (const int32_t *)b[1] + row; *n = o[1] - o[0]; return (const char *)b[2] + o[0]; }
    if (v->layout == TEXT64) { const int64_t *o = (const int64_t *)b[1] + row; *n = o[1] - o[0]; return (const char *)b[2] + o[0]; }
    // Up to 12 bytes are in their place, and longer ones in buffer `x[2]` from `x[3]` on.
    const int32_t *x = (const int32_t *)b[1] + row * 4;
    *n = x[0];
    return x[0] <= 12 ? (const char *)(x + 1) : (const char *)b[2 + x[2]] + x[3];
}

// Where each text ends, or each list, counted from the first. Fills in one more than there are rows, and returns the last. That
// can be more than `out` has room for.
uint64_t bduck_given_ends(uint64_t at, uint64_t from, const uint8_t *ok, size_t oks, uint32_t *out, size_t n1) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from, total = 0, size = 0;
    size_t n = n1 - 1;
    out[0] = 0;
    if (v->layout == LISTS_OF) { for (size_t i = 0; i < n; i++) out[i + 1] = (uint32_t)((int64_t)(i + 1) * v->each); return (uint64_t)((int64_t)n * v->each); }
    if (!v->dict && !oks && (v->layout == TEXT32 || v->layout == LIST32)) {
        const int32_t *o = (const int32_t *)v->a->buffers[1] + row;
        for (size_t i = 1; i <= n; i++) out[i] = (uint32_t)(o[i] - o[0]);
        return (uint64_t)((int64_t)o[n] - o[0]);
    }
    if (!v->dict && !oks && (v->layout == TEXT64 || v->layout == LIST64)) {
        const int64_t *o = (const int64_t *)v->a->buffers[1] + row;
        for (size_t i = 1; i <= n; i++) out[i] = (uint32_t)(o[i] - o[0]);
        return (uint64_t)(o[n] - o[0]);
    }
    for (size_t i = 0; i < n; i++) {
        if (HAS) { text_at(v, row + (int64_t)i, &size); total += size; }
        out[i + 1] = (uint32_t)total;
    }
    return (uint64_t)total;
}

// The texts themselves, one after the other.
void bduck_given_text(uint64_t at, uint64_t from, uint64_t n, const uint8_t *ok, size_t oks, uint8_t *out, size_t room) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from, size = 0;
    if (room == 0) return;
    if (!v->dict && !oks && v->layout != TEXTS_APART) { memcpy(out, text_at(v, row, &size), room); return; }
    for (size_t i = 0, k = 0; i < n; i++) if (HAS) { const char *s = text_at(v, row + (int64_t)i, &size); if (size) memcpy(out + k, s, (size_t)size); k += (size_t)size; }
}

// The row of the child where the elements of list `from` start.
uint64_t bduck_given_start(uint64_t at, uint64_t from) {
    const View *v = of(at);
    int64_t row = v->at + (int64_t)from;
    return (uint64_t)(v->layout == LISTS_OF ? row * v->each : v->layout == LIST32 ? ((const int32_t *)v->a->buffers[1])[row] : ((const int64_t *)v->a->buffers[1])[row]);
}

// ---- For the planner

enum { SAMPLE = 1024 };

static uint64_t mix(uint64_t x) { x ^= x >> 32; x *= 0xd6e8feb86659fd93u; x ^= x >> 32; x *= 0xd6e8feb86659fd93u; return x ^ x >> 32; }

static int by_size(const void *a, const void *b) { uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b; return (x > y) - (x < y); }

// Roughly how many different values a column has, from a sample of its rows. 0 if there is nothing to go by.
uint64_t bduck_given_spread(uint64_t given, uint64_t column) {
    const Given *g = (const Given *)(uintptr_t)given;
    uint64_t rows = 0, seen[SAMPLE], before = 0, luck = 1;
    int n = 0, batch = 0, different = 0;
    if (g->shape.kids[column].layout >= LIST32) return 0;
    for (int i = 0; i < g->count; i++) rows += (uint64_t)g->arrays[i].length;
    int want = rows < SAMPLE ? (int)rows : SAMPLE;
    for (int i = 0; i < want; i++) {
        // A row anywhere in part `i`, as values can come around in a regular way.
        uint64_t from = rows / SAMPLE * (uint64_t)i + rows % SAMPLE * (uint64_t)i / SAMPLE, row = want < SAMPLE ? (uint64_t)i : from + (luck = mix(luck + 1)) % (rows / SAMPLE);
        while (row - before >= (uint64_t)g->arrays[batch].length) before += (uint64_t)g->arrays[batch++].length;
        const View *v = &g->views[batch].kids[column];
        const View *x = v->dict ? v->dict : v;
        uint64_t at = (uint64_t)(uintptr_t)v, h = 0;
        uint8_t ok;
        if (bduck_given_valid(at, row - before, &ok, 1)) continue;
        if (x->layout == BOOL) { uint8_t b; bduck_given_bools(at, row - before, NULL, 0, &b, 1); h = b; }
        else if (x->layout >= TEXT32 && x->layout <= TEXTS_APART) {
            int64_t size;
            const uint8_t *s = (const uint8_t *)text_at(v, v->at + (int64_t)(row - before), &size);
            h = (uint64_t)size;
            for (int64_t k = 0; k < size; k++) h = (h ^ s[k]) * 0x100000001b3u;
        } else if (x->layout >= F16 && x->layout <= F64) { double d; bduck_given_reals(at, row - before, NULL, 0, &d, 1); memcpy(&h, &d, 8); }
        else { int64_t y; bduck_given_ints(at, row - before, NULL, 0, &y, 1); h = (uint64_t)y; }
        seen[n++] = mix(h);
    }
    if (n == 0) return 0;
    qsort(seen, (size_t)n, sizeof *seen, by_size);
    for (int i = 0; i < n; i++) different += i == 0 || seen[i] != seen[i - 1];
    if (rows <= SAMPLE) return (uint64_t)different;
    if (different == n) return rows;
    // With `d` values that are all as common, a sample of n has d * (1 - (1 - 1/d)^n) of them.
    double lo = different, hi = (double)rows;
    for (int i = 0; i < 40; i++) {
        double d = (lo + hi) / 2, none = 1, q = 1 - 1 / d;
        for (int k = n; k; k >>= 1, q *= q) if (k & 1) none *= q;
        if (d * (1 - none) < different) lo = d; else hi = d;
    }
    return (uint64_t)hi;
}
