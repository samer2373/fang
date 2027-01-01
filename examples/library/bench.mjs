// What a call from JavaScript costs, and what the library is worth there.
// First: fang build --lib --target wasm fast.fang -o fast     and then: node bench.mjs
import * as fast from './fast.js';

const best = (rounds, ...jobs) => { const low = jobs.map(() => Infinity); for (let k = 0; k < rounds; k++) jobs.forEach((job, i) => { const t = performance.now(); job(); low[i] = Math.min(low[i], performance.now() - t); }); return low; };
const times = (n, f, ...a) => () => { for (let i = 0; i < n; i++) f(...a); };
const line = (what, ...all) => console.log(what.padEnd(44) + all.map(([name, x, unit]) => `${name} ${x.toFixed(unit == 'ns' ? 0 : 2).padStart(9)} ${unit}   `).join(''));

const N = 200000, [empty, add] = best(5, times(N, fast.nothing), times(N, fast.add, 1, 2));
line('a call that does nothing', ['Fang', empty / N * 1e6, 'ns']); line('add(1, 2)', ['Fang', add / N * 1e6, 'ns']);

function distance(s, t) {
  const a = [...s], b = [...t], row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 0; i < a.length; i++) {
    let corner = row[0]; row[0] = i + 1;
    for (let j = 0; j < b.length; j++) { const above = row[j + 1]; row[j + 1] = Math.min(above + 1, row[j] + 1, corner + (a[i] === b[j] ? 0 : 1)); corner = above; }
  }
  return row[b.length];
}
let seed = 1; const random = n => (seed = seed * 48271 % 2147483647) % n;
const words = Array.from({ length: 20000 }, () => Array.from({ length: 3 + random(10) }, () => 'etaoinshrdlucmfw'[random(16)]).join('')), text = words.join('\n');
const nearest = () => { let at = 0, low = Infinity; words.forEach((w, i) => { const d = distance('information', w); if (d < low) { low = d; at = i; } }); return at; };
if (nearest() !== fast.nearest('information', text)) throw new Error('they differ');
const [js, ours] = best(7, nearest, () => fast.nearest('information', text)); line('nearest of 20,000 words', ['JavaScript', js, 'ms'], ['Fang', ours, 'ms']);

const xs = Float64Array.from({ length: 1e6 }, () => random(1000) / 7);
const smooth = (a, by) => { let level = a[0]; for (let i = 0; i < a.length; i++) { level += (a[i] - level) * by; a[i] = level; } };
const a = xs.slice(), b = xs.slice(), [js2, ours2] = best(7, () => smooth(a, 0.1), () => fast.smooth(b, 0.1)); line('smooth 1,000,000 numbers', ['JavaScript', js2, 'ms'], ['Fang', ours2, 'ms']);
