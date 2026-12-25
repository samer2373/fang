import { WASI } from 'node:wasi'; import fs from 'node:fs';
const [,, file, ...a] = process.argv;
const w = new WASI({ version: 'preview1', args: [file, ...a], env: process.env, preopens: { '/': '/' }, returnOnExit: true });
const m = await WebAssembly.compile(fs.readFileSync(file)); const i = await WebAssembly.instantiate(m, w.getImportObject()); process.exitCode = w.start(i);
