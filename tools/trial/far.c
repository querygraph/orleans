// far.c MB THREADS [huge]: what one read from memory costs when nothing is known of the place: within 2 MB, and anywhere
// in MB of memory, on pages of 4 KiB or, with `huge`, on huge ones if Linux gives them. 1,000 reads, each at a place that
// the one before decides: the measure that a checker's own report takes in the Arena. Then THREADS do the same at once,
// each on a way of its own that never comes back to a place. Prints nanoseconds a read.
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
// Goes on from *x, so that two calls never take the same way.
static double chain(const char* from, uint64_t lines, uint32_t n, uint64_t* x0) {
  uint64_t x = *x0; double t0 = now();
  for (uint32_t i = 0; i < n; i++) { uint64_t v; memcpy(&v, from + ((x >> 32) * lines >> 32) * 64, 8); x = x * 0x9E3779B97F4A7C15ull + v + i + 1; }
  double t = now() - t0; *x0 = x; return t * 1e9 / n;
}
static int cmp(const void* a, const void* b) { double x = *(const double*)a, y = *(const double*)b; return x < y ? -1 : x > y; }
static double median(double* v, int n) { qsort(v, n, sizeof *v, cmp); return v[n / 2]; }
static char* room; static uint64_t lines; static volatile int go, stop;
struct arg { uint64_t seed; double ns; };
static void* work(void* p) {
  struct arg* a = p; while (!go) ; uint64_t x = a->seed; double sum = 0; uint64_t n = 0;
  while (!stop) { sum += chain(room, lines, 1000, &x); n++; }
  a->ns = n ? sum / n : 0; return 0;
}
int main(int argc, char** argv) {
  uint64_t mb = argc > 1 ? strtoull(argv[1], 0, 10) : 2700; int threads = argc > 2 ? atoi(argv[2]) : 8; int huge = argc > 3;
  uint64_t size = mb << 20; lines = size / 64;
  room = mmap(0, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (room == MAP_FAILED) { perror("mmap"); return 1; }
  madvise(room, size, huge ? MADV_HUGEPAGE : MADV_NOHUGEPAGE);
  for (uint64_t k = 0; k < size; k += 4096) room[k] = (char)(k >> 12);
  double near[41], far[41]; uint64_t x = 0x243F6A8885A308D3ull;
  for (int r = 0; r < 41; r++) {
    near[r] = chain(room + ((uint64_t)(r + 3) * 61 % (mb / 2)) * (2 << 20), (2 << 20) / 64, 1000, &x);   // another 2 MB each time
    far[r] = chain(room, lines, 1000, &x);
  }
  printf("%llu MB on %s pages. A lone read: %.0f ns within 2 MB, %.0f ns anywhere (medians of 41 times 1,000 reads)",
         (unsigned long long)mb, huge ? "huge" : "small", median(near, 41), median(far, 41));
  pthread_t t[64]; struct arg a[64]; if (threads > 64) threads = 64;
  for (int k = 0; k < threads; k++) { a[k].seed = 0x13198A2E03707344ull * (2 * k + 3); pthread_create(&t[k], 0, work, &a[k]); }
  go = 1; struct timespec s = {1, 500000000}; nanosleep(&s, 0); stop = 1;
  double all[64]; for (int k = 0; k < threads; k++) { pthread_join(t[k], 0); all[k] = a[k].ns; }
  printf("; %.0f ns with %d threads at it, each on its own way\n", median(all, threads), threads);
  return 0;
}
