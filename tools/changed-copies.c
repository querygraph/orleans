/* Writes an export of format 3.2 anew, with changed copies of its definitions and theorems beside them.
 *
 *   changed-copies [-p | -r] IN OUT SEED COPIES [EVERY [ONLY]]
 *
 * Behind each EVERYth definition or theorem come COPIES copies of it, each with a name of its own, `NAME.orleansCopyNkK`, and one change.
 * N is the copy's number and K the kind of the change. All else stays as it is, but for the numbers of names, levels and terms, and nothing uses
 * a copy. So each copy is a question by itself: is this declaration right? tools/changed-copies.sh asks Orleans' kernels and Lean's.
 *
 * ONLY is a file with the numbers of the copies to write, one a line. With the same SEED these are the same copies, and the others are left out.
 *
 * With -p the copies are padded, and called `NAME.orleansPaddedN`: 33 to 132 binders more stand among those that the type and the value begin with. That is still
 * right, and what a term says of the variables before them it says past the 32 that a mask has room for. Where a file has such copies, only they are changed.
 *
 * With -r all changes are of kinds after which a declaration is still right.
 *
 * Changes in one place of the type or the value:
 *   1  another argument, which the same function has somewhere else
 *   2  another constant of the same type
 *   3  another variable, mostly of the same type
 *   4  another number
 *   5  a function's last two arguments the other way round
 *   6  another sort
 *   7  `a` for `f a`
 *   8  the same constant at other levels that the file has for it
 *   9  another type for a binder
 *  10  another field
 *  11  another structure's name in a projection
 *  12  another text
 *  13  `(fun x => b) v` for `let x := v; b`
 *  16  a level that the file needn't have: one more, one less, `imax` for `max` or the other way round, or the two sides exchanged
 *  19  a level too few or too many for a constant
 *  21  the place under 40 or 140 binders more, with values for them: this is still right
 *  22  the same, with a variable that doesn't follow
 *  23  the place in a `let` whose variable it doesn't name: this is still right
 *  24  a level said in another way, `max u u` for `u`: this is still right
 *  25  the place's constants, 40 at most, by variables of `let`s around it: this is still right
 * Changes in every place:
 *  14  a constant for another of its type
 *  15  a number for another
 * Changes of the declaration:
 *   0  the value of the declaration before it
 *  17  its own name as its value
 *  18  a level parameter fewer, or one of them twice
 *  20  a theorem for a definition, or the other way round
 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;

#define NONE 0xffffffffu
/* No change goes deeper into a term, nor to more parts of it. */
#define DEEP 3000
#define WIDE 20000

enum { BEFORE, ARGUMENT, CONSTANT, VARIABLE, NUMBER, SWAPPED, A_SORT, NO_FUNCTION, LEVELS, DOMAIN, FIELD, STRUCTURE, TEXT, NO_LET, CONSTANTS, NUMBERS, NEW_LEVEL,
       ITSELF, PARAMETERS, COUNT, THEOREM, WRAPPED, UNWRAPPED, IN_LET, SAME_LEVEL, LIFTED, KINDS };
/* How often each is tried, beside the others. */
static const u8 WEIGHT[KINDS] = {3, 10, 10, 10, 4, 8, 5, 4, 6, 6, 4, 2, 3, 3, 8, 3, 8, 1, 2, 2, 3, 5, 4, 2, 2, 3};
/* Those that keep a declaration right. */
static const u8 RIGHT[] = {WRAPPED, IN_LET, SAME_LEVEL, LIFTED};

enum { OTHER, BVAR, SORT, CONST, APP, LAM, PI, LET, PROJ, NAT, STR };

/* A term. APP: function, argument. LAM and PI: type, body, name. LET: type, value, body, name. PROJ: structure, index, name of the type.
 * CONST: name, hash of its levels, where these are in the file. SORT: level. BVAR: index. NAT: where its digits are in the file. A place in the
 * file is in two halves, the low one first. */
typedef struct {
    u32 a, b, c, d;
    u8 kind, info;
} Node;

/* `kind` is the first letter of the format's key, or 0 for the level 0. */
typedef struct {
    u32 a, b;
    char kind;
} Level;

/* The last things of a kind that went by. */
#define RING 4096
typedef struct {
    u32 at[RING], count;
} Ring;

static void fail(const char *what, const char *more) {
    fprintf(stderr, "changed-copies: %s %s\n", what, more);
    exit(2);
}

static void *many(size_t count, size_t size, int byte) {
    void *p = byte ? malloc(count * size) : calloc(count, size);
    if (!p) fail("no memory for", "the file's terms");
    return byte ? memset(p, byte, count * size) : p;
}

/* What the file has, by its own numbers. */
static const char *text;
static Node *nodes;
static Level *levels;
static u32 *last_args;            /* for a function, the last two arguments that it had */
static u32 *type_of, *last_const; /* for a name, its declaration's type, and its last two constants at different levels */
static u32 *named, *also_named;   /* for a type, the last name declared with it; for a name, the one before it with the same type */
static u32 *as_level;             /* for a name, the level that is this parameter */
static u32 variables[RING], nat_name = NONE;
static Ring numbers, sorts, texts, structures;

/* The new numbers of terms, names and levels, and the next ones. */
static u32 *new_term, *new_name, *new_level;
typedef struct {
    u32 terms, names, levels;
} Next;
static Next next = {0, 1, 1};
/* By a new number: how many of the variables around it a term may name. */
static u32 *loose;
static u64 loose_room;
/* The variables that padded copies name, by new numbers: they stand at the file's beginning, once for all, as an export has them. */
static u32 shared[512], share_count;

/* The output. No copy is as long as the room. */
#define ROOM (1 << 24)
static char *out;
static size_t used;
static int out_file;

static void flush_out(void) {
    for (size_t at = 0; at < used;) {
        ssize_t n = write(out_file, out + at, used - at);
        if (n <= 0) fail("can't write", "the output");
        at += n;
    }
    used = 0;
}

static inline void put(const char *p, size_t n) {
    if (used + n > ROOM) flush_out();
    if (n > ROOM) fail("a line is", "too long");
    memcpy(out + used, p, n);
    used += n;
}

#define PUT(s) put(s, sizeof(s) - 1)

static inline void put_number(u64 v) {
    char digits[24];
    int i = 24;
    do digits[--i] = '0' + v % 10;
    while (v /= 10);
    put(digits + i, 24 - i);
}

/* xorshift64*, begun anew for each copy, so that a copy doesn't depend on those before it. */
static u64 state;

static inline u64 next_random(void) {
    state ^= state >> 12;
    state ^= state << 25;
    state ^= state >> 27;
    return state * 2685821657736338717ull;
}

static inline u32 below(u32 n) { return (u32)(((next_random() >> 32) * (u64)n) >> 32); }

static inline void keep(Ring *ring, u32 id) { ring->at[ring->count++ % RING] = id; }

/* One of them that isn't `not`, or NONE. */
static u32 another(const Ring *ring, u32 not) {
    u32 one = ring->count ? ring->at[below(ring->count < RING ? ring->count : RING)] : not;
    return one == not ? NONE : one;
}

static inline u32 most(u32 a, u32 b) { return a > b ? a : b; }
static inline u32 under(u32 n) { return n ? n - 1 : 0; }

/* The next number for a term, of which `n` variables may be loose. */
static u32 new_number(u32 n) {
    if (next.terms >= loose_room) {
        loose_room = loose_room ? loose_room * 2 : 1 << 20;
        loose = realloc(loose, loose_room * sizeof(u32));
        if (!loose) fail("no memory for", "new terms");
    }
    loose[next.terms] = n;
    return next.terms++;
}

/* How many are loose in a term whose parts have these new numbers. */
static u32 loose_in(u8 kind, u32 a, u32 b, u32 c) {
    switch (kind) {
        case APP: return most(loose[a], loose[b]);
        case LAM: case PI: return most(loose[a], under(loose[b]));
        case LET: return most(most(loose[a], loose[b]), under(loose[c]));
        case PROJ: return loose[a];
        case BVAR: return a + 1;
        default: return 0;
    }
}

/* Writes a term whose parts have these new numbers, and gives its own. */
static u32 make(u8 kind, u8 info, u32 a, u32 b, u32 c, u32 d) {
    static const char *const BINDER[4] = {"default", "implicit", "strictImplicit", "instImplicit"};
    if (kind == BVAR && a < share_count) return shared[a];
    u32 id = new_number(loose_in(kind, a, b, c));
    switch (kind) {
        case APP:
            PUT("{\"app\":{\"arg\":"), put_number(b), PUT(",\"fn\":"), put_number(a), PUT("},\"ie\":"), put_number(id), PUT("}\n");
            break;
        case LAM:
            PUT("{\"ie\":"), put_number(id), PUT(",\"lam\":{\"binderInfo\":\""), put(BINDER[info], strlen(BINDER[info])), PUT("\",\"body\":"), put_number(b);
            PUT(",\"name\":"), put_number(c), PUT(",\"type\":"), put_number(a), PUT("}}\n");
            break;
        case PI:
            PUT("{\"forallE\":{\"binderInfo\":\""), put(BINDER[info], strlen(BINDER[info])), PUT("\",\"body\":"), put_number(b), PUT(",\"name\":"), put_number(c);
            PUT(",\"type\":"), put_number(a), PUT("},\"ie\":"), put_number(id), PUT("}\n");
            break;
        case LET:
            PUT("{\"ie\":"), put_number(id), PUT(",\"letE\":{\"body\":"), put_number(c), PUT(",\"name\":"), put_number(d), PUT(",\"nondep\":");
            if (info) PUT("true"); else PUT("false");
            PUT(",\"type\":"), put_number(a), PUT(",\"value\":"), put_number(b), PUT("}}\n");
            break;
        case PROJ:
            PUT("{\"ie\":"), put_number(id), PUT(",\"proj\":{\"idx\":"), put_number(b), PUT(",\"struct\":"), put_number(a), PUT(",\"typeName\":"), put_number(c), PUT("}}\n");
            break;
        case BVAR: PUT("{\"bvar\":"), put_number(a), PUT(",\"ie\":"), put_number(id), PUT("}\n"); break;
        case SORT: PUT("{\"ie\":"), put_number(id), PUT(",\"sort\":"), put_number(a), PUT("}\n"); break;
        default: fail("no such", "term");
    }
    return id;
}

static u64 number_at(const char *p) {
    u64 v = 0;
    while (*p >= '0' && *p <= '9') v = v * 10 + (*p++ - '0');
    return v;
}

/* One more or one less than a number of the file, or NONE if that is a long one. */
static u32 make_number(const Node *x) {
    const char *p = text + ((u64)x->b << 32 | x->a);
    int n = 0;
    while (p[n] >= '0' && p[n] <= '9') n++;
    if (n == 0 || n > 18) return NONE;
    u64 v = number_at(p);
    u32 id = new_number(0);
    PUT("{\"ie\":"), put_number(id), PUT(",\"natVal\":\""), put_number(v && below(2) ? v - 1 : v + 1), PUT("\"}\n");
    return id;
}

/* The numbers in a list of the file, or -1 if there are too many. */
#define MOST_LEVELS 32
static int list_at(const char *p, u32 *of) {
    int n = 0;
    while (*p != ']') {
        if (*p == ',') p++;
        if (n == MOST_LEVELS) return -1;
        of[n++] = (u32)number_at(p);
        while (*p >= '0' && *p <= '9') p++;
    }
    return n;
}

static const char *levels_of(const Node *x) { return text + ((u64)x->d << 32 | x->c); }

/* The constant with this new name at these new levels. */
static u32 make_constant(u32 name, const u32 *of, int n) {
    u32 id = new_number(0);
    PUT("{\"const\":{\"name\":"), put_number(name), PUT(",\"us\":[");
    for (int k = 0; k < n; k++) {
        if (k) PUT(",");
        put_number(of[k]);
    }
    PUT("]},\"ie\":"), put_number(id), PUT("}\n");
    return id;
}

/* A new level like `l`, a number of the file, but for one thing. */
static u32 make_level(u32 l) {
    const Level *x = &levels[l];
    u32 way = below(4);
    if (way == 2 && x->kind == 's') return new_level[x->a];
    u32 id = next.levels++;
    PUT("{\"il\":"), put_number(id);
    if (way < 2 && (x->kind == 'm' || x->kind == 'i')) {
        /* The other of the two, or the sides exchanged. */
        if ((x->kind == 'm') != (way == 0)) PUT(",\"max\":["); else PUT(",\"imax\":[");
        put_number(new_level[way ? x->b : x->a]), PUT(","), put_number(new_level[way ? x->a : x->b]), PUT("]}\n");
    } else PUT(",\"succ\":"), put_number(new_level[l]), PUT("}\n");
    return id;
}

/* A new level that is `l`, a number of the file, but doesn't say so. */
static u32 make_same_level(u32 l) {
    u32 id = next.levels++, way = below(4);
    PUT("{\"il\":"), put_number(id);
    if (way == 0) PUT(",\"imax\":["); else PUT(",\"max\":[");
    put_number(way == 1 ? 0 : new_level[l]), PUT(","), put_number(way == 2 ? 0 : new_level[l]), PUT("]}\n");
    return id;
}

/* The name of another constant of the same type, or NONE. With `at_levels` the file has it at the same levels. */
static u32 like(const Node *x, int at_levels) {
    if (type_of[x->a] == NONE) return NONE;
    u32 found = NONE, steps = below(8), looks = 0;
    for (u32 m = named[type_of[x->a]]; m != NONE && looks < 24; m = also_named[m], looks++) {
        u32 other = last_const[2 * (u64)m];
        if (m == x->a || (at_levels && (other == NONE || nodes[other].b != x->b))) continue;
        found = m;
        if (steps-- == 0) break;
    }
    return found;
}

/* A walk over all of a term for a change in every place, and what became of each part. Where variables move, a part counts anew for
 * each number of binders around it. */
static struct {
    int kind;
    u32 from, to; /* names for CONSTANTS, terms for NUMBERS; else `to` is by how much variables move */
    u32 made;     /* how many places were changed */
    u32 stamp, count;
    struct {
        u32 term, inner, stamp, is;
    } seen[1 << 16];
} walked;

/* The constants without levels that a place names, the first ones that the search meets, and for a name which of them it is, plus one. */
static u32 lifted[40], lifts, *lift_of;

static void find_constants(u32 t, int depth) {
    const Node *x = &nodes[t];
    if (lifts == sizeof lifted / sizeof *lifted || depth == DEEP || walked.count == WIDE) return;
    if (x->kind == CONST) {
        if (*levels_of(x) == ']' && type_of[x->a] != NONE && lift_of[x->a] == 0) lifted[lifts++] = t, lift_of[x->a] = lifts;
        return;
    }
    if (x->kind < APP || x->kind > PROJ) return;
    u32 at = (t * 0x9e3779b1u) >> 16;
    for (; walked.seen[at].stamp == walked.stamp; at = (at + 1) & 0xffff) if (walked.seen[at].term == t) return;
    walked.seen[at].term = t, walked.seen[at].stamp = walked.stamp, walked.count++;
    find_constants(x->a, depth + 1);
    if (x->kind != PROJ) find_constants(x->b, depth + 1);
    if (x->kind == LET) find_constants(x->c, depth + 1);
}

static void begin_walk(int kind, u32 from, u32 to) {
    walked.kind = kind, walked.from = from, walked.to = to, walked.made = 0, walked.count = 0, walked.stamp++;
}

/* The new number of a term after the walk's change, or NONE if it is too large. */
static u32 walk(u32 t, u32 inner, int depth) {
    const Node *x = &nodes[t];
    u32 is = new_term[t], a, b = 0, c = 0, of[MOST_LEVELS];
    int n, moves = walked.kind == WRAPPED || walked.kind == UNWRAPPED || walked.kind == LIFTED;
    if (moves && (walked.kind != LIFTED || x->kind == BVAR) ? loose[is] <= inner : x->kind == SORT || x->kind == BVAR || x->kind == STR || x->kind == OTHER) return is;
    if (!moves) inner = 0;
    u32 at = (t * 0x9e3779b1u ^ inner * 0x85ebca6bu) >> 16;
    for (; walked.seen[at].stamp == walked.stamp; at = (at + 1) & 0xffff) {
        if (walked.seen[at].term == t && walked.seen[at].inner == inner) return walked.seen[at].is;
    }
    if (depth == DEEP || walked.count++ == WIDE) return NONE;
    switch (x->kind) {
        case BVAR:
            n = walked.kind == UNWRAPPED && below(4) == 0;
            walked.made += n;
            is = make(BVAR, 0, x->a + walked.to - n, 0, 0, 0);
            break;
        case CONST:
            if (walked.kind == LIFTED && lift_of[x->a] && *levels_of(x) == ']') is = make(BVAR, 0, inner + lifts - lift_of[x->a], 0, 0, 0);
            if (walked.kind != CONSTANTS || x->a != walked.from) break;
            if ((n = list_at(levels_of(x), of)) < 0) return NONE;
            for (int k = 0; k < n; k++) of[k] = new_level[of[k]];
            walked.made++, is = make_constant(new_name[walked.to], of, n);
            break;
        case NAT:
            if (walked.kind == NUMBERS && t == walked.from) walked.made++, is = new_term[walked.to];
            break;
        default:
            if ((a = walk(x->a, inner, depth + 1)) == NONE) return NONE;
            if (x->kind != PROJ && (b = walk(x->b, inner + (x->kind == LAM || x->kind == PI), depth + 1)) == NONE) return NONE;
            if (x->kind == LET && (c = walk(x->c, inner + 1, depth + 1)) == NONE) return NONE;
            if (a == new_term[x->a] && (x->kind == PROJ || b == new_term[x->b]) && (x->kind != LET || c == new_term[x->c])) break;
            if (x->kind == LET) is = make(LET, x->info, a, b, c, new_name[x->d]);
            else if (x->kind == PROJ) is = make(PROJ, 0, a, x->b, new_name[x->c], 0);
            else is = make(x->kind, x->info, a, b, x->kind == APP ? 0 : new_name[x->c], 0);
    }
    /* Its place may have been taken meanwhile. */
    while (walked.seen[at].stamp == walked.stamp) at = (at + 1) & 0xffff;
    walked.seen[at].term = t, walked.seen[at].inner = inner, walked.seen[at].stamp = walked.stamp, walked.seen[at].is = is;
    return is;
}

/* The way down to a place in a term, how many binders are around each place of it, and their types, the outermost first. */
static u32 path[DEEP], around[DEEP], binders[DEEP];
static u8 child[DEEP];

/* Whether the change `kind` can be made at the `n`th place of the way. */
static int fits(int kind, int n) {
    const Node *x = &nodes[path[n]];
    int has_nat = nat_name != NONE && last_const[2 * (u64)nat_name] != NONE && numbers.count > 0;
    switch (kind) {
        case ARGUMENT: return x->kind == APP;
        case CONSTANT: case CONSTANTS: return x->kind == CONST;
        case LIFTED: return x->kind >= APP && x->kind <= PROJ;
        case LEVELS: return x->kind == CONST && last_const[2 * (u64)x->a + 1] != NONE;
        case COUNT: return x->kind == CONST && *levels_of(x) != ']';
        case NEW_LEVEL: case SAME_LEVEL: return x->kind == SORT || (x->kind == CONST && *levels_of(x) != ']');
        case VARIABLE: return x->kind == BVAR && around[n] > 1 && x->a < around[n];
        case NUMBER: case NUMBERS: return x->kind == NAT;
        case SWAPPED: return x->kind == APP && nodes[x->a].kind == APP && nodes[x->a].b != x->b;
        case A_SORT: return x->kind == SORT;
        case NO_FUNCTION: return x->kind == APP;
        case DOMAIN: return (x->kind == LAM || x->kind == PI) && around[n] > 0;
        case FIELD: case STRUCTURE: return x->kind == PROJ;
        case TEXT: return x->kind == STR;
        case NO_LET: return x->kind == LET;
        case WRAPPED: case IN_LET: return has_nat;
        case UNWRAPPED: return has_nat && loose[new_term[path[n]]] > 0;
        default: return 0;
    }
}

/* The new number of the term at the `n`th place of the way after the change, or NONE. */
static u32 change(int kind, int n) {
    const Node *x = &nodes[path[n]], *f;
    u32 other, depth = around[n], of[MOST_LEVELS + 1];
    int count;
    switch (kind) {
        case ARGUMENT:
            other = last_args[2 * (u64)x->a + below(2)];
            return other == NONE || other == x->b ? NONE : make(APP, 0, new_term[x->a], new_term[other], 0, 0);
        case CONSTANT: return (other = like(x, 1)) == NONE ? NONE : new_term[last_const[2 * (u64)other]];
        case LEVELS: other = last_const[2 * (u64)x->a + below(2)]; return nodes[other].b == x->b ? NONE : new_term[other];
        case NEW_LEVEL: case SAME_LEVEL: case COUNT: {
            if (x->kind == SORT) return other = kind == SAME_LEVEL ? make_same_level(x->a) : make_level(x->a), make(SORT, 0, other, 0, 0, 0);
            if ((count = list_at(levels_of(x), of)) < 1) return NONE;
            u32 which = below(count), old = of[which];
            for (int k = 0; k < count; k++) of[k] = new_level[of[k]];
            if (kind == NEW_LEVEL) of[which] = make_level(old);
            else if (kind == SAME_LEVEL) of[which] = make_same_level(old);
            else if (below(2)) of[count++] = of[which];
            else count--;
            return make_constant(new_name[x->a], of, count);
        }
        case VARIABLE: {
            u32 same = NONE, seen = 0;
            for (u32 j = 0; j < depth; j++) {
                if (j != x->a && binders[depth - 1 - j] == binders[depth - 1 - x->a] && below(++seen) == 0) same = j;
            }
            if (same == NONE || below(5) == 0) same = below(depth);
            if (same == x->a) return NONE;
            return same < RING && variables[same] != NONE ? new_term[variables[same]] : make(BVAR, 0, same, 0, 0, 0);
        }
        case NUMBER: other = below(2) ? NONE : another(&numbers, path[n]); return other == NONE ? make_number(x) : new_term[other];
        case SWAPPED: f = &nodes[x->a]; return other = make(APP, 0, new_term[f->a], new_term[x->b], 0, 0), make(APP, 0, other, new_term[f->b], 0, 0);
        case A_SORT: other = another(&sorts, path[n]); return other == NONE ? NONE : new_term[other];
        case NO_FUNCTION: return new_term[x->b];
        case DOMAIN: other = binders[below(depth)]; return other == x->a ? NONE : make(x->kind, x->info, new_term[other], new_term[x->b], new_name[x->c], 0);
        case FIELD: return make(PROJ, 0, new_term[x->a], x->b ? x->b - 1 : 1, new_name[x->c], 0);
        case STRUCTURE: other = another(&structures, x->c); return other == NONE ? NONE : make(PROJ, 0, new_term[x->a], x->b, new_name[other], 0);
        case TEXT: other = another(&texts, path[n]); return other == NONE ? NONE : new_term[other];
        case NO_LET: return other = make(LAM, 0, new_term[x->a], new_term[x->c], new_name[x->d], 0), make(APP, 0, other, new_term[x->b], 0, 0);
        case WRAPPED: case UNWRAPPED: {
            u32 more = below(2) ? 40 : 140, type = new_term[last_const[2 * (u64)nat_name]], value = new_term[another(&numbers, NONE)];
            begin_walk(kind, 0, more);
            u32 is = walk(path[n], 0, 0);
            if (is == NONE || (kind == UNWRAPPED && walked.made == 0)) return NONE;
            for (u32 k = 0; k < more; k++) is = make(LAM, 0, type, is, 0, 0);
            for (u32 k = 0; k < more; k++) is = make(APP, 0, is, value, 0, 0);
            return is;
        }
        case LIFTED:
            lifts = 0, begin_walk(LIFTED, 0, 0), find_constants(path[n], 0);
            begin_walk(LIFTED, 0, lifts);
            other = lifts ? walk(path[n], 0, 0) : NONE;
            for (u32 k = lifts; k-- > 0;) {
                const Node *y = &nodes[lifted[k]];
                lift_of[y->a] = 0;
                if (other != NONE) other = make(LET, 0, new_term[type_of[y->a]], new_term[lifted[k]], other, 0);
            }
            return other;
        case IN_LET:
            begin_walk(WRAPPED, 0, 1);
            other = walk(path[n], 0, 0);
            return other == NONE ? NONE : make(LET, 0, new_term[last_const[2 * (u64)nat_name]], new_term[another(&numbers, NONE)], other, 0);
        default: return NONE;
    }
}

/* Goes down from `root` to a leaf by chance, and gives a place where the change can be made, each as likely, or -1. */
static int descend(u32 root, int kind) {
    u32 at = root, depth = 0, found = 0;
    int place = -1;
    for (int n = 0; n < DEEP; n++) {
        const Node *x = &nodes[at];
        path[n] = at, around[n] = depth;
        if (fits(kind, n) && below(++found) == 0) place = n;
        int c;
        switch (x->kind) {
            case APP: c = below(100) < 55; break;
            case LAM: case PI: c = below(100) < 75; break;
            case LET: c = below(3); break;
            case PROJ: c = 0; break;
            default: return place;
        }
        child[n] = c;
        if (x->kind != APP && c == (x->kind == LET ? 2 : 1)) binders[depth++] = x->a;
        at = c == 0 ? x->a : c == 1 ? x->b : x->c;
    }
    return place;
}

/* The whole term once more, when what is at the `n`th place of the way has become `at`. */
static u32 rebuild(int n, u32 at) {
    while (n-- > 0) {
        const Node *y = &nodes[path[n]];
        int c = child[n];
        u32 a = c == 0 ? at : new_term[y->a];
        switch (y->kind) {
            case APP: at = make(APP, 0, a, c == 1 ? at : new_term[y->b], 0, 0); break;
            case LET: at = make(LET, y->info, a, c == 1 ? at : new_term[y->b], c == 2 ? at : new_term[y->c], new_name[y->d]); break;
            case PROJ: at = make(PROJ, 0, a, y->b, new_name[y->c], 0); break;
            default: at = make(y->kind, y->info, a, c == 1 ? at : new_term[y->b], new_name[y->c], 0);
        }
    }
    return at;
}

static const char *find(const char *p, const char *end, const char *key) { return memmem(p, end - p, key, strlen(key)); }

/* What stands after this text in a line. */
static const char *behind(const char *p, const char *end, const char *key) {
    const char *at = find(p, end, key);
    if (!at) fail("a line without", key);
    return at + strlen(key);
}

static u32 field(const char *p, const char *end, const char *key) { return (u32)number_at(behind(p, end, key)); }

static u64 hash(const char *p, const char *end) {
    u64 h = 14695981039346656037ull;
    for (; p < end; p++) h = (h ^ (u8)*p) * 1099511628211ull;
    return h;
}

/* Writes a line with the new numbers. A declaration's names and types are kept. */
static void copy_line(const char *p, const char *end, int is_decl) {
    static const struct {
        const char *key;
        u32 **of;
    } NUMBERED[] = {{"in", &new_name}, {"pre", &new_name}, {"name", &new_name}, {"all", &new_name}, {"levelParams", &new_name}, {"ctors", &new_name},
        {"induct", &new_name}, {"ctor", &new_name}, {"param", &new_name}, {"typeName", &new_name}, {"ie", &new_term}, {"arg", &new_term}, {"fn", &new_term},
        {"type", &new_term}, {"body", &new_term}, {"value", &new_term}, {"struct", &new_term}, {"rhs", &new_term}, {"il", &new_level}, {"us", &new_level},
        {"sort", &new_level}, {"succ", &new_level}, {"max", &new_level}, {"imax", &new_level}};
    const u32 *of = 0;
    const char *from = p;
    char key[16] = "";
    u32 name = NONE;
    while (p < end) {
        if (*p == '"') {
            const char *s = ++p;
            while (*p != '"') p += *p == '\\' ? 2 : 1;
            size_t n = p++ - s;
            if (*p != ':') continue;
            of = 0;
            if (n >= sizeof key) continue;
            memcpy(key, s, n), key[n] = 0;
            for (size_t k = 0; k < sizeof NUMBERED / sizeof *NUMBERED; k++) if (!strcmp(key, NUMBERED[k].key)) of = *NUMBERED[k].of;
        } else if (of && *p >= '0' && *p <= '9') {
            u32 v = (u32)number_at(p);
            put(from, p - from);
            put_number(of[v]);
            if (is_decl && !strcmp(key, "name")) name = v;
            if (is_decl && !strcmp(key, "type") && name != NONE && type_of[name] == NONE) type_of[name] = v, also_named[name] = named[v], named[v] = name;
            while (*p >= '0' && *p <= '9') p++;
            from = p;
        } else p++;
    }
    put(from, p - from);
    PUT("\n");
}

/* Reads a line that is a term, and gives the term's number, or NONE. */
static u32 read_term(const char *l, const char *end, Node *x) {
    if (!memcmp(l, "{\"app\":{\"arg\":", 14)) {
        const char *q = memchr(l, ',', end - l), *r = memchr(l, '}', end - l);
        x->kind = APP, x->b = number_at(l + 14), x->a = number_at(q + 6);
        return number_at(r + 7);
    }
    if (!memcmp(l, "{\"bvar\":", 8)) return x->kind = BVAR, x->a = number_at(l + 8), field(l, end, "\"ie\":");
    if (!memcmp(l, "{\"const\":", 9)) {
        const char *us = behind(l, end, "\"us\":[");
        x->kind = CONST, x->a = field(l, end, "\"name\":"), x->b = (u32)hash(us, memchr(us, ']', end - us));
        x->c = (u32)(us - text), x->d = (u32)((us - text) >> 32);
        return field(l, end, "\"ie\":");
    }
    if (!memcmp(l, "{\"byteArrayVal\":", 16)) return field(l, end, "\"ie\":");
    int is_first = !memcmp(l, "{\"ie\":", 6);
    if (!is_first && memcmp(l, "{\"forallE\":", 11)) return NONE;
    u32 id = is_first ? (u32)number_at(l + 6) : field(l, end, "\"ie\":");
    const char *q = is_first ? (const char *)memchr(l, ',', end - l) + 1 : l + 1;
    if (!memcmp(q, "\"lam\"", 5) || !is_first) {
        x->kind = is_first ? LAM : PI, x->a = field(q, end, "\"type\":"), x->b = field(q, end, "\"body\":"), x->c = field(q, end, "\"name\":");
        x->info = find(q, end, "\"default\"") ? 0 : find(q, end, "\"implicit\"") ? 1 : find(q, end, "\"strictImplicit\"") ? 2 : 3;
    } else if (!memcmp(q, "\"letE\"", 6)) {
        x->kind = LET, x->a = field(q, end, "\"type\":"), x->b = field(q, end, "\"value\":"), x->c = field(q, end, "\"body\":"), x->d = field(q, end, "\"name\":");
        x->info = find(q, end, "\"nondep\":true") != 0;
    } else if (!memcmp(q, "\"proj\"", 6)) {
        x->kind = PROJ, x->a = field(q, end, "\"struct\":"), x->b = field(q, end, "\"idx\":"), x->c = field(q, end, "\"typeName\":");
    } else if (!memcmp(q, "\"natVal\"", 8)) {
        u64 at = q + 10 - text;
        x->kind = NAT, x->a = (u32)at, x->b = (u32)(at >> 32);
    } else if (!memcmp(q, "\"strVal\"", 8)) x->kind = STR;
    else if (!memcmp(q, "\"sort\"", 6)) x->kind = SORT, x->a = number_at(q + 7);
    else fail("this isn't for", "an export with metadata");
    return id;
}

/* Reads a line that is a level. */
static void read_level(const char *l, const char *end) {
    const char *key = (const char *)memchr(l, ',', end - l) + 2, *p = strchr(key, ':') + 1;
    u32 id = (u32)number_at(l + 6);
    Level *x = &levels[id];
    x->kind = *key;
    x->a = (u32)number_at(*p == '[' ? p + 1 : p);
    if (*p == '[') x->b = (u32)number_at(strchr(p, ',') + 1);
    if (x->kind == 'p') as_level[x->a] = id;
    new_level[id] = next.levels++;
}

/* Keeps what a change may take from the term. */
static void remember(u32 id, const Node *x) {
    if (x->kind == BVAR && x->a < RING) variables[x->a] = id;
    else if (x->kind == NAT) keep(&numbers, id);
    else if (x->kind == SORT) keep(&sorts, id);
    else if (x->kind == STR) keep(&texts, id);
    else if (x->kind == PROJ) keep(&structures, x->c);
    else if (x->kind == APP) {
        u32 *of = last_args + 2 * (u64)x->a;
        if (of[0] != x->b) of[1] = of[0], of[0] = x->b;
    } else if (x->kind == CONST) {
        u32 *of = last_const + 2 * (u64)x->a;
        if (of[0] == NONE || nodes[of[0]].b != x->b) of[1] = of[0], of[0] = id;
    }
}

/* A definition or theorem in a line of the file. */
typedef struct {
    u32 name, type, value, params[MOST_LEVELS + 1];
    int count, is_def;
    const char *line, *end;
} Declared;

/* What a copy says in place of what the file does, in new numbers. */
typedef struct {
    u32 type, value;
    int is_def, names_itself;
} Copy;

/* Makes the change `kind` to the declaration, whose parameters it may change too. Whether it could. */
static int change_declaration(int kind, Declared *d, u32 before, Copy *copy) {
    switch (kind) {
        case BEFORE:
            if (before == NONE || before == d->value) return 0;
            copy->value = new_term[before];
            return 1;
        case PARAMETERS:
            if (d->count == 0) return 0;
            if (below(2)) d->params[d->count++] = d->params[0]; else d->count--;
            return 1;
        case THEOREM: copy->is_def = !d->is_def; return 1;
        case ITSELF: copy->names_itself = 1; return 1;
    }
    int in_type = below(2), place = descend(in_type ? d->type : d->value, kind);
    if (place < 0) return 0;
    if (kind == CONSTANTS || kind == NUMBERS) {
        u32 at = path[place], from = kind == CONSTANTS ? nodes[at].a : at, to = kind == CONSTANTS ? like(&nodes[at], 0) : another(&numbers, at);
        begin_walk(kind, from, to);
        return to != NONE && (copy->type = walk(d->type, 0, 0)) != NONE && (copy->value = walk(d->value, 0, 0)) != NONE;
    }
    u32 is = change(kind, place);
    if (is == NONE) return 0;
    /* Before `loose` is read: this may move it. */
    is = rebuild(place, is);
    if (loose[is] != 0) return 0;
    *(in_type ? &copy->type : &copy->value) = is;
    return 1;
}

static u32 made, tried, made_of[KINDS];
static u8 *only;
static int stays_right;

/* Writes what a copy says, with this at the end of its name. */
static void write_declaration(const Declared *d, Copy copy, const char *part) {
    u32 id = next.names++;
    PUT("{\"in\":"), put_number(id), PUT(",\"str\":{\"pre\":"), put_number(new_name[d->name]), PUT(",\"str\":\""), put(part, strlen(part)), PUT("\"}}\n");
    if (copy.names_itself) {
        u32 of[MOST_LEVELS];
        for (int k = 0; k < d->count; k++) of[k] = as_level[d->params[k]] == NONE ? 0 : new_level[as_level[d->params[k]]];
        copy.value = make_constant(id, of, d->count);
    }
    if (copy.is_def) PUT("{\"def\":{\"all\":["); else PUT("{\"thm\":{\"all\":[");
    put_number(id), PUT("],");
    if (copy.is_def && d->is_def) {
        const char *hints = find(d->line, d->end, "\"hints\":");
        put(hints, find(d->line, d->end, "\"levelParams\":[") - hints);
    } else if (copy.is_def) PUT("\"hints\":{\"regular\":1},");
    PUT("\"levelParams\":[");
    for (int k = 0; k < d->count; k++) {
        if (k) PUT(",");
        put_number(new_name[d->params[k]]);
    }
    PUT("],\"name\":"), put_number(id);
    if (copy.is_def) PUT(",\"safety\":\"safe\"");
    PUT(",\"type\":"), put_number(copy.type), PUT(",\"value\":"), put_number(copy.value), PUT("}}\n");
    made++;
}

/* The type and the value with binders more among those that both begin with. Whether there are any. */
static int pad(const Declared *d, Copy *copy) {
    u32 t = d->type, v = d->value, n = 0, both[DEEP][2];
    for (; n < DEEP && nodes[t].kind == PI && nodes[v].kind == LAM; n++) both[n][0] = t, both[n][1] = v, t = nodes[t].b, v = nodes[v].b;
    if (n == 0) return 0;
    u32 at = 1 + below(n), more = 33 + below(100);
    if (at < n) t = both[at][0], v = both[at][1];
    begin_walk(WRAPPED, 0, more);
    if ((t = walk(t, 0, 0)) == NONE || (v = walk(v, 0, 0)) == NONE) return 0;
    u32 prop = make(SORT, 0, 0, 0, 0, 0);
    for (u32 k = 0; k < more; k++) t = make(PI, 0, prop, t, 0, 0), v = make(LAM, 0, prop, v, 0, 0);
    while (at-- > 0) {
        const Node *p = &nodes[both[at][0]], *f = &nodes[both[at][1]];
        t = make(PI, p->info, new_term[p->a], t, new_name[p->c], 0), v = make(LAM, f->info, new_term[f->a], v, new_name[f->c], 0);
    }
    copy->type = t, copy->value = v;
    return 1;
}

static void write_padded(const Declared *d, u64 seed) {
    char part[40];
    snprintf(part, sizeof part, "orleansPadded%u", tried++);
    state = (seed * 1000003 + tried) * 0x9e3779b97f4a7c15ull | 1;
    next_random();
    flush_out();
    Next first = next;
    Copy copy = {.is_def = d->is_def};
    if (pad(d, &copy)) write_declaration(d, copy, part);
    else used = 0, next = first;
}

/* Writes a changed copy of the declaration. `before` is the value of the one before it, or NONE. */
static void write_copy(Declared d, u64 seed, u32 before) {
    u32 number = tried++;
    int kind = 0, total = 0;
    for (int k = 0; k < KINDS; k++) total += WEIGHT[k];
    state = (seed * 1000003 + number + 1) * 0x9e3779b97f4a7c15ull | 1;
    next_random();
    /* What is written for nothing is taken back. */
    flush_out();
    Next first = next;
    Copy copy;
    int is_made = 0;
    for (int k = 0; k < 60 && !is_made; k++) {
        /* A few times on other ways down for the same change. */
        if (k % 4 == 0) for (int left = below(total), j = 0; left >= 0; left -= WEIGHT[j++]) kind = j;
        if (k % 4 == 0 && stays_right) kind = RIGHT[below(sizeof RIGHT)];
        used = 0, next = first;
        copy = (Copy){new_term[d.type], new_term[d.value], d.is_def, 0};
        is_made = change_declaration(kind, &d, before, &copy);
    }
    if (!is_made || (only && !(number < 1 << 25 && only[number]))) {
        used = 0, next = first;
        return;
    }
    char part[40];
    snprintf(part, sizeof part, "orleansCopy%uk%d", number, kind);
    write_declaration(&d, copy, part);
    made_of[kind]++;
}

int main(int argc, char **argv) {
    int pads = argc > 1 && !strcmp(argv[1], "-p");
    stays_right = argc > 1 && !strcmp(argv[1], "-r");
    argc -= pads + stays_right, argv += pads + stays_right;
    if (argc < 5) fail("[-p | -r] IN OUT SEED COPIES", "[EVERY [ONLY]]");
    struct stat st;
    int in = open(argv[1], O_RDONLY);
    if (in < 0 || fstat(in, &st)) fail("can't read", argv[1]);
    text = mmap(0, st.st_size, PROT_READ, MAP_PRIVATE, in, 0);
    out_file = open(argv[2], O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (text == MAP_FAILED || out_file < 0) fail("can't open", argv[2]);
    u64 seed = strtoull(argv[3], 0, 10);
    int copies = atoi(argv[4]), every = argc > 5 ? atoi(argv[5]) : 1;
    if (argc > 6) {
        FILE *f = fopen(argv[6], "r");
        unsigned long n;
        if (!f) fail("can't read", argv[6]);
        only = many(1 << 25, 1, 0);
        while (fscanf(f, "%lu", &n) == 1) if (n < 1 << 25) only[n] = 1;
        fclose(f);
    }
    const char *end = text + st.st_size;
    size_t lines = 2;
    for (const char *p = text; (p = memchr(p, '\n', end - p)); p++) lines++;
    out = many(ROOM, 1, 0);
    nodes = many(lines, sizeof(Node), 0), levels = many(lines, sizeof(Level), 0);
    new_term = many(lines, 4, 0), new_name = many(lines, 4, 0), new_level = many(lines, 4, 0);
    last_args = many(lines, 8, 0xff), last_const = many(lines, 8, 0xff), as_level = many(lines, 4, 0xff);
    lift_of = many(lines, 4, 0), type_of = many(lines, 4, 0xff), named = many(lines, 4, 0xff), also_named = many(lines, 4, 0xff);
    u8 *padded = many(lines, 1, 0);
    int some_padded = 0;
    memset(variables, 0xff, sizeof variables);
    u32 count = 0, before = NONE;
    u64 before_params = 0;
    for (const char *l = text, *after; l < end; l = after) {
        const char *stop = memchr(l, '\n', end - l);
        if (!stop) stop = end;
        after = stop + 1;
        if (stop - l < 8) fail("a line is", "too short");
        Node x = {0};
        u32 id;
        int is_decl = 0;
        if (!memcmp(l, "{\"in\":", 6)) {
            id = (u32)number_at(l + 6), new_name[id] = next.names++;
            if (find(l, stop, "{\"pre\":0,\"str\":\"Nat\"}")) nat_name = id;
            if (find(l, stop, "\"str\":\"orleansPadded")) padded[id] = some_padded = 1;
        } else if (!memcmp(l, "{\"il\":", 6)) read_level(l, stop);
        else if ((id = read_term(l, stop, &x)) != NONE) {
            if (id >= lines) fail("a term's number is", "too large");
            nodes[id] = x;
            /* The parts are written already. */
            u32 a = x.kind == BVAR ? x.a : new_term[x.kind >= APP && x.kind <= PROJ ? x.a : 0], b = new_term[x.kind >= APP && x.kind <= LET ? x.b : 0];
            new_term[id] = new_number(loose_in(x.kind, a, b, new_term[x.kind == LET ? x.c : 0]));
            remember(id, &x);
        } else is_decl = memcmp(l, "{\"meta\":", 8) != 0;
        copy_line(l, stop, is_decl);
        while (pads && share_count < sizeof shared / sizeof *shared) shared[share_count] = make(BVAR, 0, share_count, 0, 0, 0), share_count++;
        int is_thm = !memcmp(l, "{\"thm\":", 7);
        if (!is_thm && (memcmp(l, "{\"def\":", 7) || !find(l, stop, "\"safety\":\"safe\""))) continue;
        Declared d = {.name = field(l, stop, "\"name\":"), .type = field(l, stop, "\"type\":"), .value = field(l, stop, "\"value\":"), .is_def = !is_thm, .line = l, .end = stop};
        const char *params = behind(l, stop, "\"levelParams\":[");
        u64 now = hash(params, memchr(params, ']', stop - params));
        d.count = list_at(params, d.params);
        int is_wanted = !some_padded || padded[d.name];
        if (is_wanted && count++ % every == 0 && d.count >= 0) {
            for (int k = 0; k < copies; k++) if (pads) write_padded(&d, seed); else write_copy(d, seed, before_params == now ? before : NONE);
        }
        before = d.value, before_params = now;
    }
    flush_out();
    printf("%u definitions and theorems, %u changed copies;", count, made);
    for (int k = 0; k < KINDS; k++) if (made_of[k]) printf(" %u of kind %d", made_of[k], k);
    printf("\n");
    return 0;
}
