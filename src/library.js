// LIBRARY: made from SOURCE by `fang build --lib --target wasm`. An ES module for Node (20 or later) and browsers; LIBRARY.wasm lies next to it.
//
// Slices of numbers take a typed array of that kind, or an array of numbers; they are copied into the library's memory, and a `[mut]` slice, which has
// to be a typed array, back again when the call has worked. Lists come back as typed arrays. An i64 or u64 may be given as a number or BigInt, and comes back as
// a number if that holds it exactly, else as a BigInt. A mistake inside the library throws FangError, and the library can go on being used.
export class FangError extends Error { constructor(why) { super(why); this.name = 'FangError'; } }

const $dec = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }), $soft = new TextDecoder('utf-8', { ignoreBOM: true }), $enc = new TextEncoder();
const $bytes = (p, n) => new Uint8Array($w.memory.buffer, p >>> 0, n >>> 0);
// What the library prints goes to the console, line by line. There are a clock and random numbers, but no files.
const $lines = { 1: '', 2: '' };
const $print = (fd, all) => { const l = $lines[fd].split('\n'); $lines[fd] = all ? '' : l.pop(); if (all && l.at(-1) == '') l.pop(); for (const x of l) (fd == 2 ? console.error : console.log)(x); };
const $wasi = {
  fd_write: (fd, p, n, out) => {
    if (fd != 1 && fd != 2) return 8;
    const v = new DataView($w.memory.buffer); let sum = 0;
    for (let i = 0; i < n; i++) { const k = v.getUint32(p + i * 8 + 4, true); $lines[fd] += $soft.decode($bytes(v.getUint32(p + i * 8, true), k)); sum += k; }
    $print(fd, false); v.setUint32(out, sum, true); return 0;
  },
  clock_time_get: (id, _, p) => { new DataView($w.memory.buffer).setBigUint64(p, id == 0 ? BigInt(Date.now()) * 1000000n : BigInt(Math.round(performance.now() * 1e6)), true); return 0; },
  random_get: (p, n) => { for (let i = 0; i < n; i += 65536) crypto.getRandomValues($bytes(p + i, Math.min(65536, n - i))); return 0; },
  environ_sizes_get: (a, b) => { const v = new DataView($w.memory.buffer); v.setUint32(a, 0, true); v.setUint32(b, 0, true); return 0; }, environ_get: () => 0,
  proc_exit: code => { throw new FangError(`the library ended (${code})`); },
};
async function $load() {
  const url = new URL('LIBRARY.wasm', import.meta.url);
  const code = url.protocol == 'file:' ? await (await import(/* @vite-ignore */ 'node:fs/promises')).readFile(url) : await fetch(url).then(r => { if (!r.ok) throw new Error(`${url}: ${r.status}`); return r.arrayBuffer(); });
  const module = await WebAssembly.compile(code), wasi = {};
  for (const i of WebAssembly.Module.imports(module)) if (i.module == 'wasi_snapshot_preview1') wasi[i.name] = $wasi[i.name] || (() => i.name == 'fd_prestat_get' ? 8 : 52);
  return (await WebAssembly.instantiate(module, { wasi_snapshot_preview1: wasi, fang: { fail: (p, n) => { throw new FangError($soft.decode($bytes(p, n))); } } })).exports;
}
const $w = await $load(); $w._initialize?.();
const $at = $w.fang_slots(), $none = { at: 0, n: 0 };

let $busy = false;
function $run(f) {
  if ($busy) throw new FangError('the library was called while it was still being given its arguments');
  $busy = true;
  const stack = $w.fang_stack(0);
  try { $w.fang_begin(); return f(); } catch (e) {
    $w.fang_stack(stack);
    throw e instanceof WebAssembly.RuntimeError ? new FangError(`the library stopped: ${e.message}${/memory|bounds/.test(e.message) ? '; most likely the calls go too deep' : ''}`) : e;
  } finally { $busy = false; if ($lines[1]) $print(1, true); if ($lines[2]) $print(2, true); }
}
function $call(f, ...args) {
  try { f(...args); } catch (e) {
    throw e instanceof RangeError ? new FangError('stack overflow: the calls go too deep; is there a recursion that never ends?') : e;
  }
}
const $wrong = (what, want, x) => new TypeError(`${what}: ${want} is needed, not ${x === null ? 'null' : Array.isArray(x) ? 'an array' : typeof x == 'object' ? x.constructor?.name ?? 'object' : typeof x}`);
function $int(x, what, low, high, big) {
  if (typeof x != 'number' && typeof x != 'bigint') throw $wrong(what, 'a whole number', x);
  if (typeof x == 'number' && !Number.isInteger(x)) throw new RangeError(`${what}: ${x} is not a whole number`);
  if (x < low || x > high) throw new RangeError(`${what}: ${x} is not between ${low} and ${high}`);
  if (typeof x == 'number' && big && !Number.isSafeInteger(x)) throw new RangeError(`${what}: ${x} is too large for a number to be exact: give it as a BigInt`);
  return big ? BigInt(x) : Number(x);
}
function $float(x, what) { if (typeof x != 'number') throw $wrong(what, 'a number', x); return x; }
function $bool(x, what) { if (typeof x != 'boolean') throw $wrong(what, 'true or false', x); return x; }
function $text(x, what) {
  if (typeof x != 'string') throw $wrong(what, 'a string', x);
  if (x.isWellFormed && !x.isWellFormed()) throw new TypeError(`${what}: the text holds half of a character`);
  const b = $enc.encode(x), at = $w.fang_room(b.length); $bytes(at, b.length).set(b); return { at, n: b.length };
}
function $slice(x, Kind, what, write, low, high) {
  let from = x;
  if (!(x instanceof Kind)) {
    if (write) throw $wrong(what, `a ${Kind.name}, which the library writes into,`, x);
    if (!Array.isArray(x) && !(ArrayBuffer.isView(x) && !(x instanceof DataView))) throw $wrong(what, `a ${Kind.name} or an array of numbers`, x);
    const big = Kind.BYTES_PER_ELEMENT == 8 && low !== undefined; from = new Kind(x.length);
    for (let i = 0; i < from.length; i++) from[i] = low === undefined ? $float(x[i], `${what}[${i}]`) : $int(x[i], `${what}[${i}]`, low, high, big);
  }
  const at = $w.fang_room(from.byteLength); new Kind($w.memory.buffer, at >>> 0, from.length).set(from); return { at, n: from.length };
}
function $put(Kind, v) { const at = $w.fang_room(8); new Kind($w.memory.buffer, at >>> 0, 1)[0] = v; return at; }
function $back(x, p) { x.set(new x.constructor($w.memory.buffer, p.at >>> 0, p.n)); }
const $get = Kind => new Kind($w.memory.buffer, $at, 1)[0];
const $plain = v => (v >= -9007199254740991n && v <= 9007199254740991n ? Number(v) : v);
const $out = () => new Uint32Array($w.memory.buffer, $at, 3);
function $read_text() { const o = $out(); return $dec.decode($bytes(o[0], o[2])); }
function $read_list(Kind) { const o = $out(); return new Kind($w.memory.buffer, o[0], o[2]).slice(); }
