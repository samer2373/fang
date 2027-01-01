// The system side of the runtime. Fang's library speaks in Linux x86-64 system calls: number, arguments, and a negative
// error number as the answer. This file answers them everywhere else, so that std/ and the generated C are the same on all
// systems. Numbers from 1000 on exist only here: 1000 which system, 1001 a call's own number, 1002 start a program,
// 1004 more memory for an arena, 1005 limit an arena, 1006 shared memory by name, 1007 path of this program.
#define RT_BOOK(w) i64 *w = (i64 *)(b)
#if !RT_LINUX && !defined(__wasi__)
// Addresses as Linux writes them (2 for IPv4, 10 for IPv6) and as this system does.
static int rt_to_sa(i64 b, struct sockaddr_storage *o) {
  __builtin_memset(o, 0, sizeof *o); int z;
  if (*(u16 *)b == 10) { struct sockaddr_in6 *s = (void *)o; s->sin6_family = AF_INET6; __builtin_memcpy(&s->sin6_port, (u8 *)b + 2, 2); __builtin_memcpy(&s->sin6_addr, (u8 *)b + 8, 16); __builtin_memcpy(&s->sin6_scope_id, (u8 *)b + 24, 4); z = sizeof *s; }
  else { struct sockaddr_in *s = (void *)o; s->sin_family = AF_INET; __builtin_memcpy(&s->sin_port, (u8 *)b + 2, 2); __builtin_memcpy(&s->sin_addr, (u8 *)b + 4, 4); z = sizeof *s; }
#ifndef _WIN32
  o->ss_len = z;
#endif
  return z;
}
static void rt_from_sa(struct sockaddr_storage *o, i64 b) {
  if (o->ss_family == AF_INET6) { struct sockaddr_in6 *s = (void *)o; __builtin_memset((void *)b, 0, 28); *(u16 *)b = 10; __builtin_memcpy((u8 *)b + 2, &s->sin6_port, 2); __builtin_memcpy((u8 *)b + 8, &s->sin6_addr, 16); __builtin_memcpy((u8 *)b + 24, &s->sin6_scope_id, 4); }
  else { struct sockaddr_in *s = (void *)o; __builtin_memset((void *)b, 0, 16); *(u16 *)b = 2; __builtin_memcpy((u8 *)b + 2, &s->sin_port, 2); __builtin_memcpy((u8 *)b + 4, &s->sin_addr, 4); }
}
// What a name stands for: for each address its length and its bytes, 24 bytes in all.
static i64 rt_addresses(struct addrinfo *r, i64 *out, i64 most) {
  i64 n = 0;
  for (; r && n < most; r = r->ai_next) {
    i64 *o = out + n * 3; o[1] = o[2] = 0;
    if (r->ai_family == AF_INET) { o[0] = 4; __builtin_memcpy(o + 1, &((struct sockaddr_in *)r->ai_addr)->sin_addr, 4); n++; }
    else if (r->ai_family == AF_INET6 && !((struct sockaddr_in6 *)r->ai_addr)->sin6_scope_id) { o[0] = 16; __builtin_memcpy(o + 1, &((struct sockaddr_in6 *)r->ai_addr)->sin6_addr, 16); n++; }
  }
  return n;
}
#endif
#if RT_LINUX && RT_CPU == 0
// the kernel answers by itself
#elif RT_LINUX
// ---------------------------------------------------------------- Linux on other processors
static const struct { short x, g; } rt_nr[] = {{0,63},{1,64},{2,56},{3,57},{4,79},{5,80},{7,73},{8,62},{9,222},{10,226},{11,215},{13,134},{16,29},{18,68},{28,233},{33,24},
  {35,101},{38,103},{39,172},{41,198},{42,203},{44,206},{48,210},{49,200},{50,201},{51,204},{52,205},{54,208},{55,209},{56,220},{57,220},{59,221},{60,93},{61,260},{62,129},{72,25},{73,32},{74,82},{75,83},
  {77,46},{79,17},{82,276},{83,34},{84,35},{87,35},{89,78},{91,52},{110,173},{157,167},{202,98},{204,123},{217,61},{228,113},{231,94},{232,22},{233,21},
  {285,47},{288,242},{291,20},{293,59},{318,278},{319,279},{444,444},{445,445},{446,446}};
static i64 rt_native(i64 n) { for (u64 i = 0; i < sizeof rt_nr / sizeof *rt_nr; i++) if (rt_nr[i].x == n) return rt_nr[i].g; return -38; }
static i64 rt_flags(i64 f) { // O_DIRECTORY has another bit on arm64
#ifdef __aarch64__
  if (f & 0x10000) f = (f & ~0x10000l) | 0x4000;
  if (f & 0x20000) f = (f & ~0x20000l) | 0x8000; // O_NOFOLLOW, too
#endif
  return f;
}
static i64 rt_syscall(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
  RT_GUEST(n, a, b, c);
  enum { HERE = -100 }; i64 r;
  switch (n) {
  case 1000: return RT_HOST;
  case 1001: return rt_native(a);
#if RT_ASKS
  case 1004: return rt_more(a);
#endif
  case 2: return rt_raw(56, HERE, a, rt_flags(b), c, 0, 0);
  case 4: case 5: {
    r = n == 4 ? rt_raw(79, HERE, a, b, 0, 0, 0) : rt_raw(80, a, b, 0, 0, 0, 0);
    if (r == 0) { RT_BOOK(w); w[3] = w[2] & 0xFFFFFFFF; }
    return r; }
  case 7: { i64 t[2] = {c / 1000, c % 1000 * 1000000}; return rt_raw(73, a, b, c < 0 ? 0 : (i64)t, 0, 8, 0); }
  case 13: { i64 to[4] = {0}, was[4] = {0}; if (b) to[0] = *(i64 *)b; r = rt_raw(134, a, b ? (i64)to : 0, (i64)was, 8, 0, 0); if (c) *(i64 *)c = was[0]; return r; }
  case 33: return rt_raw(24, a, b, 0, 0, 0, 0);
  case 57: return rt_raw(220, 17, 0, 0, 0, 0, 0);
  case 82: return rt_raw(276, HERE, a, HERE, b, 0, 0);
  case 83: return rt_raw(34, HERE, a, b, 0, 0, 0);
  case 84: return rt_raw(35, HERE, a, 0x200, 0, 0, 0);
  case 87: return rt_raw(35, HERE, a, 0, 0, 0, 0);
  case 89: return rt_raw(78, HERE, a, b, c, 0, 0);
  case 232: {
    struct { u32 what, pad; u64 data; } ev[1]; r = rt_raw(22, a, (i64)ev, 1, d, 0, 8);
    if (r > 0) { u32 *o = (u32 *)b; o[0] = ev[0].what; __builtin_memcpy(o + 1, &ev[0].data, 8); }
    return r; }
  case 233: {
    struct { u32 what, pad; u64 data; } ev = {0}; if (d) { u32 *o = (u32 *)d; ev.what = o[0]; __builtin_memcpy(&ev.data, o + 1, 8); }
    return rt_raw(21, a, b, c, (i64)&ev, 0, 0); }
  }
  if (n >= 1000 || (n = rt_native(n)) < 0) return -38;
  return rt_raw(n, a, b, c, d, e, f);
}
#elif defined(_WIN32)
// ---------------------------------------------------------------- Windows
// Found when first used: no library to link with, and nothing to load for a program without network.
#define LIB(dll, f) ({ static __typeof__(&f) p_; if (!p_ && !(p_ = (void *)GetProcAddress(LoadLibraryExW(L"" dll, 0, LOAD_LIBRARY_SEARCH_SYSTEM32), #f))) ExitProcess(3); p_; })
#define NET(f) LIB("ws2_32.dll", f)
typedef struct { i32 kind; HANDLE h; i32 how; WIN32_FIND_DATAW *dir; i32 first; } rt_file; // kind: 0 free, 1 file, 2 socket, 3 folder, 4 poll set, 5 pipe
#define RT_FILES 65536
static rt_file rt_f[RT_FILES];
static struct { HANDLE h; i64 code; } rt_child[1024];
static struct { i32 fd, what; u64 data; b8 deaf; } *rt_set_; static i32 rt_nset, rt_cset, rt_last;
static i64 rt_err(DWORD e) {
  switch (e) {
  case 0: return 0;
  case ERROR_FILE_NOT_FOUND: case ERROR_PATH_NOT_FOUND: case ERROR_INVALID_NAME: case ERROR_BAD_NETPATH: return -2;
  case ERROR_ACCESS_DENIED: case ERROR_SHARING_VIOLATION: case WSAEACCES: return -13;
  case ERROR_FILE_EXISTS: case ERROR_ALREADY_EXISTS: return -17;
  case ERROR_DIR_NOT_EMPTY: return -39;
  case WSAECONNREFUSED: return -111; case WSAETIMEDOUT: return -110; case WSAENETUNREACH: return -101; case WSAEHOSTUNREACH: return -113;
  case ERROR_LOCK_VIOLATION: case ERROR_IO_PENDING: case WSAEWOULDBLOCK: return -11;
  case ERROR_BROKEN_PIPE: case ERROR_NO_DATA: case ERROR_PIPE_NOT_CONNECTED: return -32;
  case ERROR_DISK_FULL: case ERROR_HANDLE_DISK_FULL: return -28;
  case ERROR_NOT_ENOUGH_MEMORY: case ERROR_COMMITMENT_LIMIT: return -12;
  case ERROR_INVALID_HANDLE: return -9;
  case ERROR_NOT_SAME_DEVICE: return -18;
  case WSAEADDRINUSE: return -98;
  case WSAECONNABORTED: return -103;
  case WSAECONNRESET: return -104;
  }
  return -5;
}
static i64 rt_last_err(void) { i64 r = rt_err(GetLastError()); return r ? r : -5; }
static i64 rt_net_err(void) { i64 r = rt_err(NET(WSAGetLastError)()); return r ? r : -5; }
static i64 rt_fd(i32 kind, HANDLE h) {
  for (i32 i = 3; i < RT_FILES; i++) if (!rt_f[i].kind) { __builtin_memset(&rt_f[i], 0, sizeof rt_f[i]); rt_f[i].kind = kind; rt_f[i].h = h; return i; }
  if (kind == 2) NET(closesocket)((SOCKET)h); else CloseHandle(h);
  return -24;
}
// A path for the system. Longer than the old limit of 260: as an absolute path that says so.
static b8 rt_path(i64 p, WCHAR *w) {
  if (!p) return 0;
  const char *s = (const char *)p;
  if (!*s) return 0;
  if (!strcmp(s, "/dev/null")) { w[0] = 'N'; w[1] = 'U'; w[2] = 'L'; w[3] = 0; return 1; }
  static WCHAR t[32768]; int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, -1, t, 32000);
  if (n <= 0) return 0;
  for (int i = 0; i < n; i++) if (t[i] == '/') t[i] = '\\';
  if (n > 200 && t[0] != '\\') { __builtin_memcpy(w, L"\\\\?\\", 8); DWORD k = GetFullPathNameW(t, 32000, w + 4, 0); return k > 0 && k < 32000; }
  __builtin_memcpy(w, t, n * 2); return 1;
}
static i64 rt_unix(FILETIME t) { return (i64)(((u64)t.dwHighDateTime << 32 | t.dwLowDateTime) / 10000000) - 11644473600ll; }
static i64 rt_stat(HANDLE h, i64 b) {
  RT_BOOK(w); __builtin_memset(w, 0, 144);
  BY_HANDLE_FILE_INFORMATION x; DWORD type = GetFileType(h);
  if (type != FILE_TYPE_DISK) { w[3] = type == FILE_TYPE_PIPE ? 0x1180 : 0x2180; return 0; }
  if (!GetFileInformationByHandle(h, &x)) return rt_last_err();
  w[0] = x.dwVolumeSerialNumber; w[1] = (i64)((u64)x.nFileIndexHigh << 32 | x.nFileIndexLow); w[2] = x.nNumberOfLinks;
  w[3] = x.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY ? 0x41FF : x.dwFileAttributes & FILE_ATTRIBUTE_READONLY ? 0x8124 : 0x81B6;
  w[6] = (i64)((u64)x.nFileSizeHigh << 32 | x.nFileSizeLow); w[9] = rt_unix(x.ftLastAccessTime); w[11] = w[13] = rt_unix(x.ftLastWriteTime); w[12] = (i64)(((u64)x.ftLastWriteTime.dwHighDateTime << 32 | x.ftLastWriteTime.dwLowDateTime) % 10000000 * 100);
  return 0;
}
static i64 rt_open(i64 path, i64 how) {
  static WCHAR w[33000]; if (!rt_path(path, w)) return -2;
  DWORD share = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE;
  if (how & 0x10000) { // a folder, to list it
    DWORD at = GetFileAttributesW(w); if (at == INVALID_FILE_ATTRIBUTES) return rt_last_err();
    if (!(at & FILE_ATTRIBUTE_DIRECTORY)) return -20;
    int n = lstrlenW(w); if (n > 32000) return -36;
    if (w[n - 1] != '\\') w[n++] = '\\';
    w[n++] = '*'; w[n] = 0;
    WIN32_FIND_DATAW *d = HeapAlloc(GetProcessHeap(), 0, sizeof *d); HANDLE h = FindFirstFileW(w, d);
    if (h == INVALID_HANDLE_VALUE) { i64 r = rt_last_err(); HeapFree(GetProcessHeap(), 0, d); return r; }
    i64 fd = rt_fd(3, h); if (fd >= 0) { rt_f[fd].dir = d; rt_f[fd].first = 1; } return fd;
  }
  DWORD want = (how & 3) == 0 ? GENERIC_READ : (how & 3) == 1 ? GENERIC_WRITE : GENERIC_READ | GENERIC_WRITE;
  if (how & 0x400) want = (want & ~GENERIC_WRITE) | FILE_APPEND_DATA | SYNCHRONIZE | FILE_READ_ATTRIBUTES;
  DWORD make = (how & 0xC0) == 0xC0 ? CREATE_NEW : how & 0x40 ? how & 0x200 ? CREATE_ALWAYS : OPEN_ALWAYS : how & 0x200 ? TRUNCATE_EXISTING : OPEN_EXISTING;
  HANDLE h = CreateFileW(w, want, share, 0, make, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return rt_last_err();
  i64 fd = rt_fd(1, h); if (fd >= 0) rt_f[fd].how = how & 0x400 ? 1 : 0; return fd;
}
static i64 rt_read(rt_file *x, i64 p, i64 n) {
  DWORD got = 0, mode; if (n > 1 << 30) n = 1 << 30;
  if (x->kind == 2) { int r = NET(recv)((SOCKET)x->h, (char *)p, (int)n, 0); return r < 0 ? rt_net_err() : r; }
  if (x == &rt_f[0] && GetConsoleMode(x->h, &mode)) { // a console speaks UTF-16
    static WCHAR w[4096]; DWORD k = n / 3 < 4096 ? (DWORD)(n / 3) : 4096;
    if (!ReadConsoleW(x->h, w, k, &got, 0)) return rt_last_err();
    if (got && w[0] == 26) return 0;
    return WideCharToMultiByte(CP_UTF8, 0, w, got, (char *)p, (int)n, 0, 0);
  }
  if (!ReadFile(x->h, (void *)p, (DWORD)n, &got, 0)) { DWORD e = GetLastError(); return e == ERROR_BROKEN_PIPE || e == ERROR_HANDLE_EOF ? 0 : e == ERROR_NO_DATA && x->how ? -11 : rt_err(e); }
  return got;
}
static i64 rt_write(rt_file *x, i64 p, i64 n) {
  DWORD got = 0; if (n > 1 << 30) n = 1 << 30;
  if (x->kind == 2) { int r = NET(send)((SOCKET)x->h, (char *)p, (int)n, 0); return r < 0 ? rt_net_err() : r; }
  if (x->kind == 5 && x->how) { // a pipe that must not block takes a piece whole or not at all
    for (DWORD k = n < 4096 ? (DWORD)n : 4096; k; k /= 2) { if (!WriteFile(x->h, (void *)p, k, &got, 0)) return rt_last_err(); if (got) return got; }
    Sleep(1); return -11;
  }
  if (!WriteFile(x->h, (void *)p, (DWORD)n, &got, 0)) return rt_last_err();
  return got;
}
static i64 rt_close(i64 fd) {
  rt_file *x = &rt_f[fd]; i32 kind = x->kind; HANDLE h = x->h;
  if (x->dir) { HeapFree(GetProcessHeap(), 0, x->dir); FindClose(h); }
  else if (kind == 2) { NET(closesocket)((SOCKET)h); for (i32 i = 0; i < rt_nset; i++) if (rt_set_[i].fd == fd) { rt_set_[i] = rt_set_[--rt_nset]; break; } }
  else if (kind == 1 || kind == 5) CloseHandle(h);
  __builtin_memset(x, 0, sizeof *x); return 0;
}
static i64 rt_dents(rt_file *x, i64 p, i64 n) {
  i64 at = 0; if (!x->dir) return -20;
  while (at + 1100 < n) {
    if (!x->first && !FindNextFileW(x->h, x->dir)) break;
    x->first = 0; u8 *o = (u8 *)p + at; int k = WideCharToMultiByte(CP_UTF8, 0, x->dir->cFileName, -1, (char *)o + 19, 1024, 0, 0);
    i64 size = (19 + k + 7) & -8; o[16] = size & 255; o[17] = size >> 8; o[18] = 0; at += size;
  }
  return at;
}
static i64 rt_poll(i64 p, i64 n, i64 ms) {
  struct { i32 fd; short want, got; } *q = (void *)p; u64 end = GetTickCount64() + (ms < 0 ? 0 : ms); i64 wait = 0;
  for (;;) {
    i64 hits = 0;
    for (i64 i = 0; i < n; i++) {
      q[i].got = 0; if (q[i].fd < 0) continue;
      rt_file *x = q[i].fd < RT_FILES ? &rt_f[q[i].fd] : 0; DWORD k;
      if (!x || !x->kind) q[i].got = 32;
      else if (x->kind == 5 && q[i].want & 1) { if (!PeekNamedPipe(x->h, 0, 0, 0, &k, 0)) q[i].got = 16; else if (k) q[i].got = 1; }
      else if (x->kind == 2) { WSAPOLLFD f = {(SOCKET)x->h, (SHORT)((q[i].want & 1 ? POLLRDNORM : 0) | (q[i].want & 4 ? POLLWRNORM : 0)), 0}; int r = NET(WSAPoll)(&f, 1, n == 1 && ms > 0 ? (int)ms : 0); if (r) q[i].got = r < 0 ? 8 : f.revents & POLLNVAL ? 32 : f.revents & (POLLERR | POLLHUP) ? 8 | q[i].want : q[i].want; }
      else q[i].got = q[i].want;
      hits += q[i].got != 0;
    }
    if (hits || (ms >= 0 && GetTickCount64() >= end)) return hits;
    Sleep(wait < 5 ? 0 : wait < 20 ? 1 : 5); wait++;
  }
}
static i64 rt_wait_set(i64 b, i64 ms) {
  static WSAPOLLFD *q; static i32 *who, cap; if (cap < rt_cset) { if (q) { VirtualFree(q, 0, MEM_RELEASE); VirtualFree(who, 0, MEM_RELEASE); } cap = rt_cset; q = VirtualAlloc(0, cap * sizeof *q, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); who = VirtualAlloc(0, cap * sizeof *who, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); }
  if (!rt_nset) { Sleep((DWORD)ms); return 0; }
  static b8 turn; i32 pipes, n; again: pipes = n = 0; u64 end = GetTickCount64() + (ms < 0 ? 0 : ms); int r;
  for (i32 i = 0; i < rt_nset; i++) { rt_file *x = &rt_f[rt_set_[i].fd]; pipes += x->kind == 5; if (x->kind == 5 || rt_set_[i].deaf) continue; who[n] = i; q[n].fd = (SOCKET)x->h; q[n].events = (rt_set_[i].what & 1 ? POLLRDNORM : 0) | (rt_set_[i].what & 4 ? POLLWRNORM : 0); q[n++].revents = 0; }
  for (;;) { // what copies of this process say comes through pipes, which cannot be waited for together with sockets: look at them every now and then
    turn = !turn; if (pipes && turn) for (i32 i = 0; i < rt_nset; i++) { DWORD k = 0; rt_file *x = &rt_f[rt_set_[i].fd]; if (x->kind == 5 && (!PeekNamedPipe(x->h, 0, 0, 0, &k, 0) || k)) { *(u32 *)b = 1; __builtin_memcpy((u32 *)b + 1, &rt_set_[i].data, 8); return 1; } }
    r = n ? NET(WSAPoll)(q, n, pipes ? 1 : (int)ms) : (Sleep(pipes || ms < 0 ? 1 : (DWORD)ms), 0); if (r < 0) return rt_net_err(); if (r) break;
    if (!pipes || ms >= 0 && GetTickCount64() >= end) return 0;
  }
  i32 first = 0; while (first < n && who[first] <= rt_last) first++;
  for (i32 k = 0; k < n; k++) { // go around, so that nobody waits behind a busy connection
    i32 j = (first + k) % n, i = who[j]; short g = q[j].revents; if (!g) continue;
    if (!(rt_set_[i].what & 1) && !(g & POLLWRNORM)) { // perhaps the other side only said that it has nothing more to send
      char c; int e = NET(recv)(q[j].fd, &c, 1, MSG_PEEK) < 0 ? NET(WSAGetLastError)() : 0; if (!e || e == WSAEWOULDBLOCK) { rt_set_[i].deaf = 1; continue; }
    }
    rt_last = i; u32 what = (g & (POLLRDNORM | POLLHUP | POLLERR | POLLNVAL) ? 1 : 0) | (g & POLLWRNORM ? 4 : 0); if (!(rt_set_[i].what & 1) && what == 1) what = 4;
    *(u32 *)b = what; __builtin_memcpy((u32 *)b + 1, &rt_set_[i].data, 8); return 1;
  }
  goto again;
}
static i64 rt_quote(WCHAR *o, i64 at, const char *s, b8 first, b8 always) { // the rules by which programs take their command line apart
  static WCHAR w[32768]; int n = MultiByteToWideChar(CP_UTF8, 0, s, -1, w, 32767); if (n <= 0 || at + 2 * n + 8 > 32700) return -1;
  if (!first) o[at++] = ' ';
  b8 q = n == 1 || always; for (int i = 0; i < n - 1; i++) if (w[i] == ' ' || w[i] == '\t' || w[i] == '"' || w[i] == '\n') q = 1;
  if (q) o[at++] = '"';
  int back = 0;
  for (int i = 0; i < n - 1; i++) {
    if (w[i] == '\\') { back++; o[at++] = '\\'; continue; }
    if (w[i] == '"') { while (back-- >= 0) o[at++] = '\\'; }
    back = 0; o[at++] = w[i]; if (at > 32600) return -1;
  }
  if (q) { while (back-- > 0) o[at++] = '\\'; o[at++] = '"'; }
  o[at] = 0; return at;
}
// Is this a script for cmd.exe? The name as the system sees it: dots and spaces at the end do not count.
static b8 rt_script(const WCHAR *w) {
  int n = lstrlenW(w); while (n && (w[n - 1] == '.' || w[n - 1] == ' ')) n--;
  if (n < 4 || w[n - 4] != '.') return 0;
  int a = w[n - 3] | 32, b = w[n - 2] | 32, c = w[n - 1] | 32; return a == 'b' && b == 'a' && c == 't' || a == 'c' && b == 'm' && c == 'd';
}
// It reads its line in a way of its own, in which `&` in an argument starts another program. Everything between quotes is safe from that but a quote, `%` and the end
// of the line, and there is no sure way to write these: such a call is refused. The script by its full path, or cmd.exe would look in the current folder first.
// cmd.exe is started by name and gets all of it between two more quotes: it takes the first and the last one away, and if the system starts it for a script, those are
// the script's own, and what was quoted is not any more. (/e:ON /v:OFF: as it is by default, whatever the registry says; /d: nothing else first)
static i64 rt_script_line(WCHAR *o, const WCHAR *exe, char **a) {
  int n = lstrlenW(exe); i64 at = 0; if (n > 32000) return -1;
  for (int i = 0; i < n; i++) if (exe[i] == '%') return -1;
  for (const char *s = "cmd.exe /e:ON /v:OFF /d /c \"\""; *s; s++) o[at++] = *s;
  for (int i = 0; i < n; i++) o[at++] = exe[i]; o[at++] = '"'; o[at] = 0;
  for (i64 i = 1; a[i]; i++) {
    for (const char *s = a[i]; *s; s++) if (*s == '"' || *s == '%' || *s == '\n' || *s == '\r') return -1;
    if ((at = rt_quote(o, at, a[i], 0, 1)) < 0) return -1;
  }
  o[at++] = '"'; o[at] = 0;
  return at;
}
static i64 rt_start_program(i64 argv, i64 files) {
  static WCHAR cmd[33000], exe[33000], name[33000]; char **a = (char **)argv; i64 at = 0, slot = 0;
  while (slot < 1024 && (rt_child[slot].h || rt_child[slot].code)) slot++;
  if (slot == 1024) return -11;
  if (!a[0]) return -2;
  for (i64 i = 0; a[i]; i++) if ((at = rt_quote(cmd, at, a[i], i == 0, 0)) < 0) return -7;
  b8 found = 0, plain = 1; for (char *s = a[0]; *s; s++) if (*s == '/' || *s == '\\' || *s == ':') plain = 0;
  if (!strcmp(a[0], "/proc/self/exe")) found = GetModuleFileNameW(0, exe, 32000) > 0;
  else if (!plain) {
    if (rt_path((i64)a[0], exe)) { DWORD k = GetFileAttributesW(exe); found = k != INVALID_FILE_ATTRIBUTES && !(k & FILE_ATTRIBUTE_DIRECTORY);
      if (!found) { lstrcatW(exe, L".exe"); found = GetFileAttributesW(exe) != INVALID_FILE_ATTRIBUTES; } }
  } else if (rt_path((i64)a[0], name)) { // only what PATH lists, not the current folder
    static WCHAR dirs[33000]; DWORD k = GetEnvironmentVariableW(L"PATH", dirs, 32000); if (k && k < 32000) found = SearchPathW(dirs, name, L".exe", 32000, exe, 0) > 0;
  }
  if (!found) { rt_child[slot].code = 128; return slot + 1; }
  if (rt_script(exe)) {
    DWORD k = GetFullPathNameW(exe, 32000, name, 0); if (!k || k >= 32000) return -2;
    while (k && (name[k - 1] == '.' || name[k - 1] == ' ')) name[--k] = 0;
    if (rt_script_line(cmd, name, a) < 0) return -22;
    k = GetSystemDirectoryW(exe, 32000); if (!k || k >= 32000) return -2; lstrcatW(exe, L"\\cmd.exe");
  }
  i64 *f = (i64 *)files; HANDLE h[3]; STARTUPINFOEXW si = {0}; PROCESS_INFORMATION pi; si.StartupInfo.cb = sizeof si; si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
  HANDLE list[3]; int nl = 0;
  for (int i = 0; i < 3; i++) { h[i] = 0; if (rt_f[f[i]].kind && DuplicateHandle(GetCurrentProcess(), rt_f[f[i]].h, GetCurrentProcess(), &h[i], 0, TRUE, DUPLICATE_SAME_ACCESS)) list[nl++] = h[i]; else h[i] = 0; }
  si.StartupInfo.hStdInput = h[0]; si.StartupInfo.hStdOutput = h[1]; si.StartupInfo.hStdError = h[2];
  static _Alignas(16) char mem[512]; SIZE_T room = sizeof mem; DWORD flags = 0;
  if (nl && InitializeProcThreadAttributeList((void *)mem, 1, 0, &room) && UpdateProcThreadAttribute((void *)mem, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, list, nl * sizeof *list, 0, 0)) { si.lpAttributeList = (void *)mem; flags = EXTENDED_STARTUPINFO_PRESENT; }
  b8 ok = CreateProcessW(exe, cmd, 0, 0, TRUE, flags, 0, 0, &si.StartupInfo, &pi); DWORD e = GetLastError();
  if (flags) DeleteProcThreadAttributeList((void *)mem);
  for (int i = 0; i < nl; i++) CloseHandle(list[i]);
  if (!ok) { rt_child[slot].code = 128; return e == ERROR_NOT_ENOUGH_MEMORY ? -12 : slot + 1; }
  CloseHandle(pi.hThread); rt_child[slot].h = pi.hProcess; return slot + 1;
}
#define RT_LATE 0xC00000B5u
static i64 rt_wait_program(i64 pid, i64 st) {
  i64 i = pid - 1; DWORD code = 0;
  if (pid < 0) {
    HANDLE h[64]; i32 who[64], n = 0;
    for (i64 k = 0; k < 1024; k++) { if (!rt_child[k].h && rt_child[k].code) { n = 1; who[0] = (i32)k; break; } if (rt_child[k].h && n < 64) { h[n] = rt_child[k].h; who[n++] = (i32)k; } }
    if (!n) return -10;
    i = rt_child[who[0]].h ? who[WaitForMultipleObjects(n, h, FALSE, INFINITE) & 63] : who[0];
  }
  if (i < 0 || i >= 1024) return -10;
  if (rt_child[i].h) { WaitForSingleObject(rt_child[i].h, INFINITE); GetExitCodeProcess(rt_child[i].h, &code); CloseHandle(rt_child[i].h); } else if (rt_child[i].code) code = 127; else return -10;
  rt_child[i].h = 0; rt_child[i].code = 0;
  *(i32 *)st = code == RT_LATE ? 14 : code >= 0xC0000000u ? 11 : (code & 255) << 8; return i + 1; // a crash reads like a segmentation fault
}
// ---- after a trap in a server the program starts again (`__restart` in std/http). A program cannot turn into another one here, so the first process stays, lets go of
// everything and starts a second one, which gets the listening socket. When that one traps, it hands the first what it knows through a pipe and ends.
static HANDLE rt_boss;
static void rt_numbers(char *t, i64 *v, int n) { for (int i = 0; i < n; i++) { char d[24]; int k = 0; u64 x = v[i] < 0 ? -(u64)v[i] : (u64)v[i]; if (v[i] < 0) *t++ = '-'; do d[k++] = '0' + x % 10; while (x /= 10); while (k) *t++ = d[--k]; *t++ = i < n - 1 ? ':' : 0; } }
static void rt_alone(void) { // the other threads stand still: what they work with is about to go
  HANDLE all = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0); THREADENTRY32 t = {.dwSize = sizeof t}; if (all == INVALID_HANDLE_VALUE) return;
  for (BOOL y = Thread32First(all, &t); y; y = Thread32Next(all, &t)) if (t.th32OwnerProcessID == GetCurrentProcessId() && t.th32ThreadID != GetCurrentThreadId()) { HANDLE h = OpenThread(THREAD_SUSPEND_RESUME, FALSE, t.th32ThreadID); if (h) { SuspendThread(h); CloseHandle(h); } }
  CloseHandle(all);
}
// A copy of this process, as `fork` makes it elsewhere: Windows can do it, but offers it only at its lowest level. The copy computes, reads and writes files and speaks
// through pipes. What needs the rest of the system (network, windows, other programs) it leaves to the server: it ends with 153 and the work is done there.
static b8 rt_is_copy; static HANDLE rt_copies;
static void rt_inherit(b8 on) { for (i32 i = 0; i < RT_FILES; i++) if (rt_f[i].kind == 1 || rt_f[i].kind == 5) SetHandleInformation(rt_f[i].h, HANDLE_FLAG_INHERIT, on ? HANDLE_FLAG_INHERIT : 0); }
static i64 rt_copy_program(void) {
  struct { ULONG size; HANDLE process, thread; void *id[2]; u64 more[16]; } i = {0}; i64 slot = 0; i.size = sizeof i;
  LONG (NTAPI *copy)(ULONG, void *, void *, HANDLE, void *) = (void *)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlCloneUserProcess");
  while (slot < 1024 && (rt_child[slot].h || rt_child[slot].code)) slot++;
  if (!copy || slot == 1024 || rt_is_copy) return -11;
  if (!rt_copies) { JOBOBJECT_EXTENDED_LIMIT_INFORMATION lim = {0}; lim.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; rt_copies = CreateJobObjectW(0, 0); SetInformationJobObject(rt_copies, JobObjectExtendedLimitInformation, &lim, sizeof lim); }
  rt_inherit(1); LONG r = copy(2, 0, 0, 0, &i); if (r == 0x129) { rt_is_copy = 1; return 0; }
  rt_inherit(0); if (r) return -11;
  AssignProcessToJobObject(rt_copies, i.process); CloseHandle(i.thread); rt_child[slot].h = i.process; return slot + 1; // they end with the server
}
static struct { HANDLE h; DWORD ms; } rt_limit[1024];
static DWORD WINAPI rt_stop_late(void *x) { i64 k = (i64)x; HANDLE h = rt_limit[k].h; if (WaitForSingleObject(h, rt_limit[k].ms) == WAIT_TIMEOUT) TerminateProcess(h, RT_LATE); CloseHandle(h); __atomic_store_n(&rt_limit[k].h, 0, __ATOMIC_RELEASE); return 0; }
static i64 rt_stop_after(i64 pid, i64 ms) { // the copy cannot look at the clock itself: that needs a thread
  HANDLE h; i64 k = 0; if (pid < 1 || pid > 1024 || !rt_child[pid - 1].h) return -10;
  while (k < 1024 && __atomic_load_n(&rt_limit[k].h, __ATOMIC_ACQUIRE)) k++;
  if (k == 1024 || !DuplicateHandle(GetCurrentProcess(), rt_child[pid - 1].h, GetCurrentProcess(), &h, 0, FALSE, DUPLICATE_SAME_ACCESS)) return -11;
  rt_limit[k].h = h; rt_limit[k].ms = (DWORD)ms; HANDLE t = CreateThread(0, 65536, rt_stop_late, (void *)k, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); if (!t) { CloseHandle(h); rt_limit[k].h = 0; return -11; } CloseHandle(t); return 0;
}
static HANDLE rt_heir(HANDLE h) { HANDLE r = 0; return h && DuplicateHandle(GetCurrentProcess(), h, GetCurrentProcess(), &r, 0, TRUE, DUPLICATE_SAME_ACCESS) ? r : 0; }
static i64 rt_become_new(char **env) {
  static struct { i64 turn, n; char more[65536]; } a; i64 fd = -1, more = -1; char *p = 0;
  for (; *env; env++) if (!strncmp(*env, "FANG_LISTEN=", 12)) p = *env + 12;
  if (!p) return -13;
  strtoll(p, &p, 10); if (*p == ':') fd = strtoll(p + 1, &p, 10); if (*p == ':') a.turn = strtoll(p + 1, &p, 10); if (*p == ':') more = strtoll(p + 1, &p, 10);
  if (fd < 3 || fd >= RT_FILES || rt_f[fd].kind != 2) return -13;
  a.n = 0; if (more >= 3 && more < RT_FILES && rt_f[more].kind == 5) { DWORD k = 0; if (PeekNamedPipe(rt_f[more].h, 0, 0, 0, &k, 0) && k && ReadFile(rt_f[more].h, a.more, sizeof a.more, &k, 0)) a.n = k; }
  DWORD k; if (rt_boss) { WriteFile(rt_boss, &a, (DWORD)(16 + a.n), &k, 0); TerminateProcess(GetCurrentProcess(), 101); Sleep(INFINITE); }
  static WCHAR exe[33000], line[33000], say[200]; if (!GetModuleFileNameW(0, exe, 32000) || lstrlenW(GetCommandLineW()) > 32700) return -13;
  rt_alone();
  for (i64 i = 3; i < RT_FILES; i++) if (rt_f[i].kind && i != fd) rt_close(i);
  MEMORY_BASIC_INFORMATION m; if (VirtualQuery((void *)rt_get(0), &m, sizeof m) && m.Type == MEM_PRIVATE) VirtualFree(m.AllocationBase, 0, MEM_DECOMMIT);
  HANDLE job = CreateJobObjectW(0, 0); JOBOBJECT_EXTENDED_LIMIT_INFORMATION lim = {0}; lim.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK;
  if (job) SetInformationJobObject(job, JobObjectExtendedLimitInformation, &lim, sizeof lim); // if this process is ended, so is the other
  for (i64 quick = 0;;) {
    HANDLE h[5] = {rt_heir(rt_f[0].h), rt_heir(rt_f[1].h), rt_heir(rt_f[2].h), 0, 0}, list[5], hear = 0, give = 0; int nl = 0; SECURITY_ATTRIBUTES all = {sizeof all, 0, TRUE};
    if (!CreatePipe(&hear, &h[3], &all, 1 << 17) || !CreatePipe(&h[4], &give, &all, 1 << 17)) return -12;
    SetHandleInformation(hear, HANDLE_FLAG_INHERIT, 0); SetHandleInformation(give, HANDLE_FLAG_INHERIT, 0);
    for (int i = 0; i < 5; i++) if (h[i]) list[nl++] = h[i];
    i64 v[] = {fd, (i64)h[3], (i64)h[4], a.n, a.turn}; char t[200]; rt_numbers(t, v, 5); for (int i = 0; i < 200; i++) say[i] = t[i]; SetEnvironmentVariableW(L"FANG_KEPT", say);
    static _Alignas(16) char mem[512]; SIZE_T room = sizeof mem; STARTUPINFOEXW si = {0}; PROCESS_INFORMATION pi; si.StartupInfo.cb = sizeof si; si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput = h[0]; si.StartupInfo.hStdOutput = h[1]; si.StartupInfo.hStdError = h[2]; si.lpAttributeList = (void *)mem;
    InitializeProcThreadAttributeList((void *)mem, 1, 0, &room); UpdateProcThreadAttribute((void *)mem, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, list, nl * sizeof *list, 0, 0);
    lstrcpyW(line, GetCommandLineW()); u64 began = GetTickCount64();
    b8 ok = CreateProcessW(exe, line, 0, 0, TRUE, EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED, 0, 0, &si.StartupInfo, &pi);
    for (int i = 0; i < nl; i++) CloseHandle(list[i]);
    WSAPROTOCOL_INFOW way; if (!ok) { CloseHandle(hear); CloseHandle(give); return -12; }
    if (NET(WSADuplicateSocketW)((SOCKET)rt_f[fd].h, pi.dwProcessId, &way)) __builtin_memset(&way, 0, sizeof way);
    WriteFile(give, &way, sizeof way, &k, 0); if (a.n) WriteFile(give, a.more, (DWORD)a.n, &k, 0); CloseHandle(give);
    if (job) AssignProcessToJobObject(job, pi.hProcess); ResumeThread(pi.hThread); CloseHandle(pi.hThread);
    i64 got = 0; while (got < (i64)sizeof a && ReadFile(hear, (char *)&a + got, (DWORD)(sizeof a - got), &k, 0) && k) got += k;
    WaitForSingleObject(pi.hProcess, INFINITE); DWORD code = 101; GetExitCodeProcess(pi.hProcess, &code); CloseHandle(pi.hProcess); CloseHandle(hear);
    if (got < 16) ExitProcess(code); // it came to its own end
    a.n = got - 16; quick = GetTickCount64() - began < 100 ? quick + 1 : 0; if (quick > 20) Sleep(100); // one that always traps at once
  }
}
static i64 rt_net(void);
static char *rt_take_over(void) { // in the new process: what the first one left for it
  static char t[200]; WCHAR w[200]; DWORD n = GetEnvironmentVariableW(L"FANG_KEPT", w, 200); if (!n || n >= 200) return 0; SetEnvironmentVariableW(L"FANG_KEPT", 0);
  char d[200]; for (DWORD i = 0; i <= n; i++) d[i] = (char)w[i]; char *p = d; i64 v[5] = {0}; for (int i = 0; i < 5; i++) { v[i] = strtoll(p, &p, 10); if (*p == ':') p++; }
  WSAPROTOCOL_INFOW way; if (v[0] < 3 || v[0] >= RT_FILES - 1 || !rt_net() || GetFileType((HANDLE)v[1]) != FILE_TYPE_PIPE || GetFileType((HANDLE)v[2]) != FILE_TYPE_PIPE || !ReadFile((HANDLE)v[2], &way, sizeof way, &n, 0) || n != sizeof way) return 0;
  SOCKET x = NET(WSASocketW)(FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, &way, 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT); if (x == INVALID_SOCKET) return 0;
  for (int i = 1; i < 3; i++) SetHandleInformation((HANDLE)v[i], HANDLE_FLAG_INHERIT, 0);
  rt_boss = (HANDLE)v[1]; rt_f[v[0]].kind = 2; rt_f[v[0]].h = (HANDLE)x; i64 more = v[0] + 1; if (v[3]) { rt_f[more].kind = 5; rt_f[more].h = (HANDLE)v[2]; } else { more = -1; CloseHandle((HANDLE)v[2]); }
  i64 o[] = {GetCurrentProcessId(), v[0], v[4], more}; __builtin_memcpy(t, "FANG_LISTEN=", 12); rt_numbers(t + 12, o, 4); return t;
}
static DWORD WINAPI rt_alarm(void *ms) { // ends the program once it has computed that long since the last call
  static u64 mark; static i64 seen; extern i64 rt_alarms;
  for (;;) {
    FILETIME a, b, k, u; GetProcessTimes(GetCurrentProcess(), &a, &b, &k, &u); u64 t = ((u64)u.dwHighDateTime << 32 | u.dwLowDateTime) / 10000;
    i64 now = __atomic_load_n(&rt_alarms, __ATOMIC_ACQUIRE); if (now != seen) { seen = now; mark = t; } else if (t - mark > (u64)ms) TerminateProcess(GetCurrentProcess(), 154);
    Sleep(10);
  }
}
i64 rt_alarms;
static i64 rt_net(void) { static b8 on; WSADATA d; if (!on) { if (NET(WSAStartup)(0x202, &d)) return 0; on = 1; } return 1; }

// ---- a window. Events are put into a queue, four numbers each, see std/window
static i64 rt_q[4 * 512]; static i64 rt_qn; static b8 rt_wclosed;
static void rt_event(i64 k, i64 a, i64 b, i64 c) {
  if (rt_qn && k == 4 && rt_q[rt_qn * 4 - 4] == 4) rt_qn--;
  if (rt_qn < 512) { i64 *q = rt_q + rt_qn++ * 4; q[0] = k; q[1] = a; q[2] = b; q[3] = c; }
}
static i64 rt_events(i64 out, i64 most) {
  i64 n = rt_qn < most ? rt_qn : most; __builtin_memcpy((void *)out, rt_q, n * 32); __builtin_memmove(rt_q, rt_q + n * 4, (rt_qn - n) * 32); rt_qn -= n; return n;
}
#define U(f) LIB("user32.dll", f)
#define G(f) LIB("gdi32.dll", f)
static HWND rt_win; static const u32 *rt_pic; static int rt_pw, rt_ph; static u32 *rt_copy_of; static i64 rt_copy_size; static WCHAR rt_high;
static i64 rt_scale(void) { static UINT (WINAPI *f)(HWND); static b8 looked; if (!looked) { looked = 1; f = (void *)GetProcAddress(LoadLibraryExW(L"user32.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "GetDpiForWindow"); } UINT d = f ? f(rt_win) : 96; return d ? d * 1000 / 96 : 1000; }
static i64 rt_key(WPARAM k) {
  if (k >= 'A' && k <= 'Z') return k + 32;
  if (k >= '0' && k <= '9' || k == ' ') return k;
  if (k >= VK_NUMPAD0 && k <= VK_NUMPAD9) return k - VK_NUMPAD0 + '0';
  if (k >= VK_F1 && k <= VK_F12) return 1021 + k - VK_F1;
  switch (k) {
  case VK_RETURN: return 13; case VK_ESCAPE: return 27; case VK_BACK: return 8; case VK_TAB: return 9; case VK_LEFT: return 1001; case VK_RIGHT: return 1002; case VK_UP: return 1003; case VK_DOWN: return 1004;
  case VK_HOME: return 1005; case VK_END: return 1006; case VK_PRIOR: return 1007; case VK_NEXT: return 1008; case VK_DELETE: return 1009; case VK_SHIFT: return 1010; case VK_CONTROL: return 1011; case VK_MENU: return 1012;
  }
  UINT c = U(MapVirtualKeyW)((UINT)k, MAPVK_VK_TO_CHAR) & 0xFFFF; return c >= 'A' && c <= 'Z' ? c + 32 : c;
}
static b8 rt_held; static POINT rt_mid;
static void rt_draw(HDC d) {
  if (!rt_pic) return; RECT r; U(GetClientRect)(rt_win, &r);
  BITMAPINFO i = {{sizeof(BITMAPINFOHEADER), rt_pw, -rt_ph, 1, 32, BI_RGB}}; G(StretchDIBits)(d, 0, 0, r.right, r.bottom, 0, 0, rt_pw, rt_ph, rt_pic, &i, DIB_RGB_COLORS, SRCCOPY);
}
static LRESULT CALLBACK rt_proc(HWND w, UINT m, WPARAM a, LPARAM b) {
  i64 x = (short)LOWORD(b), y = (short)HIWORD(b);
  switch (m) {
  case WM_CLOSE: rt_wclosed = 1; rt_event(9, 0, 0, 0); return 0;
  case WM_ERASEBKGND: return 1;
  case WM_PAINT: { PAINTSTRUCT p; HDC d = U(BeginPaint)(w, &p); rt_draw(d); U(EndPaint)(w, &p); return 0; }
  case WM_SIZE: if (a != SIZE_MINIMIZED && rt_win) rt_event(8, LOWORD(b), HIWORD(b), rt_scale()); return 0;
  case WM_KEYDOWN: case WM_SYSKEYDOWN: { i64 k = rt_key(a), s = (U(GetKeyState)(VK_SHIFT) < 0) | (U(GetKeyState)(VK_CONTROL) < 0) << 1 | (U(GetKeyState)(VK_MENU) < 0) << 2; if (k) rt_event(1, k, s, 0); if (m == WM_SYSKEYDOWN) break; return 0; }
  case WM_KEYUP: case WM_SYSKEYUP: { i64 k = rt_key(a); if (k) rt_event(2, k, 0, 0); if (m == WM_SYSKEYUP) break; return 0; }
  case WM_CHAR: if (a >= 0xD800 && a < 0xDC00) { rt_high = (WCHAR)a; return 0; } rt_event(3, a >= 0xDC00 && a < 0xE000 ? 0x10000 + ((rt_high & 0x3FF) << 10) + (a & 0x3FF) : a, 0, 0); return 0;
  case WM_MOUSEMOVE: if (!rt_held) { rt_event(4, x, y, 0); return 0; }
    { POINT p; U(GetCursorPos)(&p); i64 dx = p.x - rt_mid.x, dy = p.y - rt_mid.y; if (dx || dy) { rt_event(11, dx * 1000, dy * 1000, 0); U(SetCursorPos)(rt_mid.x, rt_mid.y); } return 0; }
  case WM_LBUTTONDOWN: case WM_RBUTTONDOWN: case WM_MBUTTONDOWN: U(SetCapture)(w); rt_event(5, x, y, m == WM_LBUTTONDOWN ? 1 : m == WM_MBUTTONDOWN ? 2 : 3); return 0;
  case WM_LBUTTONUP: case WM_RBUTTONUP: case WM_MBUTTONUP: if (!(a & (MK_LBUTTON | MK_RBUTTON | MK_MBUTTON))) U(ReleaseCapture)(); rt_event(6, x, y, m == WM_LBUTTONUP ? 1 : m == WM_MBUTTONUP ? 2 : 3); return 0;
  case WM_MOUSEWHEEL: rt_event(7, (i64)(short)HIWORD(a) * 3000 / 120, 0, 0); return 0;
  case WM_SETFOCUS: rt_event(10, 1, 0, 0); return 0;
  case WM_KILLFOCUS: rt_event(10, 0, 0, 0); return 0;
  case 0x02E0: { RECT *r = (RECT *)b; U(SetWindowPos)(w, 0, r->left, r->top, r->right - r->left, r->bottom - r->top, SWP_NOZORDER | SWP_NOACTIVATE); return 0; } // moved to a screen of another density
  }
  return U(DefWindowProcW)(w, m, a, b);
}
static void rt_pump(void) { MSG m; while (U(PeekMessageW)(&m, 0, 0, 0, PM_REMOVE)) { U(TranslateMessage)(&m); U(DispatchMessageW)(&m); } }
static i64 rt_window(i64 title, i64 w, i64 h, i64 *size) {
  if (rt_win) return -16; WCHAR t[512]; if (!MultiByteToWideChar(CP_UTF8, 0, (char *)title, -1, t, 512)) lstrcpyW(t, L"Fang");
  BOOL (WINAPI *aware)(HANDLE) = (void *)GetProcAddress(LoadLibraryExW(L"user32.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "SetProcessDpiAwarenessContext"); if (aware) aware((HANDLE)-4);
  WNDCLASSW c = {0}; c.lpfnWndProc = rt_proc; c.hInstance = GetModuleHandleW(0); c.lpszClassName = L"fang"; c.hCursor = U(LoadCursorW)(0, (LPCWSTR)IDC_ARROW); c.style = CS_HREDRAW | CS_VREDRAW; U(RegisterClassW)(&c);
  RECT r = {0, 0, (LONG)w, (LONG)h}; U(AdjustWindowRect)(&r, WS_OVERLAPPEDWINDOW, 0);
  HWND x = U(CreateWindowExW)(0, L"fang", t, WS_OVERLAPPEDWINDOW, CW_USEDEFAULT, CW_USEDEFAULT, r.right - r.left, r.bottom - r.top, 0, 0, c.hInstance, 0); if (!x) return rt_last_err(); rt_win = x;
  i64 k = rt_scale(); if (k != 1000) U(SetWindowPos)(x, 0, 0, 0, (int)((r.right - r.left) * k / 1000), (int)((r.bottom - r.top) * k / 1000), SWP_NOMOVE | SWP_NOZORDER);
  U(ShowWindow)(x, SW_SHOW); U(SetForegroundWindow)(x); rt_pump(); U(GetClientRect)(x, &r); size[0] = r.right; size[1] = r.bottom; size[2] = k;
  LIB("winmm.dll", timeBeginPeriod)(1); return 0;
}
static void rt_capture(b8 on) {
  if (!rt_win || on == rt_held) return; rt_held = on; if (!on) { U(ClipCursor)(0); U(ShowCursor)(1); return; }
  RECT r; U(GetClientRect)(rt_win, &r); U(MapWindowPoints)(rt_win, 0, (POINT *)&r, 2); rt_mid.x = (r.left + r.right) / 2; rt_mid.y = (r.top + r.bottom) / 2; U(ClipCursor)(&r); U(ShowCursor)(0); U(SetCursorPos)(rt_mid.x, rt_mid.y);
}
static void rt_show(i64 p, i64 w, i64 h) {
  if (!rt_win) return; if (rt_copy_size < w * h) { if (rt_copy_of) HeapFree(GetProcessHeap(), 0, rt_copy_of); rt_copy_size = w * h; rt_copy_of = HeapAlloc(GetProcessHeap(), 0, w * h * 4); }
  if (!rt_copy_of) { rt_copy_size = 0; return; } __builtin_memcpy(rt_copy_of, (void *)p, w * h * 4); rt_pic = rt_copy_of; rt_pw = (int)w; rt_ph = (int)h; // kept, for when the system asks for it
  HDC d = U(GetDC)(rt_win); rt_draw(d); U(ReleaseDC)(rt_win, d);
}
static void rt_give_text(i64 p, i64 n) {
  int w = n ? MultiByteToWideChar(CP_UTF8, 0, (char *)p, (int)n, 0, 0) : 0; HGLOBAL g = GlobalAlloc(GMEM_MOVEABLE, ((u64)w + 1) * 2); if (!g) return;
  WCHAR *t = GlobalLock(g); if (n) MultiByteToWideChar(CP_UTF8, 0, (char *)p, (int)n, t, w); t[w] = 0; GlobalUnlock(g);
  if (!U(OpenClipboard)(rt_win)) { GlobalFree(g); return; } U(EmptyClipboard)(); if (!U(SetClipboardData)(CF_UNICODETEXT, g)) GlobalFree(g); U(CloseClipboard)();
}
static i64 rt_paste(i64 out, i64 most) {
  if (!U(OpenClipboard)(rt_win)) return 0; HGLOBAL g = U(GetClipboardData)(CF_UNICODETEXT); WCHAR *t = g ? GlobalLock(g) : 0; int n = 0;
  if (t) { int w = 0; while (w < 1 << 28 && t[w]) w++; if (w) n = most ? WideCharToMultiByte(CP_UTF8, 0, t, w, (char *)out, (int)most, 0, 0) : WideCharToMultiByte(CP_UTF8, 0, t, w, 0, 0, 0, 0); GlobalUnlock(g); }
  U(CloseClipboard)(); return n;
}
static i64 rt_happened(i64 out, i64 most, i64 ms) {
  rt_pump(); if (!rt_qn && ms > 0) { U(MsgWaitForMultipleObjectsEx)(0, 0, (DWORD)ms, QS_ALLINPUT, MWMO_INPUTAVAILABLE); rt_pump(); } return rt_events(out, most);
}
#undef U
#undef G
// Would Windows itself trust these certificates (each with its length before it) for a server of this name? 0, or its error number.
#define CRYPT(f) LIB("crypt32.dll", f)
static i64 rt_trusted(u8 *p, i64 n, char *name) {
  HCERTSTORE all = CRYPT(CertOpenStore)(CERT_STORE_PROV_MEMORY, 0, 0, 0, 0); PCCERT_CONTEXT first = 0; PCCERT_CHAIN_CONTEXT way = 0; i64 r = -1;
  for (i64 at = 0; at + 4 <= n;) { u32 k; __builtin_memcpy(&k, p + at, 4); at += 4; CRYPT(CertAddEncodedCertificateToStore)(all, X509_ASN_ENCODING, p + at, k, CERT_STORE_ADD_ALWAYS, first ? 0 : &first); at += k; }
  WCHAR host[300]; b8 fits = MultiByteToWideChar(CP_UTF8, 0, name, -1, host, 300) != 0;
  char *use = "1.3.6.1.5.5.7.3.1"; CERT_CHAIN_PARA want = {0}; want.cbSize = sizeof want; want.RequestedUsage.dwType = USAGE_MATCH_TYPE_AND; want.RequestedUsage.Usage.cUsageIdentifier = 1; want.RequestedUsage.Usage.rgpszUsageIdentifier = &use;
  if (first && fits && CRYPT(CertGetCertificateChain)(0, first, 0, all, &want, 0, 0, &way)) {
    SSL_EXTRA_CERT_CHAIN_POLICY_PARA ssl = {0}; ssl.cbSize = sizeof ssl; ssl.dwAuthType = AUTHTYPE_SERVER; ssl.pwszServerName = host;
    CERT_CHAIN_POLICY_PARA how = {0}; how.cbSize = sizeof how; how.pvExtraPolicyPara = &ssl; CERT_CHAIN_POLICY_STATUS s = {0}; s.cbSize = sizeof s;
    if (CRYPT(CertVerifyCertificateChainPolicy)(CERT_CHAIN_POLICY_SSL, way, &how, &s)) r = s.dwError;
    CRYPT(CertFreeCertificateChain)(way);
  }
  if (first) CRYPT(CertFreeCertificateContext)(first);
  CRYPT(CertCloseStore)(all, 0); return r;
}
static i64 rt_syscall(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
  RT_GUEST(n, a, b, c);
  static WCHAR w[33000], v[33000]; HANDLE h; LARGE_INTEGER at, to; DWORD k;
  rt_file *x = a >= 0 && a < RT_FILES ? &rt_f[a] : &rt_f[RT_FILES - 1];
#define NEED(t) if (!x->kind) return -9
  if (rt_is_copy && (n == 1002 || n == 293 || n == 41 || n == 1040 || n == 1041 || x->kind == 2 && n < 60 && n != 3)) TerminateProcess(GetCurrentProcess(), 153);
  switch (n) {
  case 0: NEED(); return rt_read(x, b, c);
  case 1: NEED(); return rt_write(x, b, c);
  case 2: return rt_open(a, b);
  case 3: NEED(); return rt_close(a);
  case 4: if (!rt_path(a, w)) return -2;
    h = CreateFileW(w, FILE_READ_ATTRIBUTES, 7, 0, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, 0); if (h == INVALID_HANDLE_VALUE) return rt_last_err();
    { i64 r = rt_stat(h, b); CloseHandle(h); return r; }
  case 5: NEED(); return rt_stat(x->h, b);
  case 7: return rt_poll(a, b, c);
  case 8: NEED(); at.QuadPart = b; return SetFilePointerEx(x->h, at, &to, (DWORD)c) ? to.QuadPart : rt_last_err();
  case 9: { // private memory; a file is read into it
    if (e < 0) { void *p = VirtualAlloc(0, b, d & 0x4000 ? MEM_RESERVE : MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE); return p ? (i64)p : -12; }
    x = &rt_f[e]; if (b <= 0) return -22;
    u8 *p = VirtualAlloc(0, b, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE); if (!p) return -12;
    for (i64 got = 0; got < b;) { OVERLAPPED o = {0}; o.Offset = (DWORD)got; o.OffsetHigh = (DWORD)(got >> 32); k = 0;
      if (!ReadFile(x->h, p + got, b - got > 1 << 30 ? 1 << 30 : (DWORD)(b - got), &k, &o) || !k) { VirtualFree(p, 0, MEM_RELEASE); return -5; } got += k; }
    return (i64)p; }
  case 11: return VirtualFree((void *)a, 0, MEM_RELEASE) ? 0 : -22;
  case 18: { NEED(); OVERLAPPED o = {0}; o.Offset = (DWORD)d; o.OffsetHigh = (DWORD)(d >> 32); return WriteFile(x->h, (void *)b, (DWORD)c, &k, &o) ? k : rt_last_err(); }
  case 35: { i64 *t = (i64 *)a; Sleep((DWORD)(t[0] * 1000 + (t[1] + 999999) / 1000000)); return 0; }
  case 38: { static b8 on; if (rt_is_copy) return 0; __atomic_fetch_add(&rt_alarms, 1, __ATOMIC_ACQ_REL); i64 *t = (i64 *)b; if (!on) { on = 1; CloseHandle(CreateThread(0, 65536, rt_alarm, (void *)(t[2] * 1000 + t[3] / 1000), 0, 0)); } return 0; }
  case 39: return GetCurrentProcessId();
  case 41: { if (!rt_net()) return -5; SOCKET s = NET(WSASocketW)(a == 10 ? AF_INET6 : AF_INET, SOCK_STREAM, 0, 0, 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT); if (s == INVALID_SOCKET) return rt_net_err(); u_long y = 1; NET(ioctlsocket)(s, FIONBIO, &y); return rt_fd(2, (HANDLE)s); }
  case 42: { NEED(); struct sockaddr_storage s; int z = rt_to_sa(b, &s); return NET(connect)((SOCKET)x->h, (void *)&s, z) ? rt_net_err() : 0; }
  case 55: { NEED(); int v = 0, z = sizeof v; if (NET(getsockopt)((SOCKET)x->h, SOL_SOCKET, SO_ERROR, (char *)&v, &z)) return rt_net_err(); *(i32 *)d = v ? (i32)-(rt_err(v) ? rt_err(v) : -5) : 0; return 0; }
  case 1041: return rt_trusted((u8 *)a, b, (char *)c);
  case 1040: { if (!rt_net()) return -5; struct addrinfo q = {0}, *r; q.ai_family = AF_UNSPEC; q.ai_socktype = SOCK_STREAM; if (NET(getaddrinfo)((char *)a, 0, &q, &r)) return -2; i64 n = rt_addresses(r, (i64 *)b, c); NET(freeaddrinfo)(r); return n; }
  case 44: { NEED(); int r = NET(send)((SOCKET)x->h, (char *)b, c > 1 << 30 ? 1 << 30 : (int)c, 0); return r < 0 ? rt_net_err() : r; }
  case 48: NEED(); return NET(shutdown)((SOCKET)x->h, (int)b) ? rt_net_err() : 0;
  case 49: { NEED(); struct sockaddr_storage s; int z = rt_to_sa(b, &s); return NET(bind)((SOCKET)x->h, (void *)&s, z) ? rt_net_err() : 0; }
  // so many may wait while the server starts again (SOMAXCONN_HINT: a negative number; with SOMAXCONN Windows takes a few hundred and turns others away)
  case 50: NEED(); return NET(listen)((SOCKET)x->h, -4096) ? rt_net_err() : 0;
  case 51: { NEED(); struct sockaddr_storage s; int z = sizeof s; if (NET(getsockname)((SOCKET)x->h, (void *)&s, &z)) return rt_net_err(); rt_from_sa(&s, b); return 0; }
  case 52: { NEED(); struct sockaddr_storage s; int z = sizeof s; if (NET(getpeername)((SOCKET)x->h, (void *)&s, &z)) return rt_net_err(); rt_from_sa(&s, b); return 0; }
  case 54: { NEED(); if (b == 41) { int no = 0; return NET(setsockopt)((SOCKET)x->h, IPPROTO_IPV6, IPV6_V6ONLY, (char *)&no, 4) ? rt_net_err() : 0; } int y = 1; // an address in use must stay refused, which SO_REUSEADDR would change here
    return (b == 1 ? NET(setsockopt)((SOCKET)x->h, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, (char *)&y, 4) : NET(setsockopt)((SOCKET)x->h, IPPROTO_TCP, TCP_NODELAY, (char *)&y, 4)) ? rt_net_err() : 0; }
  case 57: return rt_copy_program();
  case 59: return rt_become_new((char **)c);
  case 62: return a > 0 && a <= 1024 && rt_child[a - 1].h && TerminateProcess(rt_child[a - 1].h, 137) ? 0 : -3;
  case 1042: return rt_stop_after(a, b);
  case 1043: { // how far the clocks here are ahead of UTC at this second
    u64 q = (u64)(a + 11644473600ll) * 10000000; FILETIME u = {(DWORD)q, (DWORD)(q >> 32)}, l; SYSTEMTIME x, y;
    if (a < -11644473600ll || !FileTimeToSystemTime(&u, &x) || !SystemTimeToTzSpecificLocalTime(0, &x, &y) || !SystemTimeToFileTime(&y, &l)) return 0;
    return (i64)(((u64)l.dwHighDateTime << 32 | l.dwLowDateTime) / 10000000 - 11644473600ll) - a; }
  case 61: return rt_wait_program(a, b);
  case 72: NEED(); if (x->kind == 2 && b <= 2) { if (b == 1) return x->how; x->how = (i32)c; return 0; } if (b == 4 && x->kind == 5) { DWORD m = PIPE_NOWAIT; SetNamedPipeHandleState(x->h, &m, 0, 0); x->how = 1; } return 0;
  case 73: { NEED(); OVERLAPPED o = {0}; o.OffsetHigh = 0x40000000; return LockFileEx(x->h, LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY, 0, 1, 0, &o) ? 0 : -11; } // a byte far behind the end: these locks also stop readers
  case 74: case 75: NEED(); return x->kind == 3 ? 0 : FlushFileBuffers(x->h) ? 0 : rt_last_err();
  case 77: { NEED(); at.QuadPart = 0; SetFilePointerEx(x->h, at, &to, FILE_CURRENT); at.QuadPart = b; b8 ok = SetFilePointerEx(x->h, at, 0, FILE_BEGIN) && SetEndOfFile(x->h); i64 r = ok ? 0 : rt_last_err(); SetFilePointerEx(x->h, to, 0, FILE_BEGIN); return r; }
  case 82: { if (!rt_path(a, w) || !rt_path(b, v)) return -2;
    h = CreateFileW(w, DELETE | SYNCHRONIZE, 7, 0, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, 0); if (h == INVALID_HANDLE_VALUE) return rt_last_err();
    static WCHAR full[33000]; DWORD len = GetFullPathNameW(v, 32000, full, 0); static _Alignas(8) char room[70000]; FILE_RENAME_INFO *q = (void *)room; // also over a file that is open, as elsewhere
    __builtin_memset(q, 0, sizeof *q); *(DWORD *)q = 3; q->FileNameLength = len * 2; __builtin_memcpy(q->FileName, full, len * 2 + 2);
    b8 ok = len && SetFileInformationByHandle(h, 22, q, sizeof *q + len * 2 + 2); CloseHandle(h);
    if (ok) return 0;
    if (MoveFileExW(w, v, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) return 0;
    // older systems and some disks: let go of the old file while it is replaced, if it is this program that has it open
    i64 r = rt_last_err(); i32 own = -1; BY_HANDLE_FILE_INFORMATION p, q2; h = CreateFileW(v, FILE_READ_ATTRIBUTES, 7, 0, OPEN_EXISTING, 0, 0); if (h == INVALID_HANDLE_VALUE) return r;
    b8 known = GetFileInformationByHandle(h, &p); CloseHandle(h);
    for (i32 i = 3; known && i < 4096 && own < 0; i++) if (rt_f[i].kind == 1 && GetFileInformationByHandle(rt_f[i].h, &q2) && q2.dwVolumeSerialNumber == p.dwVolumeSerialNumber && q2.nFileIndexHigh == p.nFileIndexHigh && q2.nFileIndexLow == p.nFileIndexLow) own = i;
    if (own < 0) return r;
    at.QuadPart = 0; SetFilePointerEx(rt_f[own].h, at, &to, FILE_CURRENT); CloseHandle(rt_f[own].h);
    ok = MoveFileExW(w, v, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH); r = ok ? 0 : rt_last_err();
    rt_f[own].h = CreateFileW(ok ? L"NUL" : v, GENERIC_READ | GENERIC_WRITE, 7, 0, OPEN_EXISTING, 0, 0);
    if (!ok) { SetFilePointerEx(rt_f[own].h, to, 0, FILE_BEGIN); rt_syscall(73, own, 6, 0, 0, 0, 0); }
    return r; }
  case 79: { k = GetCurrentDirectoryW(32000, w); int m = k && k < 32000 ? WideCharToMultiByte(CP_UTF8, 0, w, -1, (char *)a, (int)b, 0, 0) : 0; for (int i = 0; i < m; i++) if (((char *)a)[i] == '\\') ((char *)a)[i] = '/'; return m ? m : -34; }
  case 83: return rt_path(a, w) && CreateDirectoryW(w, 0) ? 0 : rt_last_err();
  case 84: return rt_path(a, w) && RemoveDirectoryW(w) ? 0 : rt_last_err();
  case 87: return rt_path(a, w) && DeleteFileW(w) ? 0 : rt_last_err();
  case 89: { // is it a link (also of the kind that only leads to folders)? Not where to: nobody asks that here
    WIN32_FIND_DATAW q; if (!rt_path(a, w)) return -2;
    h = FindFirstFileW(w, &q); if (h == INVALID_HANDLE_VALUE) return rt_last_err(); FindClose(h);
    return q.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT && (q.dwReserved0 == IO_REPARSE_TAG_SYMLINK || q.dwReserved0 == IO_REPARSE_TAG_MOUNT_POINT) ? 1 : -22; }
  case 91: case 13: case 28: return 0;
  case 204: { SYSTEM_INFO s; GetSystemInfo(&s); DWORD_PTR mine, all; u64 m = s.dwActiveProcessorMask; if (GetProcessAffinityMask(GetCurrentProcess(), &mine, &all) && mine) m = mine; *(u64 *)c = m; return 8; }
  case 217: NEED(); return rt_dents(x, b, c);
  case 228: { i64 *t = (i64 *)b;
    if (a == 1) { static i64 hz; LARGE_INTEGER q; if (!hz) { QueryPerformanceFrequency(&q); hz = q.QuadPart; } QueryPerformanceCounter(&q); t[0] = q.QuadPart / hz; t[1] = q.QuadPart % hz * 1000000000 / hz; return 0; }
    FILETIME u; GetSystemTimePreciseAsFileTime(&u); u64 q = (u64)u.dwHighDateTime << 32 | u.dwLowDateTime; t[0] = (i64)(q / 10000000) - 11644473600ll; t[1] = q % 10000000 * 100; return 0; }
  case 231:
#ifdef FANG_C
    fflush(0);
#endif
    TerminateProcess(GetCurrentProcess(), (UINT)a); for (;;) Sleep(INFINITE); // at once: other threads may be busy
  case 232: return rt_wait_set(b, d);
  case 233: { i32 i = 0; while (i < rt_nset && rt_set_[i].fd != c) i++;
    if (b == 2) { if (i < rt_nset) rt_set_[i] = rt_set_[--rt_nset]; return 0; }
    if (i == rt_nset) { if (rt_nset == rt_cset) { i32 z = rt_cset ? rt_cset * 2 : 256; void *p = VirtualAlloc(0, z * sizeof *rt_set_, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); if (!p) return -12; if (rt_nset) __builtin_memcpy(p, rt_set_, rt_nset * sizeof *rt_set_); if (rt_set_) VirtualFree(rt_set_, 0, MEM_RELEASE); rt_set_ = p; rt_cset = z; } rt_nset++; }
    rt_set_[i].fd = (i32)c; rt_set_[i].what = *(u32 *)d; rt_set_[i].deaf = 0; __builtin_memcpy(&rt_set_[i].data, (u32 *)d + 1, 8); return 0; }
  case 288: { NEED(); SOCKET s = NET(accept)((SOCKET)x->h, 0, 0); if (s == INVALID_SOCKET) return rt_net_err(); u_long y = 1; NET(ioctlsocket)(s, FIONBIO, &y); SetHandleInformation((HANDLE)s, HANDLE_FLAG_INHERIT, 0); return rt_fd(2, (HANDLE)s); }
  case 291: return rt_fd(4, 0);
  case 293: { HANDLE r, s; if (!CreatePipe(&r, &s, 0, 1 << 20)) return rt_last_err(); i32 *o = (i32 *)a; o[0] = (i32)rt_fd(5, r); o[1] = (i32)rt_fd(5, s); return o[0] < 0 || o[1] < 0 ? -24 : 0; }
  case 318: return LIB("advapi32.dll", SystemFunction036)((void *)a, (ULONG)b) ? b : -5;
  case 1000: return RT_HOST;
  case 16: { DWORD m; return GetConsoleMode(rt_f[1].h, &m) ? 0 : -25; }
  case 1002: return rt_start_program(a, b);
  case 1008: { char *e = strchr((char *)a, '='); int k = MultiByteToWideChar(CP_UTF8, 0, (char *)a, -1, 0, 0); WCHAR *v = HeapAlloc(GetProcessHeap(), 0, 2 * k); // NAME=value, for programs started from here
    if (!e || !v) return -12; MultiByteToWideChar(CP_UTF8, 0, (char *)a, -1, v, k); WCHAR *q = v; while (*q != '=') q++; *q = 0; SetEnvironmentVariableW(v, b ? 0 : q + 1); HeapFree(GetProcessHeap(), 0, v); return 0; }
  case 1004: { // commit in steps: 1 MB, or an eighth of what is in use
    rt_thread *t = rt_me; i64 have = t->slot[1], more = (have - t->slot[6]) / 8; if (more < 1 << 20) more = 1 << 20;
    i64 top = t->slot[8]; if (a > top) { VirtualAlloc((void *)have, 65536, MEM_COMMIT, PAGE_READWRITE); return -12; }
    i64 end = a + more; if (end > top) end = top;
    end = (end + 65535) & -65536; if (!VirtualAlloc((void *)have, end - have + 65536, MEM_COMMIT, PAGE_READWRITE)) { end = (a + 65535) & -65536; if (!VirtualAlloc((void *)have, end - have + 65536, MEM_COMMIT, PAGE_READWRITE)) return -12; }
    t->slot[1] = end; return 0; }
  case 1010: return rt_window(a, b, c, (i64 *)d);
  case 1011: rt_show(a, b, c); return 0;
  case 1012: return rt_happened(a, b, c);
  case 1013: rt_capture(a != 0); return 0;
  case 1014: rt_give_text(a, b); return 0;
  case 1015: return rt_paste(a, b);
  case 1005: rt_me->slot[8] = rt_me->slot[0] + a; return 0;
  case 1006: { if (!rt_path(a, w)) return -2; for (WCHAR *s = w; *s; s++) if (*s == '\\' || *s == ':') *s = '_';
    h = CreateFileMappingW(INVALID_HANDLE_VALUE, 0, PAGE_READWRITE, 0, (DWORD)b, w); void *p = h ? MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, b) : 0; return p ? (i64)p : -12; }
  }
  return -38;
}
#else
// ---------------------------------------------------------------- macOS, FreeBSD, WebAssembly: over the C library
static i64 rt_no(void) {
  switch (errno) {
  case EINTR: return -4; case EAGAIN: return -11; case EPIPE: return -32; case EBADF: return -9; case ENOSPC: return -28; case EACCES: return -13; case EPERM: return -1;
  case EDQUOT: return -122; case EADDRINUSE: return -98; case ECONNABORTED: return -103; case ECONNRESET: return -104; case EEXIST: return -17; case ENOENT: return -2; case ENOTEMPTY: return -39;
  case ECONNREFUSED: return -111; case ETIMEDOUT: return -110; case ENETUNREACH: return -101; case EHOSTUNREACH: return -113; case EINPROGRESS: return -115;
  case EMFILE: return -24; case ENFILE: return -23; case ENOMEM: return -12; case ENOTDIR: return -20; case EXDEV: return -18; case EFBIG: return -27; case EROFS: return -30;
  }
  return -5;
}
#define RT_R(x) ({ i64 r_ = (i64)(x); r_ < 0 ? rt_no() : r_; })
static void rt_stat(struct stat *s, i64 b) {
  RT_BOOK(w); __builtin_memset(w, 0, 144);
  w[0] = s->st_dev; w[1] = s->st_ino; w[2] = s->st_nlink; w[3] = s->st_mode & 0xFFFF; w[6] = s->st_size;
#ifdef __APPLE__
  w[11] = s->st_mtimespec.tv_sec; w[12] = s->st_mtimespec.tv_nsec;
#else
  w[11] = s->st_mtim.tv_sec; w[12] = s->st_mtim.tv_nsec;
#endif
#ifdef __wasi__
  if (!(w[3] & 0777)) w[3] |= 0600; // no permissions there
#endif
}
static i64 rt_dents(i64 fd, i64 p, i64 n) {
  static DIR *d; static i64 of = -1; i64 at = 0;
  if (of != fd) { if (d) closedir(d); d = 0; of = -1; 
#ifdef __wasi__
  int c = (int)fd; // closed together with the folder
#else
  int c = dup((int)fd);
#endif
   if (c < 0 || !(d = fdopendir(c))) { if (c >= 0) close(c); return rt_no(); } of = fd; }
  while (at + 1100 < n) {
    struct dirent *e = readdir(d); if (!e) { if (!at) { closedir(d); d = 0; of = -1; } return at; }
    u8 *o = (u8 *)p + at; i64 k = strlen(e->d_name) + 1; if (k > 1024) continue;
    i64 size = (19 + k + 7) & -8; __builtin_memcpy(o + 19, e->d_name, k); o[16] = size & 255; o[17] = size >> 8; o[18] = 0; at += size;
  }
  return at;
}
static int rt_how(i64 f) {
  int o = (f & 3) == 0 ? O_RDONLY : (f & 3) == 1 ? O_WRONLY : O_RDWR;
  if (f & 0x40) o |= O_CREAT; if (f & 0x80) o |= O_EXCL; if (f & 0x200) o |= O_TRUNC; if (f & 0x400) o |= O_APPEND; if (f & 0x800) o |= O_NONBLOCK; if (f & 0x10000) o |= O_DIRECTORY; if (f & 0x80000) o |= O_CLOEXEC;
#ifdef O_NOFOLLOW
  if (f & 0x20000) o |= O_NOFOLLOW;
#endif
  return o;
}
#ifdef __wasi__
// Memory never goes back there: blocks are kept by size and used again.
static i64 rt_spare[40];
static i64 rt_pages(i64 n) { u64 at = __builtin_wasm_memory_grow(0, (u64)(n + 65535) >> 16); return at == (u32)-1 || at == (u64)-1 ? -12 : (i64)(at << 16); }
static i64 rt_class(i64 n) { i64 c = 12; while (1ll << c < n) c++; return c; }
static i64 rt_take(i64 n) {
  if (n <= 0 || n > 1ll << 31) return -12;
  i64 c = rt_class(n), p = rt_spare[c]; if (p) { rt_spare[c] = *(i64 *)p; memset((void *)p, 0, 1ll << c); return p; }
  if (c >= 16) return rt_pages(1ll << c);
  static i64 at, end; if (at + (1ll << c) > end) { if ((at = rt_pages(1 << 20)) < 0) { at = end = 0; return -12; } end = at + (1 << 20); }
  p = at; at += 1ll << c; return p;
}
static i64 rt_give(i64 p, i64 n) { i64 c = rt_class(n); *(i64 *)p = rt_spare[c]; rt_spare[c] = p; return 0; }
#else
static i64 rt_take(i64 n) { void *p = mmap(0, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); return p == MAP_FAILED ? -12 : (i64)p; }
static i64 rt_give(i64 p, i64 n) { return RT_R(munmap((void *)p, n)); }
#endif

// ---- a window. Events are put into a queue, four numbers each, see std/window
#ifdef __APPLE__
static i64 rt_q[4 * 512]; static i64 rt_qn; static b8 rt_wclosed;
static void rt_event(i64 k, i64 a, i64 b, i64 c) {
  if (rt_qn && k == 4 && rt_q[rt_qn * 4 - 4] == 4) rt_qn--;
  if (rt_qn < 512) { i64 *q = rt_q + rt_qn++ * 4; q[0] = k; q[1] = a; q[2] = b; q[3] = c; }
}
static i64 rt_events(i64 out, i64 most) {
  i64 n = rt_qn < most ? rt_qn : most; __builtin_memcpy((void *)out, rt_q, n * 32); __builtin_memmove(rt_q, rt_q + n * 4, (rt_qn - n) * 32); rt_qn -= n; return n;
}
#endif
#ifdef __APPLE__
// Cocoa, through the Objective-C runtime and loaded at run time, so that no SDK is needed to build
#include <dlfcn.h>
typedef void *id_; typedef struct { double x, y; } rt_pt; typedef struct { double x, y, w, h; } rt_box;
static id_ (*rt_class)(const char *); static id_ (*rt_sel)(const char *); static void *rt_msg, *rt_msg_box; static id_ rt_app, rt_win, rt_view, rt_mode; static i64 rt_ww, rt_wh, rt_wk;
static id_ (*rt_cgspace)(void), (*rt_cgdata)(void *, const void *, size_t, void *), (*rt_cgimage)(size_t, size_t, size_t, size_t, size_t, id_, u32, id_, const double *, b8, int); static void (*rt_cgfree)(id_), (*rt_cgfreedata)(id_);
#define SEND(r, o, s) ((r (*)(id_, id_))rt_msg)((id_)(o), rt_sel(s))
#define SEND1(r, o, s, t, a) ((r (*)(id_, id_, t))rt_msg)((id_)(o), rt_sel(s), a)
static rt_box rt_getbox(id_ o, const char *s) {
#ifdef __aarch64__
  return ((rt_box (*)(id_, id_))rt_msg)(o, rt_sel(s));
#else
  rt_box b; ((void (*)(rt_box *, id_, id_))rt_msg_box)(&b, o, rt_sel(s)); return b;
#endif
}
static id_ rt_nsstr(const char *s) { return SEND1(id_, rt_class("NSString"), "stringWithUTF8String:", const char *, s); }
static b8 rt_held; static void rt_capture(b8 on);
static void rt_let_go(void) { if (rt_held) { rt_capture(0); rt_event(12, 0, 0, 0); } } // a closed window gives the mouse back
static b8 rt_should_close(id_ self, id_ cmd, id_ sender) { rt_let_go(); rt_wclosed = 1; rt_event(9, 0, 0, 0); return 0; }
static void rt_no_beep(id_ self, id_ cmd, id_ e) {}
static b8 rt_yes(id_ self, id_ cmd) { return 1; }
static void rt_focus(id_ self, id_ cmd, id_ n) { rt_event(10, 1, 0, 0); }
static void rt_unfocus(id_ self, id_ cmd, id_ n) { rt_event(10, 0, 0, 0); }
static u32 rt_quit(id_ self, id_ cmd, id_ app) { rt_let_go(); rt_wclosed = 1; rt_event(9, 0, 0, 0); return 0; }
static void rt_measure(b8 tell) {
  rt_box b = rt_getbox(rt_view, "bounds"); double k = SEND(double, rt_win, "backingScaleFactor"); if (k < 1) k = 1;
  i64 w = (i64)(b.w * k + .5), h = (i64)(b.h * k + .5), s = (i64)(k * 1000); if (w == rt_ww && h == rt_wh && s == rt_wk) return;
  rt_ww = w; rt_wh = h; rt_wk = s; SEND1(void, SEND(id_, rt_view, "layer"), "setContentsScale:", double, k); if (tell) rt_event(8, w, h, s);
}
static i64 rt_window(i64 title, i64 w, i64 h, i64 *size) {
  if (rt_win) return -16;
  void *o = dlopen("/usr/lib/libobjc.A.dylib", RTLD_LAZY), *g = dlopen("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics", RTLD_LAZY);
  if (!o || !g || !dlopen("/System/Library/Frameworks/AppKit.framework/AppKit", RTLD_LAZY) || !dlopen("/System/Library/Frameworks/QuartzCore.framework/QuartzCore", RTLD_LAZY)) return -2;
  rt_class = dlsym(o, "objc_getClass"); rt_sel = dlsym(o, "sel_registerName"); rt_msg = dlsym(o, "objc_msgSend"); rt_msg_box = dlsym(o, "objc_msgSend_stret");
  id_ (*make)(id_, const char *, size_t) = dlsym(o, "objc_allocateClassPair"); void (*ready)(id_) = dlsym(o, "objc_registerClassPair"); b8 (*method)(id_, id_, void *, const char *) = dlsym(o, "class_addMethod");
  rt_cgspace = dlsym(g, "CGColorSpaceCreateDeviceRGB"); rt_cgdata = dlsym(g, "CGDataProviderCreateWithData"); rt_cgimage = dlsym(g, "CGImageCreate"); rt_cgfree = dlsym(g, "CGImageRelease"); rt_cgfreedata = dlsym(g, "CGDataProviderRelease");
  if (!rt_class || !rt_sel || !rt_msg || !make || !ready || !method || !rt_cgspace || !rt_cgdata || !rt_cgimage || !rt_cgfree || !rt_cgfreedata) return -2;
  id_ pool = SEND(id_, SEND(id_, rt_class("NSAutoreleasePool"), "alloc"), "init");
  rt_app = SEND(id_, rt_class("NSApplication"), "sharedApplication"); if (!rt_app) return -2;
  SEND1(b8, rt_app, "setActivationPolicy:", long, 0);
  id_ d = make(rt_class("NSObject"), "FangDelegate", 0); method(d, rt_sel("windowShouldClose:"), rt_should_close, "c@:@"); method(d, rt_sel("windowDidBecomeKey:"), rt_focus, "v@:@"); method(d, rt_sel("windowDidResignKey:"), rt_unfocus, "v@:@");
  method(d, rt_sel("applicationShouldTerminate:"), rt_quit, "Q@:@"); ready(d); id_ boss = SEND(id_, SEND(id_, d, "alloc"), "init");
  id_ v = make(rt_class("NSView"), "FangView", 0); method(v, rt_sel("keyDown:"), rt_no_beep, "v@:@"); method(v, rt_sel("acceptsFirstResponder"), rt_yes, "c@:"); ready(v);
  SEND1(void, rt_app, "setDelegate:", id_, boss);
  // the menu every Mac program has, with Quit
  id_ bar = SEND(id_, SEND(id_, rt_class("NSMenu"), "alloc"), "init"), item = SEND(id_, SEND(id_, rt_class("NSMenuItem"), "alloc"), "init"), menu = SEND(id_, SEND(id_, rt_class("NSMenu"), "alloc"), "init");
  SEND1(void, bar, "addItem:", id_, item); ((id_ (*)(id_, id_, id_, id_, id_))rt_msg)(menu, rt_sel("addItemWithTitle:action:keyEquivalent:"), rt_nsstr("Quit"), rt_sel("terminate:"), rt_nsstr("q")); SEND1(void, item, "setSubmenu:", id_, menu); SEND1(void, rt_app, "setMainMenu:", id_, bar);
  SEND(void, rt_app, "finishLaunching");
  rt_box r = {0, 0, (double)w, (double)h}; rt_win = ((id_ (*)(id_, id_, rt_box, unsigned long, unsigned long, b8))rt_msg)(SEND(id_, rt_class("NSWindow"), "alloc"), rt_sel("initWithContentRect:styleMask:backing:defer:"), r, 15, 2, 0); if (!rt_win) return -5;
  rt_view = ((id_ (*)(id_, id_, rt_box))rt_msg)(SEND(id_, v, "alloc"), rt_sel("initWithFrame:"), r); SEND1(void, rt_view, "setWantsLayer:", b8, 1);
  SEND1(void, rt_win, "setReleasedWhenClosed:", b8, 0); SEND1(void, rt_win, "setTitle:", id_, rt_nsstr((char *)title)); SEND1(void, rt_win, "setDelegate:", id_, boss); SEND1(void, rt_win, "setContentView:", id_, rt_view); SEND1(b8, rt_win, "makeFirstResponder:", id_, rt_view); SEND1(void, rt_win, "setAcceptsMouseMovedEvents:", b8, 1);
  SEND(void, rt_win, "center"); SEND1(void, rt_win, "makeKeyAndOrderFront:", id_, 0); SEND1(void, rt_app, "activateIgnoringOtherApps:", b8, 1);
  rt_mode = SEND(id_, rt_nsstr("kCFRunLoopDefaultMode"), "retain"); rt_measure(0); size[0] = rt_ww; size[1] = rt_wh; size[2] = rt_wk; SEND(void, pool, "drain"); return 0;
}
static void rt_show(i64 p, i64 w, i64 h) {
  if (!rt_win) return; id_ pool = SEND(id_, SEND(id_, rt_class("NSAutoreleasePool"), "alloc"), "init");
  static id_ space; if (!space) space = rt_cgspace(); static id_ tx; if (!tx) tx = rt_class("CATransaction");
  // A surface is shown as it is; an image is copied again by Core Animation, which takes 8 ms for a whole Retina screen.
  // Never the one on the screen now, nor one still in use; the unused first byte becomes 255, as the screen counts it.
  static void *io, *sf[3], *(*make)(id_), (*lock)(void *, u32, u32 *), (*unlock)(void *, u32, u32 *), *(*base)(void *), (*tag)(void *, id_, id_), (*drop)(void *); static size_t (*row)(void *); static b8 (*busy)(void *); static i64 sw, sh; static int last = -1;
  if (!io && (io = dlopen("/System/Library/Frameworks/IOSurface.framework/IOSurface", RTLD_LAZY))) { make = dlsym(io, "IOSurfaceCreate"); lock = dlsym(io, "IOSurfaceLock"); unlock = dlsym(io, "IOSurfaceUnlock"); base = dlsym(io, "IOSurfaceGetBaseAddress"); row = dlsym(io, "IOSurfaceGetBytesPerRow"); busy = dlsym(io, "IOSurfaceIsInUse"); tag = dlsym(io, "IOSurfaceSetValue"); drop = dlsym(RTLD_DEFAULT, "CFRelease"); }
  id_ *srgb = dlsym(RTLD_DEFAULT, "kCGColorSpaceSRGB");
  if (make && lock && unlock && base && row && busy && tag && drop && srgb) {
    if (w != sw || h != sh) { for (int i = 0; i < 3; i++) { if (sf[i]) drop(sf[i]); sf[i] = 0; } sw = w; sh = h; last = -1; }
    int k = 0; while (k < 3 && (k == last || (sf[k] && busy(sf[k])))) k++; if (k == 3) k = last == 0;
    if (!sf[k]) { id_ d = SEND(id_, rt_class("NSMutableDictionary"), "dictionary"); i64 v[4] = {w, h, 4, 0x42475241}; const char *n[4] = {"IOSurfaceWidth", "IOSurfaceHeight", "IOSurfaceBytesPerElement", "IOSurfacePixelFormat"};
      for (int i = 0; i < 4; i++) ((void (*)(id_, id_, id_, id_))rt_msg)(d, rt_sel("setObject:forKey:"), SEND1(id_, rt_class("NSNumber"), "numberWithLongLong:", i64, v[i]), rt_nsstr(n[i]));
      if ((sf[k] = make(d))) tag(sf[k], rt_nsstr("IOSurfaceColorSpace"), *srgb); }
    if (sf[k]) {
      lock(sf[k], 0, 0); u8 *o = base(sf[k]); size_t r = row(sf[k]);
      for (i64 y = 0; y < h; y++) { u32 *to = (u32 *)(o + y * r), *from = (u32 *)p + y * w; for (i64 x = 0; x < w; x++) to[x] = from[x] | 0xFF000000; }
      unlock(sf[k], 0, 0); last = k;
      SEND(void, tx, "begin"); SEND1(void, tx, "setDisableActions:", b8, 1); SEND1(void, SEND(id_, rt_view, "layer"), "setContents:", id_, sf[k]); SEND(void, tx, "commit"); SEND(void, tx, "flush");
      SEND(void, pool, "drain"); return;
    }
  }
  // the picture is still being read after this returns: two copies in turn would tear, so each gets its own from the system
  id_ data = ((id_ (*)(id_, id_, const void *, unsigned long))rt_msg)(rt_class("NSData"), rt_sel("dataWithBytes:length:"), (void *)p, w * h * 4);
  static id_ (*from)(id_); if (!from) from = dlsym(RTLD_DEFAULT, "CGDataProviderCreateWithCFData");
  id_ source = from(data), image = rt_cgimage(w, h, 8, 32, w * 4, space, 2 << 12 | 6, source, 0, 0, 0); // 32 bits, little end first, first byte unused
  SEND(void, tx, "begin"); SEND1(void, tx, "setDisableActions:", b8, 1); SEND1(void, SEND(id_, rt_view, "layer"), "setContents:", id_, image); SEND(void, tx, "commit"); SEND(void, tx, "flush");
  rt_cgfree(image); rt_cgfreedata(source); SEND(void, pool, "drain");
}
static void rt_give_text(i64 p, i64 n) {
  id_ pool = SEND(id_, SEND(id_, rt_class("NSAutoreleasePool"), "alloc"), "init"), board = SEND(id_, rt_class("NSPasteboard"), "generalPasteboard");
  id_ t = ((id_ (*)(id_, id_, const void *, unsigned long, unsigned long))rt_msg)(SEND(id_, rt_class("NSString"), "alloc"), rt_sel("initWithBytes:length:encoding:"), (void *)p, n, 4);
  if (t) { SEND(long, board, "clearContents"); ((b8 (*)(id_, id_, id_, id_))rt_msg)(board, rt_sel("setString:forType:"), t, rt_nsstr("public.utf8-plain-text")); SEND(void, t, "release"); } SEND(void, pool, "drain");
}
static i64 rt_paste(i64 out, i64 most) {
  id_ pool = SEND(id_, SEND(id_, rt_class("NSAutoreleasePool"), "alloc"), "init"), board = SEND(id_, rt_class("NSPasteboard"), "generalPasteboard");
  id_ t = SEND1(id_, board, "stringForType:", id_, rt_nsstr("public.utf8-plain-text")); const char *s = t ? SEND(const char *, t, "UTF8String") : 0; i64 n = s ? (i64)strlen(s) : 0;
  if (most) { if (n > most) n = most; if (n) __builtin_memcpy((void *)out, s, n); } SEND(void, pool, "drain"); return n;
}
static void rt_capture(b8 on) { // the mouse stays where it is; its events still say how far it moved
  static int (*tie)(unsigned int); if (!tie) tie = dlsym(RTLD_DEFAULT, "CGAssociateMouseAndMouseCursorPosition"); if (!rt_win || !tie || on == rt_held) return;
  rt_held = on; tie(!on); SEND(void, rt_class("NSCursor"), on ? "hide" : "unhide");
}
static i64 rt_mac_key(int k, id_ e) {
  switch (k) {
  case 36: case 76: return 13; case 53: return 27; case 51: return 8; case 48: return 9; case 123: return 1001; case 124: return 1002; case 126: return 1003; case 125: return 1004; case 115: return 1005; case 119: return 1006;
  case 116: return 1007; case 121: return 1008; case 117: return 1009; case 56: case 60: return 1010; case 59: case 62: case 55: case 54: return 1011; case 58: case 61: return 1012;
  case 122: return 1021; case 120: return 1022; case 99: return 1023; case 118: return 1024; case 96: return 1025; case 97: return 1026; case 98: return 1027; case 100: return 1028; case 101: return 1029; case 109: return 1030; case 103: return 1031; case 111: return 1032;
  }
  if (!e) return 0; // the key without Shift, as elsewhere: '1' and not '!'
  id_ s = SEND1(b8, e, "respondsToSelector:", id_, rt_sel("charactersByApplyingModifiers:")) ? SEND1(id_, e, "charactersByApplyingModifiers:", unsigned long, 0) : 0;
  if (!s || !SEND(unsigned long, s, "length")) s = SEND(id_, e, "charactersIgnoringModifiers");
  if (!s || !SEND(unsigned long, s, "length")) return 0;
  u16 c = SEND1(u16, s, "characterAtIndex:", unsigned long, 0); return c >= 'A' && c <= 'Z' ? c + 32 : c;
}
static void rt_mac_event(id_ e) {
  unsigned long kind = SEND(unsigned long, e, "type"); i64 k;
  switch (kind) {
  case 10: case 11: case 12: { unsigned long f = SEND(unsigned long, e, "modifierFlags"); int code = SEND(u16, e, "keyCode"); i64 s = (f >> 17 & 1) | ((f >> 18 | f >> 20) & 1) << 1 | (f >> 19 & 1) << 2;
    if (kind == 12) { k = rt_mac_key(code, 0); b8 on = k == 1010 ? f >> 17 & 1 : k == 1011 ? (f >> 18 | f >> 20) & 1 : f >> 19 & 1; if (k) rt_event(on ? 1 : 2, k, s, 0); break; }
    k = rt_mac_key(code, e); if (k) rt_event(kind == 10 ? 1 : 2, k, s, 0);
    if (kind == 10 && !(f >> 18 & 1) && !(f >> 20 & 1)) { id_ t = SEND(id_, e, "characters"); unsigned long n = t ? SEND(unsigned long, t, "length") : 0;
      for (unsigned long i = 0; i < n; i++) { u32 c = SEND1(u16, t, "characterAtIndex:", unsigned long, i); if (c >= 0xD800 && c < 0xDC00 && i + 1 < n) c = 0x10000 + ((c & 0x3FF) << 10) + (SEND1(u16, t, "characterAtIndex:", unsigned long, ++i) & 0x3FF); if (c < 0xF700 || c > 0xF8FF) rt_event(3, c, 0, 0); } }
    break; }
  case 1: case 2: case 3: case 4: case 25: case 26: case 5: case 6: case 7: case 27: {
    b8 moved = kind == 5 || kind == 6 || kind == 7 || kind == 27; // a captured mouse turns, whatever window is under the hidden pointer
    if (moved && rt_held) { i64 dx = (i64)(SEND(double, e, "deltaX") * 1000), dy = (i64)(SEND(double, e, "deltaY") * 1000); if (dx || dy) rt_event(11, dx, dy, 0); break; }
    if (SEND(id_, e, "window") != rt_win) break;
    rt_pt p = SEND(rt_pt, e, "locationInWindow"); double s = rt_wk / 1000.0; i64 x = (i64)__builtin_floor(p.x * s), y = (i64)__builtin_floor(rt_wh - p.y * s); b8 in = x >= 0 && y >= 0 && x < rt_ww && y < rt_wh;
    if (moved) rt_event(4, x, y, 0); else if (in || kind == 2 || kind == 4 || kind == 26) rt_event(kind == 1 || kind == 3 || kind == 25 ? 5 : 6, x, y, kind < 3 ? 1 : kind < 5 ? 3 : 2); break; }
  case 22: { double y = SEND(double, e, "scrollingDeltaY"); if (SEND(b8, e, "hasPreciseScrollingDeltas")) y /= 12; else y *= 3; if (y) rt_event(7, (i64)(y * 1000), 0, 0); break; }
  }
}
static i64 rt_happened(i64 out, i64 most, i64 ms) {
  id_ pool = SEND(id_, SEND(id_, rt_class("NSAutoreleasePool"), "alloc"), "init"); id_ date = rt_class("NSDate");
  for (b8 first = 1;; first = 0) {
    id_ until = first && ms > 0 && !rt_qn ? SEND1(id_, date, "dateWithTimeIntervalSinceNow:", double, ms / 1000.0) : SEND(id_, date, "distantPast");
    id_ e = ((id_ (*)(id_, id_, unsigned long, id_, id_, b8))rt_msg)(rt_app, rt_sel("nextEventMatchingMask:untilDate:inMode:dequeue:"), -1ul, until, rt_mode, 1);
    if (!e) break; rt_mac_event(e); SEND1(void, rt_app, "sendEvent:", id_, e);
  }
  SEND(void, rt_app, "updateWindows"); rt_measure(1); SEND(void, pool, "drain"); return rt_events(out, most);
}
#endif
#ifdef FANG_WEB
__attribute__((import_module("fang"), import_name("window"))) int rt_web_window(const char *title, int w, int h, i32 *size);
__attribute__((import_module("fang"), import_name("show"))) void rt_web_show(const void *p, int w, int h);
__attribute__((import_module("fang"), import_name("capture"))) void rt_web_capture(int on);
__attribute__((import_module("fang"), import_name("copy"))) void rt_web_copy(const void *p, int n);
__attribute__((import_module("fang"), import_name("paste"))) int rt_web_paste(void *p, int most);
__attribute__((import_module("fang"), import_name("events"))) int rt_web_events(double *out, int most, int ms);
#endif
static i64 rt_syscall(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
  RT_GUEST(n, a, b, c);
  struct stat s;
  switch (n) {
  case 0: return RT_R(read(a, (void *)b, c > 1 << 30 ? 1 << 30 : c));
  case 1: return RT_R(write(a, (void *)b, c > 1 << 30 ? 1 << 30 : c));
  case 2: return a ? RT_R(open((char *)a, rt_how(b), (int)c)) : -14;
  case 3: return RT_R(close(a));
  case 4: if (!a) return -14; if (stat((char *)a, &s)) return rt_no(); rt_stat(&s, b); return 0;
  case 5: if (fstat(a, &s)) return rt_no(); rt_stat(&s, b); return 0;
  case 7: return RT_R(poll((struct pollfd *)a, b, c));
  case 8: return RT_R(lseek(a, b, c == 0 ? SEEK_SET : c == 1 ? SEEK_CUR : SEEK_END));
  case 9: {
#ifndef __wasi__
    if (e < 0) { void *p = mmap(0, b, c ? PROT_READ | PROT_WRITE : PROT_NONE, (d & 1 ? MAP_SHARED : MAP_PRIVATE) | MAP_ANON | (d & 0x4000 ? MAP_NORESERVE : 0), -1, 0); return p == MAP_FAILED ? -12 : (i64)p; }
    void *p = mmap(0, b, PROT_READ, d & 1 ? MAP_SHARED : MAP_PRIVATE, e, 0); return p == MAP_FAILED ? rt_no() : (i64)p;
#else
    if (b <= 0) return -22;
    i64 p = rt_take(b); if (e < 0 || p < 0) return p;
    for (i64 got = 0; got < b;) { i64 r = pread(e, (u8 *)p + got, b - got, got); if (r <= 0) { rt_give(p, b); return -5; } got += r; }
    return p;
#endif
  }
  case 11: return rt_give(a, b);
  case 18: return RT_R(pwrite(a, (void *)b, c, d));
  case 28: // 4: what is there is not needed any more, and zero when it is looked at again
#ifndef __wasi__
    if (c == 4) return mmap((void *)a, b, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON | MAP_NORESERVE | MAP_FIXED, -1, 0) == MAP_FAILED ? -12 : 0;
#endif
    return 0;
  case 285: return -95;
  case 35: { i64 *t = (i64 *)a; struct timespec q = {t[0], t[1]}; return RT_R(nanosleep(&q, 0)); }
  case 74: case 75:
#ifdef __APPLE__
    if (!fcntl(a, F_FULLFSYNC)) return 0; // a plain fsync leaves the data in the drive's memory
#endif
    return RT_R(fsync(a));
  case 16: return isatty(a) ? 0 : -25;
  case 77: return RT_R(ftruncate(a, b));
  case 82: return a && b ? RT_R(rename((char *)a, (char *)b)) : -14;
  case 79: return getcwd((char *)a, b) ? (i64)strlen((char *)a) + 1 : rt_no();
  case 83: return a ? RT_R(mkdir((char *)a, b)) : -14;
  case 84: return a ? RT_R(rmdir((char *)a)) : -14;
  case 87: return a ? RT_R(unlink((char *)a)) : -14;
  case 217: return rt_dents(a, b, c);
  case 228: { struct timespec q; i64 *t = (i64 *)b; if (clock_gettime(a == 1 ? CLOCK_MONOTONIC : CLOCK_REALTIME, &q)) return rt_no(); t[0] = q.tv_sec; t[1] = q.tv_nsec; return 0; }
  case 231:
#ifdef FANG_C
    fflush(0); // what C code printed
#endif
    _exit(a);
  case 318: return getentropy((void *)a, b) ? -5 : b;
  case 1000: return RT_HOST;
#ifdef __APPLE__
  case 1010: return rt_window(a, b, c, (i64 *)d);
  case 1011: rt_show(a, b, c); return 0;
  case 1012: return rt_happened(a, b, c);
  case 1013: rt_capture(a != 0); return 0;
  case 1014: rt_give_text(a, b); return 0;
  case 1015: return rt_paste(a, b);
#endif
#ifdef FANG_WEB
  case 1010: { i32 z[3]; int r = rt_web_window((char *)(rt_size)a, (int)b, (int)c, z); i64 *o = (i64 *)(rt_size)d; for (int i = 0; i < 3; i++) o[i] = z[i]; return r; }
  case 1013: rt_web_capture((int)a); return 0;
  case 1014: rt_web_copy((void *)(rt_size)a, (int)b); return 0;
  case 1015: return rt_web_paste((void *)(rt_size)a, (int)b);
  case 1011: rt_web_show((void *)(rt_size)a, (int)b, (int)c); return 0;
  case 1012: { static double q[1024]; int n = rt_web_events(q, b < 256 ? (int)b : 256, (int)c); for (int i = 0; i < n * 4; i++) ((i64 *)(rt_size)a)[i] = (i64)q[i]; return n; }
#endif
#ifdef __wasi__
  case 39: return 1;
  case 73: case 91: return 0; // one program at a time and no permissions there
  case 204: *(i64 *)c = 1; return 8;
#else
  case 10: return RT_R(mprotect((void *)a, b, PROT_NONE));
  case 13: { void (*was)(int) = signal(SIGPIPE, b && *(i64 *)b == 1 ? SIG_IGN : b ? (void (*)(int))*(i64 *)b : SIG_DFL); if (c) *(i64 *)c = (i64)was; return 0; }
  case 33: return RT_R(dup2(a, b));
  case 38: { i64 *t = (i64 *)b; struct itimerval q = {{t[0], t[1]}, {t[2], t[3]}}; return RT_R(setitimer(a == 0 ? ITIMER_REAL : ITIMER_VIRTUAL, &q, 0)); }
  case 39: return getpid();
  case 41: { int k = socket(a == 1 ? AF_UNIX : a == 10 ? AF_INET6 : AF_INET, SOCK_STREAM, 0); if (k < 0) return rt_no(); fcntl(k, F_SETFD, FD_CLOEXEC); if (a != 1) fcntl(k, F_SETFL, O_NONBLOCK); return k; }
  case 55: { socklen_t z = 4; int v = 0; if (getsockopt(a, SOL_SOCKET, SO_ERROR, &v, &z)) return rt_no(); if (v) errno = v; *(i32 *)d = v ? (i32)-rt_no() : 0; return 0; }
  case 1040: { struct addrinfo q = {0}, *r; q.ai_family = AF_UNSPEC; q.ai_socktype = SOCK_STREAM; if (getaddrinfo((char *)a, 0, &q, &r)) return -2; i64 n = rt_addresses(r, (i64 *)b, c); freeaddrinfo(r); return n; }
  case 42: if (*(u16 *)b != 1) { struct sockaddr_storage q; int z = rt_to_sa(b, &q); return RT_R(connect(a, (void *)&q, z)); }
    { struct sockaddr_un q = {0}; q.sun_family = AF_UNIX; strncpy(q.sun_path, (char *)b + 2, sizeof q.sun_path - 1); return RT_R(connect(a, (void *)&q, sizeof q)); }
#ifdef MSG_NOSIGNAL
  case 44: return RT_R(send(a, (void *)b, c, MSG_NOSIGNAL));
#else
  case 44: return RT_R(send(a, (void *)b, c, 0));
#endif
  case 48: return RT_R(shutdown(a, b));
  case 49: { struct sockaddr_storage q; int z = rt_to_sa(b, &q); return RT_R(bind(a, (void *)&q, z)); }
  case 50: return RT_R(listen(a, b));
  case 51: { struct sockaddr_storage q; socklen_t z = sizeof q; if (getsockname(a, (void *)&q, &z)) return rt_no(); rt_from_sa(&q, b); return 0; }
  case 52: { struct sockaddr_storage q; socklen_t z = sizeof q; if (getpeername(a, (void *)&q, &z)) return rt_no(); rt_from_sa(&q, b); return 0; }
  case 54: { int y = b != 41; if (b == 41) return RT_R(setsockopt(a, IPPROTO_IPV6, IPV6_V6ONLY, &y, sizeof y)); return RT_R(b == 1 ? setsockopt(a, SOL_SOCKET, SO_REUSEADDR, &y, sizeof y) : setsockopt(a, IPPROTO_TCP, TCP_NODELAY, &y, sizeof y)); }
  case 57: return RT_R(fork());
  case 59: { static char me[4096]; if (a && !strcmp((char *)a, "/proc/self/exe") && rt_syscall(1007, (i64)me, 4096, 0, 0, 0, 0) > 0) a = (i64)me; return a ? RT_R(execve((char *)a, (char **)b, (char **)c)) : -14; }
  case 61: { int st = 0; i64 r = waitpid(a, &st, (int)c); if (r < 0) return rt_no(); if ((st & 127) == SIGBUS) st = (st & ~127) | 11; *(i32 *)b = st; return r; } // a stack overflow may be a bus error here
  case 62: return RT_R(kill((pid_t)a, (int)b));
  case 72: return b == 1030 ? RT_R(fcntl(a, F_DUPFD_CLOEXEC, (int)c)) : b == 1 ? RT_R(fcntl(a, F_GETFD)) : b == 2 ? RT_R(fcntl(a, F_SETFD, (int)c)) : b == 4 ? RT_R(fcntl(a, F_SETFL, c & 2048 ? O_NONBLOCK : 0)) : -22;
  case 73: return RT_R(flock(a, b));
  case 89: {
#ifdef F_GETPATH
    static char me[4096]; const char *p = (char *)a, *k = "/proc/self/fd/"; int fd = 0; while (*k && *p == *k) p++, k++;
    if (!*k) { while (*p) fd = fd * 10 + *p++ - '0'; if (fcntl(fd, F_GETPATH, me)) return rt_no(); i64 z = strlen(me); if (z > c) z = c; __builtin_memcpy((void *)b, me, z); return z; }
#endif
    return a ? RT_R(readlink((char *)a, (char *)b, c)) : -14; }
  case 91: return RT_R(fchmod(a, b));
  case 110: return getppid();
  case 157: return a == 1 ? 0 : -22;
  case 204: { i64 k = sysconf(_SC_NPROCESSORS_ONLN); if (k < 1) k = 1; if (k > 64 * 16) k = 1024; i64 *m = (i64 *)c, w = 0; for (; k > 0; k -= 64) m[w++] = k >= 64 ? -1 : (i64)((1ull << k) - 1); return w * 8; }
  case 232: { struct kevent q; struct timespec t = {d / 1000, d % 1000 * 1000000}; int r = kevent(a, 0, 0, &q, 1, d < 0 ? 0 : &t); if (r <= 0) return r < 0 ? rt_no() : 0;
    *(u32 *)b = q.filter == EVFILT_WRITE ? 4 : 1; i64 v = (i64)q.ident; __builtin_memcpy((u32 *)b + 1, &v, 8); return 1; }
  case 233: { i64 want = b == 2 ? 0 : *(u32 *)d; struct kevent q; // each direction by itself; taking away what is not there is no error
    EV_SET(&q, c, EVFILT_READ, want & 1 ? EV_ADD : EV_DELETE, 0, 0, 0); i64 r = kevent(a, &q, 1, 0, 0, 0); if (r < 0 && want & 1) return rt_no();
    EV_SET(&q, c, EVFILT_WRITE, want & 4 ? EV_ADD : EV_DELETE, 0, 0, 0); r = kevent(a, &q, 1, 0, 0, 0); if (r < 0 && want & 4) return rt_no(); return 0; }
  case 288: { int k = accept(a, 0, 0); if (k < 0) return rt_no(); fcntl(k, F_SETFD, FD_CLOEXEC); fcntl(k, F_SETFL, O_NONBLOCK);
#ifdef SO_NOSIGPIPE
    int y = 1; setsockopt(k, SOL_SOCKET, SO_NOSIGPIPE, &y, sizeof y);
#endif
    return k; }
  case 291: { int k = kqueue(); if (k >= 0) fcntl(k, F_SETFD, FD_CLOEXEC); return k < 0 ? rt_no() : k; }
  case 293: { int *o = (int *)a; if (pipe(o)) return rt_no(); // the flags are those of Linux
    for (int i = 0; i < 2; i++) { if (b & 0x80000) fcntl(o[i], F_SETFD, FD_CLOEXEC); if (b & 2048) fcntl(o[i], F_SETFL, O_NONBLOCK); }
    return 0; }
  case 319: { char t[] = "/tmp/fang-XXXXXX"; int k = mkstemp(t); if (k < 0) return rt_no(); unlink(t); fcntl(k, F_SETFD, FD_CLOEXEC); return k; }
  case 1007: {
#ifdef __APPLE__
    u32 z = (u32)b; return _NSGetExecutablePath((char *)a, &z) ? -36 : 1;
#else
    int q[4] = {CTL_KERN, KERN_PROC, KERN_PROC_PATHNAME, -1}; u64 z = b; return sysctl(q, 4, (void *)a, (size_t *)&z, 0, 0) ? -2 : 1;
#endif
  }
#endif
  }
  return -38;
}
#endif
#if !RT_FREE && !defined(FANG_LIB)
// ---------------------------------------------------------------- the start of a program that has a C library
// Lays out what Linux gives to every program: count, arguments, 0, environment, 0, and a random number under key 25.
static i64 *rt_block(i64 n, char **a, i64 m, char **v) {
  i64 *p = (i64 *)rt_syscall(9, 0, (n + m + 16) * 8, 3, 0x22, -1, 0), k = 0; if ((i64)p < 0) _Exit(1);
  p[k++] = n; for (i64 i = 0; i < n; i++) p[k++] = (i64)a[i]; p[k++] = 0;
  for (i64 i = 0; i < m; i++) p[k++] = (i64)v[i]; p[k++] = 0;
  static i64 r[2]; rt_syscall(318, (i64)r, 16, 0, 0, 0, 0); p[k++] = 25; p[k++] = (i64)r; p[k] = 0; return p;
}
#ifdef _WIN32
static char *rt_utf8(const WCHAR *w) { int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, 0, 0, 0, 0); char *s = HeapAlloc(GetProcessHeap(), 0, n + 1); WideCharToMultiByte(CP_UTF8, 0, w, -1, s, n, 0, 0); return s; }
static void rt_fault(i64 addr, b8 deep);
static void rt_crashed(void *more);
static LONG WINAPI rt_crash(EXCEPTION_POINTERS *e) { // ends at once, without a window or a debugger; with a message the first time
  DWORD c = e->ExceptionRecord->ExceptionCode; static volatile LONG once; if ((c == EXCEPTION_STACK_OVERFLOW || c == EXCEPTION_ACCESS_VIOLATION) && !InterlockedExchange(&once, 1)) { rt_crashed(e); rt_fault((i64)e->ExceptionRecord->ExceptionInformation[1], c == EXCEPTION_STACK_OVERFLOW); }
  if (c == EXCEPTION_STACK_OVERFLOW || c == EXCEPTION_ACCESS_VIOLATION) TerminateProcess(GetCurrentProcess(), c); return EXCEPTION_CONTINUE_SEARCH;
}
static i64 *rt_begin(void) {
  AddVectoredExceptionHandler(1, rt_crash);
  SetErrorMode(SEM_NOGPFAULTERRORBOX | SEM_FAILCRITICALERRORS);
  DWORD std[3] = {STD_INPUT_HANDLE, STD_OUTPUT_HANDLE, STD_ERROR_HANDLE}, mode;
  for (int i = 0; i < 3; i++) { // colours and UTF-8 in a console; a missing one leads nowhere
    HANDLE h = GetStdHandle(std[i]); if (!h || h == INVALID_HANDLE_VALUE) h = CreateFileW(L"NUL", GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, 0, 0);
    rt_f[i].kind = GetFileType(h) == FILE_TYPE_PIPE ? 5 : 1; rt_f[i].h = h;
    if (i && GetConsoleMode(h, &mode)) { SetConsoleOutputCP(CP_UTF8); SetConsoleMode(h, mode | 4); }
  }
  int n; WCHAR **w = LIB("shell32.dll", CommandLineToArgvW)(GetCommandLineW(), &n); char **a = HeapAlloc(GetProcessHeap(), 0, (n + 1) * sizeof *a); for (int i = 0; i < n; i++) a[i] = rt_utf8(w[i]);
  char *kept = rt_take_over(); WCHAR *env = GetEnvironmentStringsW(); i64 m = 0; for (WCHAR *e = env; *e; e += lstrlenW(e) + 1) m++;
  char **v = HeapAlloc(GetProcessHeap(), 0, (m + 3) * sizeof *v); b8 tmp = 0; m = 0; if (kept) v[m++] = kept;
  for (WCHAR *e = env; *e; e += lstrlenW(e) + 1) { if (*e == '=') continue; char *s = rt_utf8(e); if ((s[0] | 32) == 'p' && (s[1] | 32) == 'a' && (s[2] | 32) == 't' && (s[3] | 32) == 'h' && s[4] == '=') __builtin_memcpy(s, "PATH", 4); if (!strncmp(s, "TMPDIR=", 7)) tmp = 1; v[m++] = s; }
  if (!tmp) { WCHAR t[300] = L"TMPDIR="; DWORD k = GetTempPathW(280, t + 7); if (k) { t[7 + k - 1] = 0; for (WCHAR *s = t; *s; s++) if (*s == '\\') *s = '/'; v[m++] = rt_utf8(t); } }
  return rt_block(n, a, m, v);
}
int main(void) { rt_start(rt_begin()); }
#else
extern char **environ;
int main(int n, char **a) {
#ifdef FANG_C
  setvbuf(stdout, 0, _IOLBF, 0); // so that what C prints keeps its place
#endif
  char **v = environ; i64 m = 0; while (v[m]) m++; rt_start(rt_block(n, a, m, v)); }
#endif
#endif
