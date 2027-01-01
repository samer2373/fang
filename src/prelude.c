// Fang release runtime. On Linux it stands alone; elsewhere it uses the system's C library (see platform.c).
// A Linux program that uses C libraries (FANG_C) has one too, but still talks to the kernel by itself; so does a library for other languages (FANG_LIB).
#ifdef __linux__
#define RT_LINUX 1
#else
#define RT_LINUX 0
#endif
#if RT_LINUX && !defined(FANG_C) && !defined(FANG_LIB)
#define RT_FREE 1
#else
#define RT_FREE 0
#endif
#if RT_FREE
#elif RT_LINUX
#include <pthread.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#elif defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define UNICODE
#define _WIN32_WINNT 0x0A00
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <shellapi.h>
#include <wincrypt.h>
#include <mmsystem.h>
#include <tlhelp32.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#undef far // names of ours, and empty words in there
#undef near
BOOLEAN NTAPI SystemFunction036(PVOID, ULONG);
#else
#ifdef __APPLE__
#define _DARWIN_C_SOURCE 1
#include <mach-o/dyld.h>
#include <sys/random.h>
#endif
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <dirent.h>
#include <poll.h>
#include <sys/stat.h>
#ifndef __wasi__
#include <signal.h>
#include <pthread.h>
#include <sys/types.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/event.h>
#include <sys/file.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <sys/sysctl.h>
#include <netinet/in.h>
#include <netdb.h>
#include <netinet/tcp.h>
#ifndef MAP_NORESERVE
#define MAP_NORESERVE 0
#endif
#endif
#endif
#if defined(FANG_LIB) && !defined(__wasm__)
#define __USE_MINGW_SETJMP_NON_SEH 1
#include <setjmp.h>
#endif
typedef signed char i8; typedef short i16; typedef int i32; typedef long long i64;
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;
#if __SIZEOF_POINTER__ == 8
typedef u64 rt_size;
#else
typedef unsigned long rt_size;
#endif
#if defined(__aarch64__) || defined(_M_ARM64)
#define RT_CPU 1
#elif defined(__riscv)
#define RT_CPU 2
#elif defined(__wasm__)
#define RT_CPU 3
#else
#define RT_CPU 0
#endif
#if RT_LINUX
#define RT_HOST RT_CPU
#elif defined(__APPLE__)
#define RT_HOST (16 | RT_CPU)
#elif defined(_WIN32)
#define RT_HOST (32 | RT_CPU)
#elif defined(__wasi__)
#define RT_HOST (48 | RT_CPU)
#else
#define RT_HOST (64 | RT_CPU)
#endif
#if defined(_WIN32)
#define RT_GROWS 1 // an arena starts small there and asks for more
#elif RT_LINUX && RT_CPU <= 1
#define RT_ASKS 1  // the same, to ask for huge pages as long as the system has some at hand
#endif
typedef float f32; typedef double f64; typedef _Bool b8;
#define INL static inline __attribute__((always_inline))
#if defined(__has_attribute) && defined(FANG_TRACE)
#if __has_attribute(nomerge) // two calls made one would hide which of them it was
#define COLD __attribute__((cold, noinline, noreturn, nomerge))
#endif
#endif
#ifndef COLD
#define COLD __attribute__((cold, noinline, noreturn))
#endif
// A library is a guest in somebody else's process, see src/library.c: what would end a program only ends the call, its last words are kept for the
// host, and nothing is changed that belongs to the host: signals, limits, other processes.
#ifdef FANG_LIB
static i32 rt_failing; // a call is being given up
COLD static void rt_leave(i64 code);
static i64 rt_note(i64 p, i64 n);
#define RT_GUEST(n, a, b, c) do { if (n == 231) rt_leave(a); if (n == 1 && a == 2 && __atomic_load_n(&rt_failing, __ATOMIC_RELAXED)) return rt_note(b, c); \
  if (n == 13 || n == 33 || n == 38 || n == 57 || n == 59 || n == 62 || n == 131 || n == 157 || n == 302 || n == 1002) return -38; } while (0)
#else
#define RT_GUEST(n, a, b, c) (void)0
#endif
#define LIKELY(x) __builtin_expect(!!(x), 1)
#define UNLIKELY(x) __builtin_expect(!!(x), 0)
typedef struct { u8 *p; i64 n; } str;
// where the pointer of an empty text or list leads to in an optional, in which 0 is `none`
__attribute__((unused)) static const u64 rt_empty[1];
typedef struct { void *p; i64 n; } anyslice;
#define NOIDIOM __attribute__((no_builtin("memcpy", "memset", "memmove", "memcmp")))
typedef long long v32 __attribute__((vector_size(32), aligned(1), may_alias));
typedef u64 u64u __attribute__((aligned(1), may_alias));
typedef i64 i64u __attribute__((aligned(1), may_alias));
#if RT_FREE
// The last bytes are never taken one by one: a piece of full size that ends where the block ends lies partly over what is done already. It is read before anything is
// written, as the two blocks may overlap when these are called from memmove.
typedef long long v16 __attribute__((vector_size(16), aligned(1), may_alias));
typedef u32 u32u __attribute__((aligned(1), may_alias));
typedef u16 u16u __attribute__((aligned(1), may_alias));
#define BOTH_ENDS(T) { T x = *(const T *)b, y = *(const T *)(b + n - sizeof(T)); *(T *)a = x; *(T *)(a + n - sizeof(T)) = y; return; }
INL void rt_few(u8 *a, const u8 *b, rt_size n) { // up to 64
  if (n > 32) BOTH_ENDS(v32)
  if (n >= 16) BOTH_ENDS(v16)
  if (n >= 8) BOTH_ENDS(u64u)
  if (n >= 4) BOTH_ENDS(u32u)
  if (n >= 2) BOTH_ENDS(u16u)
  if (n) *a = *b;
}
NOIDIOM __attribute__((used)) void *memcpy(void *d, const void *s, rt_size n) {
  u8 *a = d; const u8 *b = s;
  if (n <= 64) { rt_few(a, b, n); return d; }
#ifdef __x86_64__
  if (n >= 2048) { __asm__ volatile("rep movsb" : "+D"(a), "+S"(b), "+c"(n)::"memory"); return d; }
#endif
  v32 last = *(const v32 *)(b + n - 32); u8 *end = a + n - 32;
  do { *(v32 *)a = *(const v32 *)b; a += 32; b += 32; } while (a < end);
  *(v32 *)end = last;
  return d;
}
NOIDIOM __attribute__((used)) void *memset(void *d, int c, rt_size n) {
  u8 *a = d;
#ifdef __x86_64__
  if (n >= 2048) { __asm__ volatile("rep stosb" : "+D"(a), "+c"(n) : "a"(c) : "memory"); return d; }
#endif
  u64 w = (u8)c * 0x0101010101010101ull; v32 v = {w, w, w, w};
  if (n >= 32) { u8 *end = a + n - 32; while (a < end) { *(v32 *)a = v; a += 32; } *(v32 *)end = v; return d; }
  if (n >= 16) { *(v16 *)a = *(v16 *)(a + n - 16) = (v16){w, w}; return d; }
  if (n >= 8) { *(u64u *)a = *(u64u *)(a + n - 8) = w; return d; }
  if (n >= 4) { *(u32u *)a = *(u32u *)(a + n - 4) = (u32)w; return d; }
  if (n >= 2) { *(u16u *)a = *(u16u *)(a + n - 2) = (u16)w; return d; }
  if (n) *a = (u8)c;
  return d;
}
NOIDIOM __attribute__((used)) void *memmove(void *d, const void *s, rt_size n) {
  u8 *a = d; const u8 *b = s;
  if (n <= 64) { rt_few(a, b, n); return d; }
  if ((u64)(a - b) >= n) return memcpy(d, s, n);
  v32 first = *(const v32 *)b;
  while (n > 32) { n -= 32; *(v32 *)(a + n) = *(const v32 *)(b + n); }
  *(v32 *)a = first;
  return d;
}
// (the first byte counts most, and comes last in a number: all processors here are of that kind)
INL int rt_less(u64 x, u64 y) { x = __builtin_bswap64(x); y = __builtin_bswap64(y); return (x > y) - (x < y); }
NOIDIOM __attribute__((used)) int memcmp(const void *x, const void *y, rt_size n) {
  const u8 *a = x, *b = y;
  if (n >= 8) {
    const u8 *end = a + n - 8;
    for (; a < end; a += 8, b += 8) if (*(const u64u *)a != *(const u64u *)b) return rt_less(*(const u64u *)a, *(const u64u *)b);
    b -= a - end; return rt_less(*(const u64u *)end, *(const u64u *)b);
  }
  if (n >= 4) return rt_less(*(const u32u *)a | (u64)*(const u32u *)(a + n - 4) << 32, *(const u32u *)b | (u64)*(const u32u *)(b + n - 4) << 32);
  for (rt_size i = 0; i < n; i++) if (a[i] != b[i]) return a[i] - b[i];
  return 0;
}
__attribute__((used)) int bcmp(const void *x, const void *y, rt_size n) { return memcmp(x, y, n); }
// What clang may call for by itself: it turns some loops into strlen or a closed form with a 128-bit division.
NOIDIOM __attribute__((used)) u64 strlen(const char *s) { u64 n = 0; while (s[n]) { n++; __asm__ volatile("" ::: "memory"); } return n; }
typedef unsigned __int128 u128;
static u128 rt_divmod(u128 a, u128 b, u128 *rem) {
  u128 q = 0, r = 0;
#ifdef __x86_64__
  if (!(u64)(b >> 64) && (u64)(a >> 64) < (u64)b) {
    u64 lo, hi; __asm__("divq %4" : "=a"(lo), "=d"(hi) : "a"((u64)a), "d"((u64)(a >> 64)), "r"((u64)b) : "cc");
    *rem = hi; return lo;
  }
#endif
  for (int i = 127; i >= 0; i--) { r = r << 1 | (a >> i & 1); if (r >= b) { r -= b; q |= (u128)1 << i; } }
  *rem = r; return q;
}
__attribute__((used)) u128 __udivti3(u128 a, u128 b) { u128 r; return rt_divmod(a, b, &r); }
__attribute__((used)) u128 __umodti3(u128 a, u128 b) { u128 r; rt_divmod(a, b, &r); return r; }
__attribute__((used)) __int128 __divti3(__int128 a, __int128 b) { u128 r, q = rt_divmod(a < 0 ? -(u128)a : a, b < 0 ? -(u128)b : b, &r); return (a < 0) != (b < 0) ? -q : q; }
__attribute__((used)) __int128 __modti3(__int128 a, __int128 b) { u128 r; rt_divmod(a < 0 ? -(u128)a : a, b < 0 ? -(u128)b : b, &r); return a < 0 ? -r : r; }
#endif
// Linux may empty the scalable vector registers in every system call, so the compiler must not keep anything in them across one.
// (Without this, a worker thread that had slept added up nonsense on ARM processors with SVE.)
#if defined(__ARM_FEATURE_SVE)
#define RT_LOST , "p0", "p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12", "p13", "p14", "p15", "z0", "z1", "z2", "z3", "z4", "z5", "z6", "z7", "z8", "z9", "z10", "z11", "z12", "z13", "z14", "z15", "z16", "z17", "z18", "z19", "z20", "z21", "z22", "z23", "z24", "z25", "z26", "z27", "z28", "z29", "z30", "z31"
#elif defined(__riscv_vector)
#define RT_LOST , "v0", "v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31", "vl", "vtype"
#else
#define RT_LOST
#endif
#if RT_ASKS
__attribute__((cold, noinline)) static i64 rt_more(i64 e);
#endif
#if RT_LINUX && RT_CPU == 0
INL i64 rt_syscall(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
  RT_GUEST(n, a, b, c);
  if (n == 1004) return rt_more(a);
#ifdef FANG_C
  if (n == 231) fflush(0); // what C code printed
#endif
  register i64 r10 __asm__("r10") = d; register i64 r8 __asm__("r8") = e; register i64 r9 __asm__("r9") = f; i64 r;
  __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10), "r"(r8), "r"(r9) : "rcx", "r11", "memory");
  return r;
}
#elif RT_LINUX && RT_CPU == 1
INL i64 rt_raw(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
  register i64 x8 __asm__("x8") = n, x0 __asm__("x0") = a, x1 __asm__("x1") = b, x2 __asm__("x2") = c, x3 __asm__("x3") = d, x4 __asm__("x4") = e, x5 __asm__("x5") = f;
  __asm__ volatile("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5) : "memory", "cc" RT_LOST); return x0;
}
#elif RT_LINUX && RT_CPU == 2
INL i64 rt_raw(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
  register i64 a7 __asm__("a7") = n, a0 __asm__("a0") = a, a1 __asm__("a1") = b, a2 __asm__("a2") = c, a3 __asm__("a3") = d, a4 __asm__("a4") = e, a5 __asm__("a5") = f;
  __asm__ volatile("ecall" : "+r"(a0) : "r"(a7), "r"(a1), "r"(a2), "r"(a3), "r"(a4), "r"(a5) : "memory" RT_LOST); return a0;
}
#endif
#if !RT_LINUX || RT_CPU != 0
static i64 rt_syscall(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f);
#endif
// a pause while waiting for another thread, and a clock that is cheap to read and ticks about four times a nanosecond
#if RT_CPU == 0
#define rt_pause() __builtin_ia32_pause()
#define rt_ticks() __builtin_ia32_rdtsc()
#else
#if RT_CPU == 1
#define rt_pause() __asm__ volatile("yield")
#else
#define rt_pause() __asm__ volatile("" ::: "memory")
#endif
#if RT_CPU == 1 && !defined(_WIN32)
static u64 rt_ticks(void) { u64 t, hz; __asm__ volatile("mrs %0, cntvct_el0" : "=r"(t)); __asm__("mrs %0, cntfrq_el0" : "=r"(hz)); return t * (4000000000ull / (hz ? hz : 1000000000)); }
#else
static u64 rt_ticks(void) { i64 t[2]; rt_syscall(228, 1, (i64)t, 0, 0, 0, 0); return (u64)(t[0] * 1000000000 + t[1]) * 4; }
#endif
#endif
// ---- per-thread runtime slots, addressed through a register where there is one ----
typedef struct rt_thread { struct rt_thread *self; i64 slot[63]; } rt_thread; // 512 bytes; tests/run.py looks that no number is beyond
#define RT_MAXT 256
static rt_thread rt_t[RT_MAXT];
#if RT_FREE && RT_CPU == 0
INL i64 rt_get(i64 i) { return ((i64 __seg_fs *)8)[i]; }
INL void rt_set(i64 i, i64 v) { ((i64 __seg_fs *)8)[i] = v; }
#define rt_become(t) rt_syscall(158, 0x1002, (i64)(t), 0, 0, 0, 0)
#else
#if RT_FREE
#define rt_me ((rt_thread *)__builtin_thread_pointer())
#if RT_CPU == 1
#define rt_become(t) __asm__ volatile("msr tpidr_el0, %0" :: "r"(t))
#else
#define rt_become(t) __asm__ volatile("mv tp, %0" :: "r"(t))
#endif
#elif defined(FANG_PAR) && (!defined(__wasi__) || defined(FANG_THREADS))
#if defined(FANG_LIB) && RT_LINUX // found without a call; a few bytes of this kind are free for what is loaded later
static __thread rt_thread *rt_me __attribute__((tls_model("initial-exec")));
#else
static __thread rt_thread *rt_me;
#endif
#define rt_become(t) (rt_me = (t))
#else
#define rt_me (&rt_t[0])
#define rt_become(t) (void)0
#endif
INL i64 rt_get(i64 i) { return rt_me->slot[i]; }
INL void rt_set(i64 i, i64 v) { rt_me->slot[i] = v; }
#endif
// slots: 0 arena cur, 1 arena end, 2 dirty high-water, 3 initial sp, 4.. stdout buffer, 10 worker id, 11 in-parallel, 20 seed of maps, 21 output closed,
// 22 crash hook, 23 inside `work`, 25-26 trace, 27-28 the guard's stack (only here), 29 in a test, 30 std/net and hunt, 31 std/regex, 32 std/zip, 33-39 see rt_there, 59 std/revoked, 60-61 the fonts of std/draw
#if RT_GROWS || RT_ASKS
__attribute__((cold, noinline)) static void rt_oom(i64 e);
#else
COLD static void rt_oom(i64 e);
#endif
// one object: the common case of an allocation is an add and a compare
INL void *rt_new(i64 n) {
  i64 p = rt_get(0), e = p + ((n + 15) & -16);
  if (UNLIKELY(e > rt_get(1))) rt_oom(e);
  rt_set(0, e); return (void *)p;
}
// a number from the environment
static i64 rt_env(const char *name, i64 other) {
  i64 *sp = (i64 *)rt_t[0].slot[3]; i64 *env = sp + 1 + *sp + 1;
  for (; *env; env++) {
    const char *k = name, *e = (const char *)*env; while (*k && *k == *e) k++, e++;
    if (!*k) { i64 v = 0; while (*e >= '0' && *e <= '9') v = v * 10 + (*e++ - '0'); return v; }
  }
  return other;
}
INL b8 str_eq(str a, str b) { return a.n == b.n && (a.p == b.p || !memcmp(a.p, b.p, a.n)); }
#ifdef FANG_FAST_FP
#pragma clang fp contract(on)
#define RED_FREE _Pragma("clang fp reassociate(on)")
#else
#define RED_FREE
#endif
INL f64 red_add_f64(f64 a, f64 b) {
  RED_FREE
  return a + b; }
INL f32 red_add_f32(f32 a, f32 b) {
  RED_FREE
  return a + b; }
INL f64 red_mul_f64(f64 a, f64 b) {
  RED_FREE
  return a * b; }
INL f32 red_mul_f32(f32 a, f32 b) {
  RED_FREE
  return a * b; }
static void fang_main(void);
static void rt_guard(i64 size); // a full stack ends this thread's work with a message; `size` is the most the stack takes
static i64 rt_first; // the thread that failed first speaks for all
#ifdef FANG_LIB
INL i64 rt_claim(i64 me) { // a second thread that fails has nothing to add
  i64 was = 0; __atomic_compare_exchange_n(&rt_first, &was, me, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST); if (was && was != me) rt_leave(-1);
  __atomic_store_n(&rt_failing, 1, __ATOMIC_SEQ_CST); return 0;
}
#define RT_ARENA (1ll << 36)
#else
INL i64 rt_claim(i64 me) { i64 was = 0; __atomic_compare_exchange_n(&rt_first, &was, me, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST); return was == me ? 0 : was; }
#define RT_ARENA (1ll << 38)
#endif
static i64 rt_arena;
#ifdef __wasi__
static i64 rt_pages(i64 n);
#endif
static b8 rt_arena_init(rt_thread *t, i64 size);
#ifdef FANG_PAR
// ---- fork/join pool: work is cut into a fixed number of chunks (independent of the
// thread count) so reductions give bit-identical results on any machine.
typedef void (*rt_body)(void *ctx, i64 chunk, i64 lo, i64 hi);
static struct { rt_body fn; void *ctx; i64 lo, n, chunks; } rt_job;
static i64 rt_next __attribute__((aligned(64))), rt_left __attribute__((aligned(64)));
static i32 rt_epoch __attribute__((aligned(64))), rt_sleepers __attribute__((aligned(64)));
static i64 rt_nthreads;
static i32 rt_started, rt_ready;
INL void rt_chunk(i64 c) {
  i64 n = rt_job.n, k = rt_job.chunks, q = n / k, r = n % k;
  i64 lo = c * q + (c < r ? c : r), hi = lo + q + (c < r);
  rt_job.fn(rt_job.ctx, c, rt_job.lo + lo, rt_job.lo + hi);
}
#ifdef FANG_LIB
static void rt_fresh(rt_thread *t);
#endif
#if defined(FANG_LIB) && !defined(__wasm__)
// A part that fails is given up, and so are all that have not begun; `rt_par` then leaves the call, in the thread that it came from.
static jmp_buf *rt_jump[RT_MAXT];
static b8 rt_ran;
static void rt_drain(void) {
  jmp_buf here, **mine = &rt_jump[rt_get(10)], *was = *mine;
  if (setjmp(here)) __atomic_fetch_sub(&rt_left, 1, __ATOMIC_ACQ_REL);
  *mine = &here;
  for (;;) {
    i64 c = __atomic_fetch_add(&rt_next, 1, __ATOMIC_ACQ_REL);
    if (c >= rt_job.chunks) break;
    if (!__atomic_load_n(&rt_failing, __ATOMIC_RELAXED)) rt_chunk(c);
    __atomic_fetch_sub(&rt_left, 1, __ATOMIC_ACQ_REL);
  }
  *mine = was;
}
#else
static void rt_drain(void) {
  for (;;) {
    i64 c = __atomic_fetch_add(&rt_next, 1, __ATOMIC_ACQ_REL);
    if (c >= rt_job.chunks) return;
    rt_chunk(c);
    __atomic_fetch_sub(&rt_left, 1, __ATOMIC_ACQ_REL);
  }
}
#endif
static i32 rt_active; // workers currently inside a job
#if RT_LINUX
#define rt_sleep(seen) rt_syscall(202, (i64)&rt_epoch, 128, seen, 0, 0, 0)
#define rt_wake() rt_syscall(202, (i64)&rt_epoch, 129, 0x7fffffff, 0, 0, 0)
#elif defined(_WIN32)
static SRWLOCK rt_lock = SRWLOCK_INIT; static CONDITION_VARIABLE rt_cond = CONDITION_VARIABLE_INIT;
static void rt_sleep(i32 seen) { AcquireSRWLockExclusive(&rt_lock); while (__atomic_load_n(&rt_epoch, __ATOMIC_SEQ_CST) == seen) SleepConditionVariableSRW(&rt_cond, &rt_lock, INFINITE, 0); ReleaseSRWLockExclusive(&rt_lock); }
static void rt_wake(void) { AcquireSRWLockExclusive(&rt_lock); ReleaseSRWLockExclusive(&rt_lock); WakeAllConditionVariable(&rt_cond); }
#elif defined(FANG_THREADS) // in a browser: src/web.html has threads ready before the program begins
#define rt_sleep(seen) __builtin_wasm_memory_atomic_wait32(&rt_epoch, seen, -1)
#define rt_wake() __builtin_wasm_memory_atomic_notify(&rt_epoch, -1)
#elif defined(__wasi__)
#define rt_sleep(seen) (void)0
#define rt_wake() (void)0
#else
static pthread_mutex_t rt_lock = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t rt_cond = PTHREAD_COND_INITIALIZER;
static void rt_sleep(i32 seen) { pthread_mutex_lock(&rt_lock); while (__atomic_load_n(&rt_epoch, __ATOMIC_SEQ_CST) == seen) pthread_cond_wait(&rt_cond, &rt_lock); pthread_mutex_unlock(&rt_lock); }
static void rt_wake(void) { pthread_mutex_lock(&rt_lock); pthread_mutex_unlock(&rt_lock); pthread_cond_broadcast(&rt_cond); }
#endif
__attribute__((noreturn, used)) static void rt_worker(i64 id) {
  rt_thread *t = &rt_t[id];
  rt_become(t);
  rt_guard(64ll << 20);
  i32 seen = 0;
  __atomic_fetch_add(&rt_ready, 1, __ATOMIC_ACQ_REL);
  for (;;) {
    i32 e; i64 spins = 0;
    while ((e = __atomic_load_n(&rt_epoch, __ATOMIC_ACQUIRE)) == seen) {
      if (++spins < 4000) { rt_pause(); continue; }
      __atomic_fetch_add(&rt_sleepers, 1, __ATOMIC_SEQ_CST);
      rt_sleep(seen);
      __atomic_fetch_sub(&rt_sleepers, 1, __ATOMIC_SEQ_CST);
    }
    seen = e;
    __atomic_fetch_add(&rt_active, 1, __ATOMIC_SEQ_CST);
    if (__atomic_load_n(&rt_epoch, __ATOMIC_SEQ_CST) == e && !(e & 1)) { // only now does the first thread wait for this one, and leaves these alone:
#ifdef FANG_LIB
      rt_fresh(t);
#endif
      t->slot[3] = rt_t[0].slot[3]; t->slot[22] = rt_t[0].slot[22]; // what a trap here needs to know,
      t->slot[4] = rt_t[0].slot[4]; t->slot[5] = rt_t[0].slot[5]; t->slot[19] = rt_t[0].slot[19]; // and what was printed before and has not gone out yet
      t->slot[58] = rt_t[0].slot[58]; // and whether somebody who waits for this loop holds a slice, see `watch` in src/tidy.fang
      rt_drain();
    }
    __atomic_fetch_sub(&rt_active, 1, __ATOMIC_SEQ_CST);
  }
}
#if RT_FREE
i64 rt_clone(i64 flags, void *stack, i64 id);
#if RT_CPU == 0
__asm__(".text\nrt_clone:\n mov %rdx,%r12\n xor %edx,%edx\n xor %r10d,%r10d\n xor %r8d,%r8d\n mov $56,%eax\n syscall\n"
        " test %rax,%rax\n jnz 1f\n xor %ebp,%ebp\n mov %r12,%rdi\n and $-16,%rsp\n call rt_worker_entry\n1: ret\n");
#elif RT_CPU == 1
__asm__(".text\nrt_clone:\n mov x9,x2\n mov x2,xzr\n mov x3,xzr\n mov x4,xzr\n mov x8,#220\n svc 0\n cbnz x0,1f\n mov x29,xzr\n mov x0,x9\n bl rt_worker_entry\n1: ret\n");
#else
__asm__(".text\nrt_clone:\n mv t0,a2\n li a2,0\n li a3,0\n li a4,0\n li a7,220\n ecall\n bnez a0,1f\n li s0,0\n mv a0,t0\n call rt_worker_entry\n1: ret\n");
#endif
__attribute__((noreturn, used)) void rt_worker_entry(i64 id) { rt_worker(id); }
static b8 rt_thread_start(i64 i) {
  i64 sz = 64ll << 20, m = rt_syscall(9, 0, sz, 3, 0x4022, -1, 0), tid, fl = 0x50f00;
  if (m < 0 && m > -4096) return 0;
  rt_syscall(10, m, 65536, 0, 0, 0, 0); // guard pages below the stack
#if RT_CPU == 0
  i64 arg = i; // rt_clone overwrites rdx; step over the red zone before `call`
  __asm__ volatile("sub $128,%%rsp\n call rt_clone\n add $128,%%rsp" : "=a"(tid), "+d"(arg) : "D"(fl), "S"(m + sz - 64) : "rcx", "r8", "r10", "r11", "r12", "memory");
#else
  tid = rt_clone(fl, (void *)(m + sz - 64), i);
#endif
  return tid >= 0;
}
#elif defined(_WIN32)
static DWORD WINAPI rt_worker_entry(void *id) { rt_worker((i64)id); }
static b8 rt_thread_start(i64 i) {
#ifdef FANG_LIB // its threads stay, so the code has to
  static HMODULE me; if (!me) GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (void *)rt_worker_entry, &me);
#endif
  HANDLE h = CreateThread(0, 64 << 20, rt_worker_entry, (void *)i, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); if (h) CloseHandle(h); return h != 0; }
#elif defined(FANG_THREADS)
// A thread is another instance of the same program over the same memory. It gets a stack, and room for what each thread has of its own.
__attribute__((import_module("threads"), import_name("start"))) i32 rt_web_start(i32 id, i32 stack);
__attribute__((import_module("threads"), import_name("count"))) i32 rt_web_count(void);
__asm__(".globaltype __stack_pointer, i32\n.functype rt_worker_entry (i32, i32) -> ()\n"
        ".globl fang_thread\n.type fang_thread, @function\n.export_name fang_thread, fang_thread\n"
        "fang_thread:\n.functype fang_thread (i32, i32) -> ()\nlocal.get 1\nglobal.set __stack_pointer\nlocal.get 0\nlocal.get 1\ncall rt_worker_entry\nend_function\n");
void __wasm_init_tls(void *);
__attribute__((used, visibility("hidden"))) void rt_worker_entry(i32 id, i32 stack) { __wasm_init_tls((void *)stack); rt_worker(id); }
static b8 rt_thread_start(i64 i) {
  i64 own = (__builtin_wasm_tls_size() + 1023) & -1024, m = rt_pages(8 << 20); if (m < 0) return 0;
  return rt_web_start(i, m + (8 << 20) - own);
}
#elif defined(__wasi__)
static b8 rt_thread_start(i64 i) { return 0; }
#else
static void *rt_worker_entry(void *id) { rt_worker((i64)id); }
#ifdef FANG_LIB
#include <signal.h>
#include <dlfcn.h>
static b8 rt_thread_plain(i64 i);
static b8 rt_thread_start(i64 i) { // signals are for the threads of the host
#ifdef __APPLE__ // (on Linux the library says so itself, see `make_c`)
  Dl_info me; static b8 stays; if (!stays && dladdr((void *)rt_worker_entry, &me)) { stays = 1; dlopen(me.dli_fname, RTLD_NOW | RTLD_NODELETE); }
#endif
  sigset_t all, was; sigfillset(&all); pthread_sigmask(SIG_SETMASK, &all, &was); b8 ok = rt_thread_plain(i); pthread_sigmask(SIG_SETMASK, &was, 0); return ok;
}
#define rt_thread_start rt_thread_plain
#endif
static b8 rt_thread_start(i64 i) { pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstacksize(&a, 64 << 20); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED); return !pthread_create(&t, &a, rt_worker_entry, (void *)i); }
#endif
#undef rt_thread_start
static void rt_pool_start(void) {
  rt_started = 1;
  u64 mask[16] = {0}; i64 r = rt_syscall(204, 0, sizeof mask, (i64)mask, 0, 0, 0), n = 0;
  for (i64 i = 0; i < r / 8; i++) n += __builtin_popcountll(mask[i]);
#ifdef FANG_THREADS
  n = rt_web_count(); // a page that may not share memory has one
#endif
  i64 v = rt_env("FANG_THREADS=", 0); if (v > 0) n = v;
  if (n < 1) n = 1;
  if (n > RT_MAXT) n = RT_MAXT;
  rt_nthreads = n;
  for (i64 i = 1; i < n; i++) {
#if RT_LINUX
    if (rt_arena != RT_ARENA) { // address space is limited: some must be left for the stack of the first thread to grow
      i64 p = rt_syscall(9, 0, 128ll << 20, 0, 0x4022, -1, 0); if (p < 0 && p > -4096) { rt_nthreads = i; break; }
      rt_syscall(11, p, 128ll << 20, 0, 0, 0, 0);
    }
#endif
    rt_t[i].self = &rt_t[i];
    if (rt_t[i].slot[6]) ; // (a copy of a process has the memory, but not the threads)
    else if (!(rt_arena == RT_ARENA && rt_arena_init(&rt_t[i], RT_ARENA)) && !rt_arena_init(&rt_t[i], (rt_arena / n / (rt_arena == RT_ARENA ? 4 : 1)) & -65536)) { rt_nthreads = i; break; }
    rt_t[i].slot[20] = rt_t[0].slot[20]; rt_t[i].slot[10] = i; rt_t[i].slot[11] = 1;
    if (!rt_thread_start(i)) { rt_nthreads = i; break; }
  }
}
// What each loop did last time (by address; a clash only costs time): 1 = too cheap to share.
static u8 rt_cheap[256];
// Runs `fn` over [lo,hi). Returns the number of chunks used (for reductions).
static i64 rt_par(rt_body fn, void *ctx, i64 lo, i64 hi, i64 maxchunks) {
  if (hi <= lo) return 0;
  i64 n = (i64)((u64)hi - (u64)lo); if (n <= 0) n = (i64)(~0ull >> 1); // a longer loop would never end anyway
  i64 k = n < maxchunks ? n : maxchunks;
  if (rt_get(11)) { // nested: run inline, same chunking
    i64 q = n / k, r = n % k, a = lo;
    for (i64 c = 0; c < k; c++) { i64 b = a + q + (c < r); fn(ctx, c, a, b); a = b; }
    return k;
  }
  i64 q = n / k, r = n % k, a = lo, c = 0, spent = 0;
  // Run chunks inline until there is evidence that waking threads pays for itself.
  // A loop with few, possibly heavy, chunks is shared at once unless it proved cheap before.
  u64 t0 = rt_ticks(); u8 *cheap = &rt_cheap[((u64)fn >> 4) & 255];
  if (k > 64 || *cheap) while (c < k) {
    i64 b = a + q + (c < r); rt_set(11, 1); fn(ctx, c, a, b); rt_set(11, 0); a = b; c++;
    spent = rt_ticks() - t0;
    if (spent / c * (k - c) > 60000) break;
  }
  if (c == k) return k;
  if (!rt_started) rt_pool_start();
  if (rt_nthreads == 1) { rt_set(11, 1); while (c < k) { i64 b = a + q + (c < r); fn(ctx, c, a, b); a = b; c++; } rt_set(11, 0); return k; }
  // epoch odd = closed for joining; wait for stragglers of the previous job, then publish
  if (!(__atomic_load_n(&rt_epoch, __ATOMIC_RELAXED) & 1)) __atomic_fetch_add(&rt_epoch, 1, __ATOMIC_SEQ_CST); // (a library closes after each call)
  while (__atomic_load_n(&rt_active, __ATOMIC_SEQ_CST)) rt_pause();
#if defined(FANG_LIB) && !defined(__wasm__)
  rt_ran = 1;
#endif
  rt_job.fn = fn; rt_job.ctx = ctx; rt_job.lo = lo; rt_job.n = n; rt_job.chunks = k;
  rt_left = k - c; __atomic_store_n(&rt_next, c, __ATOMIC_RELEASE);
  __atomic_fetch_add(&rt_epoch, 1, __ATOMIC_SEQ_CST);
  if (__atomic_load_n(&rt_sleepers, __ATOMIC_SEQ_CST)) rt_wake();
  rt_set(11, 1); rt_drain(); rt_set(11, 0);
  while (__atomic_load_n(&rt_left, __ATOMIC_ACQUIRE) > 0) rt_pause();
#ifdef FANG_LIB
  if (rt_failing) rt_leave(-1);
#endif
  *cheap = rt_ticks() - t0 < 200000;
  return k;
}
// A loop that may read files: in a browser only the first thread has them.
#ifdef FANG_THREADS
static i64 rt_par_here(rt_body fn, void *ctx, i64 lo, i64 hi, i64 maxchunks) {
  i64 was = rt_get(11); rt_set(11, 1); i64 k = rt_par(fn, ctx, lo, hi, maxchunks); rt_set(11, was); return k;
}
#else
#define rt_par_here rt_par
#endif
#endif
COLD static void rt_die(const char *m, i64 n) {
#ifdef FANG_LIB
  rt_failing = 1;
#endif
  rt_syscall(1, 2, (i64)m, n, 0, 0, 0); rt_syscall(231, 1, 0, 0, 0, 0, 0); __builtin_unreachable(); }
#if RT_ASKS
// Past its first MBs an arena goes on in steps, and for each it asks for pages of 2 MB, which make much memory faster to use. But
// only for as many as lie ready, by what the system says: if it has to make room for one first, that takes longer than it ever saves.
static i64 rt_at_hand(void) {
  char t[4096]; i64 fd = rt_syscall(2, (i64)"/proc/buddyinfo", 0x80000, 0, 0, 0, 0), n, all = 0, size = 0; if (fd < 0) return 0;
  n = rt_syscall(0, fd, (i64)t, sizeof t, 0, 0, 0); rt_syscall(3, fd, 0, 0, 0, 0, 0);
  // "Node 0, zone   Normal   12 7 ...": how many free blocks of 1, 2, 4 ... pages there are; from the tenth number on they are large enough
  for (i64 i = 0; i < n; i++) {
    if (t[i] == '\n') { size = 0; continue; }
    if (t[i] != ' ' || i + 1 >= n || t[i + 1] < '0' || t[i + 1] > '9' || i && t[i - 1] == 'e') continue; // (not the number after "Node")
    i64 v = 0; while (i + 1 < n && t[i + 1] >= '0' && t[i + 1] <= '9') v = v * 10 + (t[++i] - '0');
    if (size >= 9) all += v << (size - 9);
    size++;
  }
  return all;
}
#ifdef FANG_PROFILE_MEMORY // `fang profile --memory`: for every 64 KB that the memory grows, one look at who asked for it
static i64 *rt_samples, rt_self_id;
static i64 rt_more(i64 e) {
  i64 from = rt_get(1), top = rt_get(8); if (e > top || from >= top) return -12;
  i64 n = (e - from + 65535) >> 16, to = from + (n << 16); rt_set(1, to > top ? top : to);
  if (rt_samples) for (i64 i = 0; i < n && i < 4096; i++) {
#if RT_CPU == 0
    rt_syscall(234, rt_self_id, rt_syscall(186, 0, 0, 0, 0, 0, 0), 27, 0, 0, 0);
#else
    rt_raw(131, rt_self_id, rt_raw(178, 0, 0, 0, 0, 0, 0), 27, 0, 0, 0);
#endif
  }
  return 0;
}
#define rt_more rt_more_
#endif
static i64 rt_more(i64 e) {
  i64 from = rt_get(1), top = rt_get(8), big = 2ll << 20, used = from - rt_get(6); if (e > top || from >= top) return -12;
  i64 step = used < 256ll << 20 ? used : 256ll << 20, to = ((e > from + step ? e : from + step) + big - 1) & -big; if (to > top) to = top;
  i64 want = (to - from) / big, ready = want > 0 ? rt_at_hand() / 2 : 0; // the other half is for others
#ifdef FANG_PAR
  // Where many threads are the first to touch new memory, they all take large pages at once, and when these run short Linux stops nearly every one of them to make room, which
  // cost more than the few that there were had saved. So here it is enough for all, or none.
  if (want > ready) want = 0;
#else
  if (want > ready) want = ready;
#endif
  if (want > 0) rt_syscall(28, from, want * big, 14, 0, 0, 0);
  rt_set(1, to); return 0;
}
#undef rt_more
#endif
static b8 rt_arena_init(rt_thread *t, i64 size) {
  i64 p = rt_syscall(9, 0, size, 3, 0x4022, -1, 0);
  if (p < 0 && p > -4096) return 0;
  t->slot[0] = t->slot[2] = t->slot[6] = p + 64; i64 most = rt_env("FANG_MEMORY=", 0); // megabytes, for each thread
  t->slot[1] = p + (most > 0 && most < size >> 20 ? most << 20 : size - 65536); // see __no_memory
#if !RT_GROWS && !defined(__wasi__)
  if (most <= 0 && size >= 1ll << 34) t->slot[44] = t->slot[1]; // see __wide_room
#endif
#if RT_ASKS
  t->slot[8] = t->slot[1]; if (size > (64ll << 20) && t->slot[1] > ((p + (6ll << 20)) & -(2ll << 20)) && rt_env("FANG_HUGE=", 1)) t->slot[1] = (p + (6ll << 20)) & -(2ll << 20);
#endif
#ifdef FANG_PROFILE_MEMORY
  t->slot[1] = p + 65536;
#endif
#if RT_GROWS
  t->slot[8] = t->slot[1]; if (!VirtualAlloc((void *)p, 1 << 20, MEM_COMMIT, PAGE_READWRITE)) return 0;
  t->slot[1] = p + (1 << 20) - 65536;
#endif
  return 1;
}
// Address space is only reserved. Where that is limited (ulimit -v), take what fits and leave as much for threads.
static void rt_arena_main(void) {
#ifdef __wasi__ // memory there is one growing block: the arena takes its part at once, which costs nothing until it is used
  for (rt_arena = 1ll << 30; rt_arena >= 1ll << 22; rt_arena >>= 1) {
    i64 p = rt_pages(rt_arena), most; if (p < 0) continue;
    rt_t[0].slot[0] = rt_t[0].slot[2] = rt_t[0].slot[6] = p + 64; most = rt_env("FANG_MEMORY=", 0);
    rt_t[0].slot[1] = p + (most > 0 && most < rt_arena >> 20 ? most << 20 : rt_arena - 65536); return;
  }
#endif
  rt_arena = RT_ARENA;
  if (rt_arena_init(&rt_t[0], rt_arena)) return;
  while ((rt_arena >>= 1) >= (1ll << 22)) {
    i64 p = rt_syscall(9, 0, rt_arena, 0, 0x4022, -1, 0);
    if (p < 0 && p > -4096) continue;
    rt_syscall(11, p, rt_arena, 0, 0, 0, 0);
#ifdef FANG_LIB
    rt_arena >>= 1; // most of it is for the host
#endif
    rt_arena >>= 1;
    if (rt_arena_init(&rt_t[0], rt_arena)) return;
  }
  rt_die("fang: cannot reserve memory\n", 28);
}
#ifndef FANG_LIB
__attribute__((used, noreturn)) static void rt_start(i64 *sp) {
  rt_t[0].self = &rt_t[0]; rt_t[0].slot[3] = (i64)sp;
  rt_become(&rt_t[0]);
  rt_arena_main();
  rt_guard(1ll << 30);
  i64 *a = sp + 1 + *sp + 1; while (*a) a++; // past the environment: what the system tells every program
  for (a++; *a; a += 2) if (*a == 25) __builtin_memcpy(&rt_t[0].slot[20], (void *)a[1], 8);
  // a closed input or output would give its number to the next file, which would then receive what is printed
#if !defined(_WIN32) && !defined(__wasi__)
  i64 std[3] = {0, 1, 2};
  if (rt_syscall(7, (i64)std, 3, 0, 0, 0, 0) > 0) for (i64 i = 0; i < 3; i++) if (std[i] >> 48 & 32) rt_syscall(2, (i64)"/dev/null", 2, 0, 0, 0, 0);
#endif
  fang_main();
  __builtin_unreachable();
}
#if RT_FREE && RT_CPU == 0
__asm__(".globl _start\n_start:\n xor %ebp,%ebp\n mov %rsp,%rdi\n and $-16,%rsp\n call rt_start\n");
#elif RT_FREE && RT_CPU == 1
__asm__(".globl _start\n_start:\n mov x29,xzr\n mov x30,xzr\n mov x0,sp\n and x1,x0,#-16\n mov sp,x1\n bl rt_start\n");
#elif RT_FREE
__asm__(".globl _start\n_start:\n.option push\n.option norelax\n la gp,__global_pointer$\n.option pop\n li s0,0\n mv a0,sp\n andi sp,sp,-16\n call rt_start\n");
#endif
#endif
#if !RT_FREE || RT_CPU != 0
//PLATFORM
#endif
// scratch blocks: a mark covers this thread and (outside par) every worker's arena
// (slot 43: a text that was joined last may grow in its place, see __join2 in std/core, but not from before a mark into what is given back)
INL i64 rt_mark_get(void) { rt_set(43, 0); return rt_get(0); }
#ifdef FANG_POISON // testing aid: given-back memory is overwritten, so a value that outlives its block shows
#define RT_POISON(from, to) __builtin_memset((void *)(from), 0xDD, (to) - (from))
#else
#define RT_POISON(from, to) (void)0
#endif
INL void rt_mark_put(i64 m) { i64 c = rt_get(0); RT_POISON(m, c); if (c > rt_get(2)) rt_set(2, c); rt_set(0, m); rt_set(43, 0); if (rt_get(47) > m) rt_set(47, 0); }
//GLUE
// Where the program stands, for the list of calls after a trap: slot 33 address in the code, 34 stack, 35 frame pointer, 36 way back (arm), 39 whether the message says where, 37 the
// table that src/trace.fang makes, 38 how far the program lies from where it was made for. The first one to come here counts.
#if RT_LINUX && RT_CPU <= 1 && defined(FANG_TRACE)
__asm__(".pushsection .note.fang,\"a\",%note\n.balign 4\n.long 5,4,1\n.asciz \"fang\"\n.balign 4\n.long 0\n.popsection\n");
__attribute__((used)) static const volatile u8 rt_table[] __attribute__((aligned(8))) = "\x11" "FANG\x22\x33\x44" "TRACE\x55\x66\x77";
static void rt_there(i64 pc, i64 sp, i64 fp, i64 back) {
  const volatile i64 *t = (const volatile i64 *)rt_table;
  if (rt_get(33) || rt_table[0] == 0x11 && rt_table[1] == 'F' && rt_table[2] == 'A') return;
  rt_set(38, (i64)t - t[0]); rt_set(37, t[1] + (i64)t - t[0]); rt_set(33, pc); rt_set(34, sp); rt_set(35, fp); rt_set(36, back);
}
#if RT_CPU == 0
#define rt_here() do { i64 a, b, c; __asm__ volatile("mov %%rbp,%2\n mov %%rsp,%1\n lea 0(%%rip),%0" : "=&r"(a), "=&r"(b), "=&r"(c)); rt_there(a, b, c, 0); } while (0)
#define rt_there_from(more) rt_there(((i64 *)(more))[21] + 1, ((i64 *)(more))[20], ((i64 *)(more))[15], 0)
#else
#define rt_here() do { i64 a, b, c; __asm__ volatile("mov %2,x29\n mov %1,sp\n adr %0,." : "=&r"(a), "=&r"(b), "=&r"(c)); rt_there(a + 4, b, c, 0); } while (0)
#define rt_there_from(more) rt_there(((i64 *)(more))[55] + 1, ((i64 *)(more))[54], ((i64 *)(more))[52], ((i64 *)(more))[53])
#endif
#elif defined(_WIN32) && defined(FANG_TRACE)
// Here the system knows how to find the callers: 34 is their list, 35 how many.
__attribute__((noinline)) static void rt_there(void *more);
__attribute__((used)) static const volatile struct { u8 a[16]; void *one; } rt_table = {"\x11" "FANG\x22\x33\x44" "TRACE\x55\x66\x77", (void *)rt_there};
__attribute__((noinline)) static void rt_there(void *more) {
  static __thread void *a[62]; const volatile i64 *t = (const volatile i64 *)&rt_table; i64 n = 0;
  if (rt_get(33) || rt_table.a[0] == 0x11 && rt_table.a[1] == 'F' && rt_table.a[2] == 'A') return;
#if RT_CPU == 1 // the short way there only follows frame pointers, and there are none
  CONTEXT c; if (more) c = *((EXCEPTION_POINTERS *)more)->ContextRecord; else RtlCaptureContext(&c);
  while (n < 62 && c.Pc) {
    a[n] = (void *)c.Pc; DWORD64 at = c.Pc - (n || !more ? 4 : 0), base = 0, frame = 0; void *data = 0; n++; // a call may be the last thing in a function
    RUNTIME_FUNCTION *f = RtlLookupFunctionEntry(at, &base, 0);
    if (f) RtlVirtualUnwind(0, base, at, f, &c, &data, &frame, 0); else if (n == 1 && c.Lr != c.Pc) c.Pc = c.Lr; else break;
  }
#else
  (void)more; n = RtlCaptureStackBackTrace(0, 62, a, 0);
#endif
  if (n < 1) return;
  rt_set(38, (i64)t - t[0]); rt_set(37, t[1] + (i64)t - t[0]); rt_set(33, (i64)a[0]); rt_set(34, (i64)a); rt_set(35, n);
}
#define rt_here() rt_there(0)
#define rt_there_from(more) rt_there(more)
#elif defined(__APPLE__) && defined(FANG_TRACE)
#include <mach-o/getsect.h>
#include <sys/ucontext.h>
extern const struct mach_header_64 _mh_execute_header;
// Every function keeps the frame pointer there. Only memory is read: a copy of a process with threads may not ask the system for much.
__attribute__((noinline)) static void rt_there(void *more) {
  static __thread i64 a[62]; unsigned long size = 0; if (rt_get(33)) return; i64 n = 0;
  i64 t = (i64)getsectiondata(&_mh_execute_header, "__FANG", "__calls", &size); if (!t || size < 64) return;
  i64 *f = __builtin_frame_address(0); i64 top = (i64)pthread_get_stackaddr_np(pthread_self());
  if (more) {
    _STRUCT_MCONTEXT64 *m = ((ucontext_t *)more)->uc_mcontext;
#if RT_CPU == 1
    f = (i64 *)__darwin_arm_thread_state64_get_fp(m->__ss); a[n++] = (i64)__darwin_arm_thread_state64_get_pc(m->__ss);
#else
    f = (i64 *)m->__ss.__rbp; a[n++] = m->__ss.__rip;
#endif
  } else a[n++] = (i64)__builtin_return_address(0);
  if (!more) f = (i64 *)*f;
  while (n < 62 && (i64)f > 4096 && !((i64)f & 7) && (i64)f < top - 16) { a[n++] = f[1]; i64 *up = (i64 *)f[0]; if (up <= f) break; f = up; }
  rt_set(38, (i64)&_mh_execute_header - 0x100000000); rt_set(37, t); rt_set(33, a[0]); rt_set(34, (i64)a); rt_set(35, n);
}
#define rt_here() rt_there(0)
#define rt_there_from(more) rt_there(more)
#else
#define rt_here() (void)0
#define rt_there_from(more) (void)(more)
#endif
__attribute__((cold, noinline, unused)) static void rt_fault(i64 addr, b8 deep) { F@2(deep ? rt_get(27) - 1 : addr, rt_get(27), rt_get(28)); }
#ifdef FANG_LIB
// Who owns the process decides what happens when memory is touched that is not there. That it does not come to this, functions that may call
// themselves look whether the stack still has room, see src/library.fang: slot 27 is the address below which it has not, and 28 keeps it while a
// call is given up for that.
static void rt_guard(i64 size) { i64 low = (i64)__builtin_frame_address(0) - size + (256 << 10); rt_set(27, low); rt_set(28, low); }
#elif defined(_WIN32)
static void rt_crashed(void *more) { rt_there_from(more); }
static void rt_guard(i64 size) { ULONG keep = 65536; SetThreadStackGuarantee(&keep); rt_set(27, (i64)&keep); rt_set(28, size); }
#elif defined(__wasi__)
static void rt_guard(i64 size) { (void)size; }
#elif RT_LINUX
static void rt_on_fault(i32 n, i64 *info, void *more) { (void)n; rt_there_from(more); rt_fault(info[2], 0); }
#ifdef FANG_PROFILE
// `fang profile`, see src/profile.fang. After every millisecond of work: where are we, and who called? All into a file that both programs see,
// so that it does not matter how this one ends. Its words: 0 where the next sample goes, 1 where `rt_table` is, 2 nanoseconds of work so far.
enum { RT_ROOM = 8 << 20 };
#ifndef FANG_PROFILE_MEMORY
static i64 *rt_samples, rt_self_id;
#endif
#if RT_CPU == 0
#define RT_ASK(x64, arm64, ...) rt_syscall(x64, __VA_ARGS__)
__asm__(".text\nrt_restore:\n mov $15,%eax\n syscall\n"); extern void rt_restore(void) __asm__("rt_restore");
#else
#define RT_ASK(x64, arm64, ...) rt_raw(arm64, __VA_ARGS__)
#define rt_restore 0
#endif
static void rt_sample(i32 n, i64 *info, void *more) {
  (void)n; (void)info; i64 *m = more, a[64], k = 0, time[2], near[2];
#if RT_CPU == 0
  i64 f = m[15], low = m[20]; a[k++] = m[21]; near[0] = ((i64 *)low)[0]; near[1] = ((i64 *)low)[1];
#else
  i64 f = m[52], low = m[54]; a[k++] = m[55]; near[0] = near[1] = m[53];
#endif
  while (k < 63 && f >= low && !(f & 7)) { // read by the system: nothing happens if there is no memory at that place
    i64 two[2], to[2] = {(i64)two, 16}, from[2] = {f, 16};
    if (RT_ASK(310, 270, rt_self_id, (i64)to, 1, (i64)from, 1, 0) != 16 || two[1] < 4096) break;
    a[k++] = two[1]; low = f + 16; f = two[0];
  }
  i64 at = __atomic_fetch_add(&rt_samples[0], k + 3, __ATOMIC_RELAXED);
  if (at + k + 3 > RT_ROOM) return;
  rt_samples[at + 1] = near[0]; rt_samples[at + 2] = near[1]; // the way back, while a function has not made its frame yet
  for (i64 i = 0; i < k; i++) rt_samples[at + 3 + i] = a[i];
  rt_samples[at] = k;
  if (!RT_ASK(228, 113, 2, (i64)time, 0, 0, 0, 0)) rt_samples[2] = time[0] * 1000000000 + time[1];
}
static void rt_profile(void) {
  i64 fd = RT_ASK(257, 56, -100, (i64)FANG_PROFILE, 2, 0, 0, 0); if (fd < 0) return;
  if (RT_ASK(77, 46, fd, RT_ROOM * 8ll, 0, 0, 0, 0)) return;
  i64 p = RT_ASK(9, 222, 0, RT_ROOM * 8ll, 3, 1, fd, 0); RT_ASK(3, 57, fd, 0, 0, 0, 0, 0); if (p < 0 && p > -4096) return;
  rt_samples = (i64 *)p; rt_samples[0] = 8; rt_samples[1] = (i64)rt_table; rt_self_id = RT_ASK(39, 172, 0, 0, 0, 0, 0, 0);
  i64 act[4] = {(i64)rt_sample, (rt_restore ? 0x1C000004 : 0x18000004), (i64)rt_restore, 0}, plain[4] = {0}, every[4] = {0, 1000, 0, 1000};
  RT_ASK(13, 134, 2, (i64)plain, 0, 8, 0, 0); // Ctrl+C ends this program, and `fang` then says where the time went
  RT_ASK(13, 134, 27, (i64)act, 0, 8, 0, 0);
#ifndef FANG_PROFILE_MEMORY
  RT_ASK(38, 103, 2, (i64)every, 0, 0, 0, 0);
#endif
}
#endif
// How deep the calls of the first thread may go. The usual 8 MB are little for a parser that calls itself; the system leaves 128 MB free below
// the stack in any case, and gives memory only where it is used. Without a limit a recursion that never ends would eat all memory first.
static b8 rt_deep(u64 *most) {
  u64 want = most[0] > 1u << 30 ? 1u << 30 : most[0] >= 8u << 20 && most[0] < 120u << 20 ? 120u << 20 : most[0];
  if (want > most[1]) want = most[1];
  if (want == most[0]) return 0;
  most[0] = want; return 1;
}
static void rt_guard(i64 size) {
#ifdef FANG_PROFILE
  if (size == 1ll << 30) rt_profile();
#endif
  i64 m = rt_syscall(9, 0, 65536, 3, 0x22, -1, 0), small[3] = {m, 0, 65536}; if (m < 0 && m > -4096) return;
  rt_set(27, (i64)small); rt_set(28, size);
  // without a limit for the stack, a recursion that never ends would eat all memory of the computer first
  u64 most[2];
#if RT_CPU == 0
  if (size == 1ll << 30 && !rt_syscall(302, 0, 3, 0, (i64)most, 0, 0) && rt_deep(most)) rt_syscall(302, 0, 3, (i64)most, 0, 0, 0);
  i64 act[4] = {(i64)rt_on_fault, 0xCC000004, (i64)rt_on_fault, 0};
  rt_syscall(131, (i64)small, 0, 0, 0, 0, 0); rt_syscall(13, 11, (i64)act, 0, 8, 0, 0); rt_syscall(13, 7, (i64)act, 0, 8, 0, 0);
#else
  if (size == 1ll << 30 && !rt_raw(261, 0, 3, 0, (i64)most, 0, 0) && rt_deep(most)) rt_raw(261, 0, 3, (i64)most, 0, 0, 0);
  i64 act[4] = {(i64)rt_on_fault, 0xC8000004, 0, 0};
  rt_raw(132, (i64)small, 0, 0, 0, 0, 0); rt_raw(134, 11, (i64)act, 0, 8, 0, 0); rt_raw(134, 7, (i64)act, 0, 8, 0, 0);
#endif
}
#else
static void rt_on_fault(int n, siginfo_t *info, void *more) { (void)n; rt_there_from(more); rt_fault((i64)info->si_addr, 0); }
static void rt_guard(i64 size) {
  static __thread char room[65536]; stack_t small = {0}; small.ss_sp = room; small.ss_size = sizeof room; if (sigaltstack(&small, 0)) return;
  rt_set(27, (i64)&small); rt_set(28, size);
  struct sigaction act = {0}; act.sa_sigaction = rt_on_fault; act.sa_flags = SA_ONSTACK | SA_SIGINFO | SA_NODEFER | SA_RESETHAND; sigaction(SIGSEGV, &act, 0); sigaction(SIGBUS, &act, 0);
}
#endif
static str rt_text(const char *s) { i64 n = 0; while (s[n]) n++; return (str){(u8 *)s, n}; }
COLD static void rt_oob(const char *at, i64 i, i64 n) { rt_set(39, 1); rt_here(); F@0(rt_text(at), i, n); __builtin_unreachable(); }
COLD static void rt_trap(str at, str m) { rt_set(39, 1); rt_here(); F@1(at, m); __builtin_unreachable(); }
COLD static void rt_fail(const char *at, const char *m) { rt_set(39, 1); rt_here(); F@1(rt_text(at), rt_text(m)); __builtin_unreachable(); }
COLD static void rt_over(const char *at) { rt_set(39, 1); rt_here(); F@1(rt_text(at), (str){(u8 *)"integer overflow", 16}); __builtin_unreachable(); }
#if RT_GROWS || RT_ASKS
__attribute__((cold, noinline)) static void rt_oom(i64 e) { if (!rt_syscall(1004, e, 0, 0, 0, 0, 0)) return; rt_set(1, rt_get(1) + 65536); rt_trap((str){(u8 *)"new", 3}, (str){(u8 *)"out of memory", 13}); }
#else
COLD static void rt_oom(i64 e) { rt_set(1, rt_get(1) + 65536); rt_trap((str){(u8 *)"new", 3}, (str){(u8 *)"out of memory", 13}); }
#endif
COLD static void rt_slice(const char *at, i64 a, i64 b, i64 n) { (void)a; rt_set(39, 1); rt_here(); if ((u64)b > (u64)n) F@0(rt_text(at), b, n); rt_fail(at, "slice start is past its end"); }
// how a check calls these: see src/stubs.fang
#ifdef FANG_DEBUG
#define RT_OVER rt_over
#define RT_FAIL rt_fail
#define RT_OOB rt_oob
#define RT_SLICE rt_slice
#else
enum { rt_far = 0 };
#define RT_OVER(at) do { if (rt_far) rt_over(at); t_ = at; goto uo_; } while (0)
#define RT_FAIL(at, m) do { if (rt_far) rt_fail(at, m); t_ = at; m_ = m; goto uf_; } while (0)
#define RT_OOB(at, i, n) do { if (rt_far) rt_oob(at, i, n); t_ = at; i_ = i; n_ = n; goto ub_; } while (0)
#define RT_SLICE(at, a, b, n) do { if (rt_far) rt_slice(at, a, b, n); t_ = at; i_ = a; e_ = b; n_ = n; goto us_; } while (0)
#endif
// for loops that look back only at their end: is |x| + n * m at most `most`, does every product of numbers of these sizes fit?
// see src/carry.fang: what clang makes of `a < b ? a : b` may be a jump
#if RT_CPU == 0 && !defined(__wasm__)
INL i64 rt_min(i64 a, i64 b) { __asm__("cmpq %1,%0\n\tcmovgq %1,%0" : "+r"(a) : "r"(b) : "cc"); return a; }
INL i64 rt_max(i64 a, i64 b) { __asm__("cmpq %1,%0\n\tcmovlq %1,%0" : "+r"(a) : "r"(b) : "cc"); return a; }
#else
INL i64 rt_min(i64 a, i64 b) { return a < b ? a : b; }
INL i64 rt_max(i64 a, i64 b) { return a > b ? a : b; }
#endif
INL u64 rt_plus(u64 a, u64 b) { return a + b < a ? ~0ull : a + b; }
INL b8 rt_room(i64 x, u64 n, u64 m, u64 most) { u64 p, a = x < 0 ? 0 - (u64)x : (u64)x; return !__builtin_mul_overflow(n, m, &p) && a <= most && p <= most - a; }
INL b8 rt_fits(u64 a, u64 b) { u64 p; return !__builtin_mul_overflow(a + 1, b + 1, &p) && p <= 9223372036854775807ull; }
// see src/ends.fang: sums and products that are only worked out to see whether they fit
INL i64 rt_sum(i64 a, i64 b, b8 *o) { i64 r; *o |= __builtin_add_overflow(a, b, &r); return r; }
INL i64 rt_minus(i64 a, i64 b, b8 *o) { i64 r; *o |= __builtin_sub_overflow(a, b, &r); return r; }
INL i64 rt_times(i64 a, i64 b, b8 *o) { i64 r; *o |= __builtin_mul_overflow(a, b, &r); return r; }
INL i64 rt_within(i64 x, i64 least, i64 most, b8 *o) { *o |= x < least || x > most; return x; }
INL void rt_inside(i64 i, i64 n, b8 *o) { *o |= (u64)i >= (u64)n; }
INL i64 rt_len(i64 n, str at) { if (UNLIKELY((u64)n > (1ull << 40))) rt_trap(at, (str){(u8 *)"invalid array length", 20}); return n; }
INL void rt_copy(i64 d, i64 s, i64 n) { __builtin_memcpy((void *)d, (void *)s, n); }
INL void rt_store(i64 p, i64 v) { __builtin_memcpy((void *)p, &v, 8); }
INL void rt_zero(i64 d, i64 n) { __builtin_memset((void *)d, 0, n); }
#ifdef __wasm__
INL u64 rt_mul_high(u64 a, u64 b) {
  u64 al = (u32)a, ah = a >> 32, bl = (u32)b, bh = b >> 32, m = ah * bl + (al * bl >> 32), n = al * bh + (u32)m;
  return ah * bh + (m >> 32) + (n >> 32);
}
#else
INL u64 rt_mul_high(u64 a, u64 b) { return (u64)((unsigned __int128)a * b >> 64); }
#endif
// `b` if `c` is not 0, else `a`, where nobody can guess which: without this clang often makes a jump of it
INL i64 rt_pick(i64 c, i64 a, i64 b) { return __builtin_unpredictable(c != 0) ? b : a; }
// The same number, but the C compiler knows nothing about it any more. It sees otherwise that a mask made from a secret is all ones or all zeros, and makes
// a jump of it, whose way others on the same computer can watch.
INL u64 rt_blind(u64 x) { __asm__("" : "+r"(x)); return x; }
// Zeros that stay. clang leaves a plain `memset` out where nobody reads the memory afterwards, which is just what is so with a secret that is no longer
// needed: here it is told that somebody does.
INL void rt_wipe(i64 p, i64 n) { __builtin_memset((void *)p, 0, n); __asm__ volatile("" : : "r"(p) : "memory"); }
// The same for what the functions called before have left below the caller's part of the stack.
__attribute__((noinline, unused)) static void rt_wipe_stack(i64 n) { rt_wipe((i64)__builtin_alloca(n), n); }
// Does `p` lie in memory that the program was given, and not among its constants, which cannot be written to?
__attribute__((noinline, unused)) static i64 rt_ours(i64 p) {
  for (i64 i = 0; i < RT_MAXT; i++) if (rt_t[i].slot[6] && p >= rt_t[i].slot[6] && p < __atomic_load_n(&rt_t[i].slot[0], __ATOMIC_RELAXED)) return 1;
  return 0;
}
// From `p` on, 32 places at a time: where neither `a` is at a place nor `b` at the one `ahead` bytes behind it, nobody needs to look. `a` and `b`
// are eight times the same byte, what is looked at ends before `end`.
INL i64 rt_skip(i64 p, i64 end, i64 ahead, i64 a, i64 b) {
#ifndef __wasm__
  typedef u8 v32u __attribute__((vector_size(32))); typedef u8 v32a __attribute__((vector_size(32), aligned(1), may_alias));
  v32u x = (v32u)(v32){a, a, a, a}, y = (v32u)(v32){b, b, b, b};
  while (p + ahead + 32 <= end) {
    v32 m = (v32)((*(const v32a *)p == x) & (*(const v32a *)(p + ahead) == y));
    if (m[0] | m[1] | m[2] | m[3]) break;
    p += 32;
  }
#endif
  return p;
}
#ifdef FANG_SHA
// SHA-256 of `n` blocks at `p`, by what the processor has for it; `to` holds the eight numbers. 0: it has nothing.
typedef u32 rt_v4 __attribute__((vector_size(16))); typedef u32 rt_v4u __attribute__((vector_size(16), aligned(1), may_alias)); typedef u8 rt_v16 __attribute__((vector_size(16)));
#if (RT_CPU == 0 && defined(__x86_64__)) || RT_CPU == 1
static const u32 rt_sha_k[64] = {
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
#define RT_SWAB(v) (rt_v4)__builtin_shufflevector((rt_v16)(v), (rt_v16)(v), 3, 2, 1, 0, 7, 6, 5, 4, 11, 10, 9, 8, 15, 14, 13, 12)
#endif
#if RT_CPU == 0 && defined(__x86_64__)
typedef int rt_s4 __attribute__((vector_size(16)));
static b8 rt_sha_asked(void) {
  u32 a = 0, b, c, d; __asm__("cpuid" : "+a"(a), "=b"(b), "=c"(c), "=d"(d)); if (a < 7) return 0;
  a = 1; __asm__("cpuid" : "+a"(a), "=b"(b), "=c"(c), "=d"(d)); if ((c & (1u << 9 | 1u << 19)) != (1u << 9 | 1u << 19)) return 0;
  a = 7; c = 0; __asm__("cpuid" : "+a"(a), "=b"(b), "+c"(c), "=d"(d)); return b >> 29 & 1;
}
__attribute__((target("sha,sse4.1,ssse3"), noinline)) static void rt_sha_go(u32 *h, const u8 *p, i64 n) {
  rt_v4 x = *(rt_v4u *)h, y = *(rt_v4u *)(h + 4), s = __builtin_shufflevector(x, y, 5, 4, 1, 0), t = __builtin_shufflevector(x, y, 7, 6, 3, 2);
  for (; n > 0; n--, p += 64) {
    rt_v4 w[4], s0 = s, t0 = t;
    for (int i = 0; i < 16; i++) {
      rt_v4 m;
      if (i < 4) m = RT_SWAB(*(const rt_v4u *)(p + i * 16));
      else {
        m = (rt_v4)__builtin_ia32_sha256msg1((rt_s4)w[i & 3], (rt_s4)w[(i + 1) & 3]) + __builtin_shufflevector(w[(i + 2) & 3], w[(i + 3) & 3], 1, 2, 3, 4);
        m = (rt_v4)__builtin_ia32_sha256msg2((rt_s4)m, (rt_s4)w[(i + 3) & 3]);
      }
      w[i & 3] = m; m += *(const rt_v4u *)(rt_sha_k + i * 4);
      t = (rt_v4)__builtin_ia32_sha256rnds2((rt_s4)t, (rt_s4)s, (rt_s4)m);
      s = (rt_v4)__builtin_ia32_sha256rnds2((rt_s4)s, (rt_s4)t, (rt_s4)__builtin_shufflevector(m, m, 2, 3, 2, 3));
    }
    s += s0; t += t0;
  }
  *(rt_v4u *)h = __builtin_shufflevector(s, t, 3, 2, 7, 6); *(rt_v4u *)(h + 4) = __builtin_shufflevector(s, t, 1, 0, 5, 4);
}
#elif RT_CPU == 1
#if RT_LINUX && !RT_FREE
#include <sys/auxv.h>
#endif
static b8 rt_sha_asked(void) {
#if defined(__APPLE__)
  return 1;
#elif defined(_WIN32)
  return IsProcessorFeaturePresent(30) != 0; // PF_ARM_V8_CRYPTO_INSTRUCTIONS_AVAILABLE
#elif RT_FREE
  i64 *p = (i64 *)rt_t[0].slot[3]; if (!p) return 0;
  p += *p + 2; while (*p) p++;
  for (p++; *p; p += 2) if (*p == 16) return p[1] >> 6 & 1; // AT_HWCAP, HWCAP_SHA2
  return 0;
#elif RT_LINUX
  return getauxval(16) >> 6 & 1;
#else
  return 0;
#endif
}
#ifndef RT_SHA_ARM
#define RT_SHA_ARM(op, d, a, b) __asm__(".arch_extension sha2\n\t" op : "+w"(d) : "w"(a), "w"(b))
#endif
__attribute__((noinline)) static void rt_sha_go(u32 *h, const u8 *p, i64 n) {
  rt_v4 s = *(rt_v4u *)h, t = *(rt_v4u *)(h + 4);
  for (; n > 0; n--, p += 64) {
    rt_v4 w[4], s0 = s, t0 = t;
    for (int i = 0; i < 16; i++) {
      rt_v4 m = i < 4 ? RT_SWAB(*(const rt_v4u *)(p + i * 16)) : w[i & 3], was = s;
      if (i >= 4) {
        RT_SHA_ARM("sha256su0 %0.4s, %1.4s", m, w[(i + 1) & 3], m);
        RT_SHA_ARM("sha256su1 %0.4s, %1.4s, %2.4s", m, w[(i + 2) & 3], w[(i + 3) & 3]);
      }
      w[i & 3] = m; m += *(const rt_v4u *)(rt_sha_k + i * 4);
      RT_SHA_ARM("sha256h %q0, %q1, %2.4s", s, t, m);
      RT_SHA_ARM("sha256h2 %q0, %q1, %2.4s", t, was, m);
    }
    s += s0; t += t0;
  }
  *(rt_v4u *)h = s; *(rt_v4u *)(h + 4) = t;
}
#endif
static i64 rt_sha(i64 to, i64 p, i64 n) {
#if (RT_CPU == 0 && defined(__x86_64__)) || RT_CPU == 1
  static i32 known; i32 k = __atomic_load_n(&known, __ATOMIC_RELAXED); // 1: no, 2: yes
  if (!k) { k = rt_sha_asked() + 1; __atomic_store_n(&known, k, __ATOMIC_RELAXED); }
  if (k == 2) { rt_sha_go((u32 *)to, (const u8 *)p, n); return 1; }
#endif
  return 0;
}
#endif
INL i64 rt_ctz(u64 x) { return x ? __builtin_ctzll(x) : 64; }
INL i64 rt_clz(u64 x) { return x ? __builtin_clzll(x) : 64; }
// the processor makes a NaN with the sign set, clang one without when it works it out beforehand: one and the same for who looks at the bits
INL u64 rt_f64_bits(f64 x) { u64 r; __builtin_memcpy(&r, &x, 8); return r == 0xFFF8000000000000ull ? 0x7FF8000000000000ull : r; }
INL f64 rt_bits_f64(u64 x) { f64 r; __builtin_memcpy(&r, &x, 8); return r; }
INL u32 rt_f32_bits(f32 x) { u32 r; __builtin_memcpy(&r, &x, 4); return r == 0xFFC00000u ? 0x7FC00000u : r; }
INL f32 rt_bits_f32(u32 x) { f32 r; __builtin_memcpy(&r, &x, 4); return r; }
INL b8 rt_overlap(void *a, i64 an, void *b, i64 bn) { return an > 0 && bn > 0 && (u8 *)a < (u8 *)b + bn && (u8 *)b < (u8 *)a + an; }
#ifdef FANG_C
#ifdef __APPLE__
#define RT_C_NAME "_"
#else
#define RT_C_NAME ""
#endif
static char *rt_to_c(str s, str at) { // C ends text with a zero, so there can be none inside
  if (s.n && memchr(s.p, 0, s.n)) rt_trap(at, (str){(u8 *)"text for C has a zero byte in it", 32});
  char *p = rt_new(s.n + 1); if (s.n) __builtin_memcpy(p, s.p, s.n); p[s.n] = 0; return p;
}
static str rt_from_c(char *s) { if (!s) return (str){(u8 *)"", 0}; i64 n = strlen(s); u8 *p = rt_new(n); __builtin_memcpy(p, s, n); return (str){p, n}; }
#endif
typedef struct { i64 cur;
#ifdef FANG_PAR
  i64 n, w[RT_MAXT];
#endif
} rt_scratch;
INL void rt_scratch_begin(rt_scratch *m) { m->cur = rt_mark_get();
#ifdef FANG_PAR
  m->n = rt_get(11) ? -1 : rt_started ? rt_nthreads : 0;
  for (i64 i = 1; i < m->n; i++) { m->w[i] = rt_t[i].slot[0]; rt_t[i].slot[43] = 0; }
#endif
}
INL void rt_scratch_end(rt_scratch *m) { rt_mark_put(m->cur);
#ifdef FANG_PAR
  if (m->n >= 0 && rt_started) for (i64 i = 1; i < rt_nthreads; i++) {
    i64 to = i < m->n ? m->w[i] : rt_t[i].slot[6], c = rt_t[i].slot[0];
    if (c > rt_t[i].slot[2]) rt_t[i].slot[2] = c;
    RT_POISON(to, c);
    rt_t[i].slot[0] = to; rt_t[i].slot[43] = 0; if (rt_t[i].slot[47] > to) rt_t[i].slot[47] = 0; // (43: or a text made there later could grow into its neighbour)
  }
#endif
}
