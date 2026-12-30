// Opens a page made by `fang build --target web` in headless Chrome and prints what the program printed.
// PAGE may be an address, too. The variable ARGS gives the program arguments.
// usage: node web_test.mjs CHROME PAGE.html [INPUT] [SCREENSHOT.png] [SECONDS]    SECONDS: take the picture then, of a program with a window
// With a window, the text of INPUT is typed into it.
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const [,, chrome, page, input, shot, after] = process.argv, dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fang-web-'));
const p = spawn(chrome, ['--headless=new', '--no-sandbox', '--disable-gpu', `--user-data-dir=${dir}`, '--remote-debugging-port=0', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const base = await new Promise((ok, no) => { let t = ''; p.stderr.on('data', d => { t += d; const m = t.match(/ws:\/\/([^/]+)\//); if (m) ok(m[1]); }); setTimeout(() => { p.kill('SIGKILL'); no(new Error('Chrome did not start in 60 seconds: ' + t.slice(-500))); }, 60000).unref(); });
const tab = (await (await fetch(`http://${base}/json`)).json()).find(t => t.type == 'page'), ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const call = (method, params = {}) => new Promise(r => { const k = ++id; ws.addEventListener('message', function f(m) { const d = JSON.parse(m.data); if (d.id == k) { ws.removeEventListener('message', f); r(d.result); } }); ws.send(JSON.stringify({ id: k, method, params })); });
const js = async e => (await call('Runtime.evaluate', { expression: e, returnByValue: true })).result.value;
await call('Page.navigate', { url: page.startsWith('http') ? page : 'file://' + path.resolve(page) }); await new Promise(r => setTimeout(r, 700));
if (after) {
  await new Promise(r => setTimeout(r, after * 500)); for (const text of input || '') await call('Input.dispatchKeyEvent', { type: 'keyDown', key: text, text }), await call('Input.dispatchKeyEvent', { type: 'keyUp', key: text });
  await new Promise(r => setTimeout(r, after * 500)); fs.writeFileSync(shot, Buffer.from((await call('Page.captureScreenshot')).data, 'base64'));
}
else if (process.env.ARGS) await js(`document.getElementById('args').value = ${JSON.stringify(process.env.ARGS)}; run()`);
else if (input) await js(`document.getElementById('in').value = ${JSON.stringify(input)}; run()`);
let state; for (let i = 0; i < 200 && (state = await js(`document.getElementById('state').textContent`)) == 'running'; i++) await new Promise(r => setTimeout(r, 100));
console.log(await js(`document.getElementById('out').textContent`) + '--- ' + state + await js(`document.getElementById('state').title && ' with ' + document.getElementById('state').title`));
if (shot && !after) fs.writeFileSync(shot, Buffer.from((await call('Page.captureScreenshot')).data, 'base64'));
p.kill(); p.on('exit', () => { fs.rmSync(dir, { recursive: true, force: true }); process.exit(); });
