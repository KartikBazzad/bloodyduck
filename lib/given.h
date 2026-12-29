// Tables that a program hands in as Arrow arrays. See given.c.
#ifndef GIVEN_H
#define GIVEN_H
#include "bloodyduck.h"

typedef struct Given Given;

// Takes all arrays out of a stream, and ends it. NULL if that fails, and then *why says why.
Given *given_from(struct ArrowArrayStream *s, char **why);
void given_free(Given *g);
#endif
