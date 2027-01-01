// The runtime of a library (`fang build --lib`), behind the one that programs have, see src/prelude.c. One call at a time: whoever comes in
// meanwhile waits. Each begins with empty memory and none of the last one's state, so that it does not matter how the last one ended.
#define RT_STR_(x) #x
#define RT_STR(x) RT_STR_(x)
#define RT_NAMED(name) __asm__(RT_STR(__USER_LABEL_PREFIX__) name) // its name for the host; in here it has another, which cannot meet one of C
#ifdef __wasm__
typedef u32 rt_n;
#define RT_OUT(name) __attribute__((visibility("default"), export_name(name)))
#else
typedef i64 rt_n;
#ifdef _WIN32
#define RT_OUT(name) __declspec(dllexport)
#else
#define RT_OUT(name) __attribute__((visibility("default")))
#endif
#endif
enum { RT_FAILED = 1, RT_REFUSED = 2 };
// How much memory (of each thread) stays for the next call, the rest goes back to the system.
#define RT_KEEP (64ll << 20)
static char rt_told[1000]; static i64 rt_ntold; // the last words of this call
static i64 rt_note(i64 p, i64 n) {
  for (i64 i = 0; i < n && rt_ntold < (i64)sizeof rt_told - 1; i++) rt_told[rt_ntold++] = ((char *)p)[i];
  return n;
}
static void rt_say(const char *s) { str t = rt_text(s); rt_note((i64)t.p, t.n); }
// The message for the host: without what only makes sense on a terminal, and not cut off within a character
static str rt_last_words(void) {
  str s = {(u8 *)rt_told, rt_ntold};
  if (s.n == sizeof rt_told - 1) { while (s.n && (s.p[s.n - 1] & 0xC0) == 0x80) s.n--; if (s.n && s.p[s.n - 1] >= 0xC0) s.n--; }
  while (s.n && s.p[s.n - 1] == '\n') s.n--;
  for (int k = 0; k < 2; k++) { const char *w = k ? "trap at " : "fang: "; i64 n = k ? 8 : 6; if (s.n >= n && !memcmp(s.p, w, n)) { s.p += n; s.n -= n; } }
  return s;
}
static void rt_flush(void) {
  i64 p = rt_t[0].slot[4], n = rt_t[0].slot[5]; rt_t[0].slot[5] = 0;
  while (n > 0) { i64 r = rt_syscall(1, 1, p, n, 0, 0, 0); if (r == -4) continue; if (r <= 0) break; p += r; n -= r; }
}
#ifdef __wasm__
__attribute__((import_module("fang"), import_name("fail"), noreturn)) void rt_thrown(const u8 *p, i32 n);
#endif
#if !defined(FANG_PAR) && !defined(__wasm__)
static jmp_buf *rt_jump[1]; static b8 rt_ran;
#endif
COLD static void rt_leave(i64 code) {
  if (code >= 0 && !rt_failing) { // not by a mistake: `exit`
    rt_failing = 1; char d[24]; int k = 24; u64 v = code; d[--k] = 0; do d[--k] = '0' + v % 10; while (v /= 10);
    rt_say("the library called exit("); rt_say(d + k); rt_say(")");
  }
#ifdef __wasm__
  str s = rt_last_words(); rt_flush(); rt_thrown(s.p, (i32)s.n);
#else
  longjmp(*rt_jump[rt_get(10)], 1);
#endif
}

// ---- before the first call
#ifdef _WIN32
static char *rt_utf8(const WCHAR *w) { int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, 0, 0, 0, 0); char *s = malloc(n + 1); if (!s) rt_die("fang: out of memory\n", 20); WideCharToMultiByte(CP_UTF8, 0, w, -1, s, n, 0, 0); return s; }
#elif defined(__APPLE__)
#include <crt_externs.h>
#elif defined(__FreeBSD__)
extern char **environ __attribute__((weak)); // the program has it, not libc
#elif !defined(__wasm__)
extern char **environ;
#endif
#if !defined(_WIN32) && !defined(__wasm__)
static void rt_in_copy(void);
#endif
// What the system lays out for a program: no arguments, and the environment as it is now, in a copy, because the host may change its own.
static void rt_surroundings(void) {
  static i64 none[4]; rt_t[0].slot[3] = (i64)none;
#ifndef __wasm__
#ifdef _WIN32
  DWORD std[3] = {STD_INPUT_HANDLE, STD_OUTPUT_HANDLE, STD_ERROR_HANDLE};
  for (int i = 0; i < 3; i++) { HANDLE h = GetStdHandle(std[i]); if (h && h != INVALID_HANDLE_VALUE) { rt_f[i].kind = GetFileType(h) == FILE_TYPE_PIPE ? 5 : 1; rt_f[i].h = h; } else rt_f[i].kind = 4; }
  WCHAR *all = GetEnvironmentStringsW(); i64 m = 0, k = 0; for (WCHAR *e = all; *e; e += lstrlenW(e) + 1) m++;
  i64 *p = malloc((m + 4) * 8); if (!p) rt_die("fang: out of memory\n", 20); p[k++] = 0; p[k++] = 0;
  for (WCHAR *e = all; *e; e += lstrlenW(e) + 1) if (*e != '=') p[k++] = (i64)rt_utf8(e);
  FreeEnvironmentStringsW(all);
#else
#ifdef __APPLE__
  char **v = *_NSGetEnviron();
#elif defined(__FreeBSD__)
  char **v = &environ ? environ : 0;
#else
  char **v = environ;
#endif
  i64 m = 0, k = 0, size = 0; for (; v && v[m]; m++) size += strlen(v[m]) + 1;
  i64 *p = malloc((m + 3) * 8 + size); if (!p) rt_die("fang: out of memory\n", 20);
  char *t = (char *)(p + m + 3); p[k++] = 0; p[k++] = 0;
  for (i64 i = 0; i < m; i++) { i64 n = strlen(v[i]) + 1; memcpy(t, v[i], n); p[k++] = (i64)t; t += n; }
#endif
  p[k] = 0; rt_t[0].slot[3] = (i64)p;
#endif
}
static void rt_settle(void) {
  static b8 done; if (done) return;
  rt_t[0].self = &rt_t[0]; rt_surroundings();
  rt_syscall(318, (i64)&rt_t[0].slot[20], 8, 0, 0, 0, 0);
  rt_arena_main();
#if !defined(_WIN32) && !defined(__wasm__)
  static b8 told; if (!told) told = !pthread_atfork(0, 0, rt_in_copy);
#endif
  done = 1;
}

// ---- around every call
// What was used goes back, up to what will do for the next call.
static void rt_clear_out(rt_thread *t) {
  i64 *s = t->slot, base = s[6], keep = (base + RT_KEEP + 65535) & -65536; if (!base) return;
  if (s[0] > s[2]) s[2] = s[0];
  RT_POISON(base, s[2]);
  s[0] = base;
#ifdef _WIN32
  if (s[1] > keep && VirtualFree((void *)(keep + 65536), s[1] - keep, MEM_DECOMMIT)) { s[1] = keep; if (s[2] > keep) s[2] = keep; }
#elif !defined(__wasm__)
  if (s[2] > keep) { i64 to = (s[2] + 65535) & -65536; if (!rt_syscall(28, keep, to - keep, 4, 0, 0, 0)) s[2] = keep; }
#endif
}
static void rt_fresh(rt_thread *t) {
  static const u8 what[] = {9, 11, 19, 21, 22, 23, 24, 29, 33, 39, 40, 41, 42, 43, 45, 46, 47, 58};
  for (u64 i = 0; i < sizeof what; i++) t->slot[what[i]] = t != rt_t && what[i] == 11;
  t->slot[27] = t->slot[28];
}
#ifndef __wasm__
#ifdef _WIN32
static SRWLOCK rt_door = SRWLOCK_INIT;
#define RT_ENTER() AcquireSRWLockExclusive(&rt_door)
#define RT_EXIT() ReleaseSRWLockExclusive(&rt_door)
#else
static pthread_mutex_t rt_door = PTHREAD_MUTEX_INITIALIZER;
#define RT_ENTER() pthread_mutex_lock(&rt_door)
#define RT_EXIT() pthread_mutex_unlock(&rt_door)
// In a process that was copied (`fork`) only one thread is left, and nobody else is in here.
static void rt_in_copy(void) {
  pthread_mutex_t open = PTHREAD_MUTEX_INITIALIZER; rt_door = open;
#ifdef FANG_PAR
  rt_started = 0; rt_ready = 0; rt_epoch = 0; rt_sleepers = 0; rt_active = 0; rt_left = 0; rt_next = 0;
#if !RT_LINUX
  pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; pthread_cond_t c = PTHREAD_COND_INITIALIZER; rt_lock = m; rt_cond = c;
#endif
#endif
}
#endif
// What belongs to a thread of the host: whether it is in a call, where its stack lies, and what its last call that failed had to say.
typedef struct { b8 inside; i64 low, high; char why[sizeof rt_told]; } rt_guest;
#if RT_LINUX
// Not as `__thread`: there is little room for that in what is loaded into a program that runs, and `rt_me` is all that is worth it.
int pthread_getattr_np(pthread_t, pthread_attr_t *);
static pthread_key_t rt_key; static pthread_once_t rt_once = PTHREAD_ONCE_INIT; static b8 rt_keyed;
static void rt_make_key(void) { rt_keyed = !pthread_key_create(&rt_key, free); }
static rt_guest *rt_who(void) {
  static rt_guest shared; pthread_once(&rt_once, rt_make_key); if (!rt_keyed) return &shared; // (then a call from within itself is not told apart from one of another thread)
  rt_guest *g = pthread_getspecific(rt_key); if (LIKELY(g != 0)) return g;
  g = calloc(1, sizeof *g); if (!g) return &shared; if (pthread_setspecific(rt_key, g)) { free(g); return &shared; } return g;
}
#else
static rt_guest *rt_who(void) { static __thread rt_guest g; return &g; }
#endif
// The address below which a function that may call itself must not begin.
static i64 rt_floor(rt_guest *g) {
  i64 here = (i64)__builtin_frame_address(0);
  if (here <= g->low || here > g->high) {
#ifdef _WIN32
    ULONG_PTR a, b; GetCurrentThreadStackLimits(&a, &b); g->low = a; g->high = b;
#elif defined(__APPLE__)
    g->high = (i64)pthread_get_stackaddr_np(pthread_self()); g->low = g->high - pthread_get_stacksize_np(pthread_self());
#elif RT_LINUX
    pthread_attr_t a; void *p; size_t n; if (!pthread_getattr_np(pthread_self(), &a)) { if (!pthread_attr_getstack(&a, &p, &n)) { g->low = (i64)p; g->high = g->low + n; } pthread_attr_destroy(&a); }
#endif
    if (here <= g->low || here > g->high) return here - (128 << 10); // a stack that somebody made by hand: nobody knows its size
  }
  i64 room = (g->high - g->low) / 4; return g->low + (room < 256 << 10 ? room : 256 << 10);
}
static int rt_refuse(const char *who, const char *why) {
  char *to = rt_who()->why; i64 k = 0; while (*who && k < (i64)sizeof rt_told - 1) to[k++] = *who++; while (*why && k < (i64)sizeof rt_told - 1) to[k++] = *why++; to[k] = 0; return RT_REFUSED;
}
static int rt_call(void (*go)(void *), void *with) {
  rt_guest *g = rt_who(); if (g->inside) return rt_refuse("", "the library was called from within itself");
  RT_ENTER();
  jmp_buf out; int r = 0; g->inside = 1;
  rt_become(&rt_t[0]); rt_jump[0] = &out; rt_failing = 0; rt_first = 0; rt_ntold = 0; rt_ran = 0;
  if (!setjmp(out)) { rt_settle(); rt_fresh(&rt_t[0]); rt_t[0].slot[0] = rt_t[0].slot[6]; rt_t[0].slot[27] = rt_floor(g); go(with); } else {
    str s = rt_last_words(); memcpy(g->why, s.p, s.n); g->why[s.n] = 0; r = RT_FAILED;
  }
  if (rt_t[0].slot[5]) rt_flush();
  rt_clear_out(&rt_t[0]);
#ifdef FANG_PAR
  if (rt_ran) { // whoever woke up late must be out before the next call, or the host, changes what it looks at
    __atomic_fetch_add(&rt_epoch, 1, __ATOMIC_SEQ_CST);
    while (__atomic_load_n(&rt_active, __ATOMIC_SEQ_CST)) rt_pause();
    for (i64 i = 1; i < rt_nthreads; i++) rt_clear_out(&rt_t[i]);
  }
#endif
  g->inside = 0;
  RT_EXIT();
  return r;
}
// A result that the host keeps, with a zero behind it, which is none of its bytes
static void *rt_give_out(const void *p, i64 n) {
  u8 *q = malloc(n + 1); if (!q) rt_trap((str){(u8 *)"new", 3}, (str){(u8 *)"out of memory", 13});
  if (n) memcpy(q, p, n); q[n] = 0; return q;
}
// UTF-8 as the standard has it: nothing longer than it need be, no halves of pairs, nothing behind U+10FFFF
static b8 rt_is_text(const u8 *p, i64 n) {
  i64 i = 0;
  while (i < n) {
    while (i + 8 <= n && !(*(const u64u *)(p + i) & 0x8080808080808080ull)) i += 8;
    if (i >= n) break;
    u8 c = p[i]; if (c < 0x80) { i++; continue; }
    i64 k = c >= 0xC2 && c < 0xE0 ? 1 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0; if (!k || n - i <= k) return 0;
    u8 d = p[i + 1]; if (d < (c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80) || d > (c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF)) return 0;
    for (i64 j = 2; j <= k; j++) if ((p[i + j] & 0xC0) != 0x80) return 0;
    i += k + 1;
  }
  return 1;
}
static const char *rt_odd(const void *p, i64 n, i64 size) {
  if (n < 0) return "the length is negative";
  if (n > (1ll << 46) / size) return "the length is too large";
  if (!n) return 0; // where nothing lies does not matter: ctypes gives an empty array any address
  if (!p) return "a null pointer";
  return (i64)p & (size - 1) ? "the address is not a multiple of the size of a number" : 0;
}
#else
// In WebAssembly there is one thread, arguments are put into the library's own memory, and results are read from there before the next call.
#define rt_call(go, with) (go(with), 0)
#define rt_give_out(p, n) ((void *)(p))
static i64 rt_slots[4];
RT_OUT("fang_slots") i64 *rt_w_slots(void) { return rt_slots; }
RT_OUT("fang_begin") void rt_w_begin(void) { rt_failing = 0; rt_first = 0; rt_ntold = 0; rt_settle(); rt_clear_out(&rt_t[0]); rt_fresh(&rt_t[0]); rt_t[0].slot[5] = 0; }
RT_OUT("fang_room") void *rt_w_room(u32 n) { return rt_new(n); }
// What was thrown past the library leaves its stack as it was.
RT_OUT("fang_stack") i32 rt_w_stack(i32 to) { i32 was; __asm__("global.get __stack_pointer\nlocal.set %0" : "=r"(was)); if (to) __asm__ volatile("local.get %0\nglobal.set __stack_pointer" :: "r"(to)); return was; }
#endif
#ifndef __wasm__
#if RT_CPU == 0
#define RT_SP() ({ i64 s_; __asm__("mov %%rsp,%0" : "=r"(s_)); s_; })
#elif RT_CPU == 1
#define RT_SP() ({ i64 s_; __asm__("mov %0,sp" : "=r"(s_)); s_; })
#else
#define RT_SP() ((i64)__builtin_frame_address(0))
#endif
#define RT_DEEP(at) if (UNLIKELY(RT_SP() < rt_get(27))) rt_set(27, 0), rt_fail(at, "stack overflow: the calls go too deep; is there a recursion that never ends?");
#else
#define RT_DEEP(at)
#endif
