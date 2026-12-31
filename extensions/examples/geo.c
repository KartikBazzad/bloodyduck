/* Distances on the earth, and a grid of points as a table.

   cc -O2 -I.. -o geo geo.c -lm
   LOAD './geo';
   SELECT distance_km(52.52, 13.405, 48.8566, 2.3522);   -- from Berlin to Paris: 877.5
   SELECT * FROM grid(45, 47, 5, 8, step := 0.5);                                              */
#include <math.h>
#include "bloodyduck_extension.h"

static void distance_km(bdx_call *c) {
    const double rad = 3.14159265358979323846 / 180;
    for (uint64_t i = 0; i < bdx_rows(c); i++) {
        double lat1 = bdx_double(c, 0, i) * rad, lon1 = bdx_double(c, 1, i) * rad;
        double lat2 = bdx_double(c, 2, i) * rad, lon2 = bdx_double(c, 3, i) * rad;
        double a = sin((lat2 - lat1) / 2), b = sin((lon2 - lon1) / 2);
        double h = a * a + cos(lat1) * cos(lat2) * b * b;
        bdx_put_double(c, 0, 2 * 6371.0088 * asin(sqrt(h < 1 ? h : 1)));
    }
}

/* Such as "N52 E13", the square of one degree that a point is in. */
static void square(bdx_call *c) {
    char s[32];
    for (uint64_t i = 0; i < bdx_rows(c); i++) {
        double lat = bdx_double(c, 0, i), lon = bdx_double(c, 1, i);
        if (!(fabs(lat) <= 90 && fabs(lon) <= 180)) { bdx_fail(c, "square(): %g, %g is not a place on the earth", lat, lon); return; }
        snprintf(s, sizeof s, "%c%02d %c%03d", lat < 0 ? 'S' : 'N', (int)fabs(floor(lat)), lon < 0 ? 'W' : 'E', (int)fabs(floor(lon)));
        bdx_put_string(c, 0, s);
    }
}

struct grid { double south, west, step; uint64_t rows, cols, at; };

static void grid_open(bdx_call *c) {
    double v[5];
    for (int k = 0; k < 5; k++) { if (bdx_is_null(c, k, 0)) { bdx_fail(c, "grid() cannot use NULL"); return; } v[k] = bdx_double(c, k, 0); }
    if (!(v[4] > 0) || !(v[1] >= v[0]) || !(v[3] >= v[2])) { bdx_fail(c, "grid() needs south <= north, west <= east and a step above 0"); return; }
    struct grid *g = (struct grid *)malloc(sizeof *g);
    if (!g) { bdx_fail(c, "there is not enough memory"); return; }
    g->south = v[0]; g->west = v[2]; g->step = v[4]; g->at = 0;
    g->rows = (uint64_t)floor((v[1] - v[0]) / v[4] + 1e-9) + 1;
    g->cols = (uint64_t)floor((v[3] - v[2]) / v[4] + 1e-9) + 1;
    bdx_column_is(c, "lat", "DOUBLE");
    bdx_column_is(c, "lon", "DOUBLE");
    bdx_expect(c, g->rows * g->cols);
    bdx_keep(c, g);
}

static void grid_read(bdx_call *c, void *state) {
    struct grid *g = (struct grid *)state;
    for (; g->at < g->rows * g->cols && bdx_room(c); g->at++) {
        bdx_put_double(c, 0, g->south + (double)(g->at / g->cols) * g->step);
        bdx_put_double(c, 1, g->west + (double)(g->at % g->cols) * g->step);
        bdx_end_row(c);
    }
}

int main(void) {
    bdx_extension *x = bdx_new("geo", "1.0", "Places on the earth");
    bdx_function *f = bdx_add(x, "distance_km", "DOUBLE", distance_km, "The distance between two places in kilometers");
    bdx_param(f, "lat1", "DOUBLE", NULL);
    bdx_param(f, "lon1", "DOUBLE", NULL);
    bdx_param(f, "lat2", "DOUBLE", NULL);
    bdx_param(f, "lon2", "DOUBLE", NULL);
    f = bdx_add(x, "square", "VARCHAR", square, "The square of one degree that a place is in");
    bdx_param(f, "lat", "DOUBLE", NULL);
    bdx_param(f, "lon", "DOUBLE", NULL);
    f = bdx_add_table(x, "grid", grid_open, grid_read, free, "Points at the same distance from each other");
    bdx_param(f, "south", "DOUBLE", NULL);
    bdx_param(f, "north", "DOUBLE", NULL);
    bdx_param(f, "west", "DOUBLE", NULL);
    bdx_param(f, "east", "DOUBLE", NULL);
    bdx_param(f, "step", "DOUBLE", "1");
    return bdx_run(x);
}
