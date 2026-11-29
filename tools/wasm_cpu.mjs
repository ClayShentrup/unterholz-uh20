// CPU time (not wall time: a loaded machine skews that) of the WebAssembly engine per output sample, at a few settings.
//   node tools/wasm_cpu.mjs [--wasm docs/play/uh20.wasm] [--seconds 10]
// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const { amp } = await import(pathToFileURL(join(root, 'docs/play/amp.js')));
const { loadAmp } = await import(pathToFileURL(join(root, 'docs/play/player/wasm-amp.js')));
const engine = await loadAmp(readFileSync(arg('--wasm', join(root, 'docs/play/uh20.wasm'))));
const sr = 48000, N = Math.round(Number(arg('--seconds', '10')) * sr), B = 128;
const x = new Float32Array(N); let r = 1;   // plucked-string-like test signal: decaying partials, retriggered every 0.5 s
for (let i = 0; i < N; i++) { const t = (i % (sr / 2)) / sr; x[i] = 0.3 * Math.exp(-4 * t) * (Math.sin(2 * Math.PI * 196 * i / sr) + 0.5 * Math.sin(2 * Math.PI * 247 * i / sr) + 0.3 * Math.sin(2 * Math.PI * 330 * i / sr)); }
const defaults = Object.fromEntries(amp.params.map(p => [p.key, p.def ?? p.default ?? 0]));
for (const [name, set] of [['defaults', {}], ['drive 8, master 9', { drive: 8, master: 9 }], ['all gain 10', { volume: 10, master: 10, drive: 10 }]]) {
  const a = engine.create(sr); const vals = { ...defaults, ...set };
  amp.params.forEach((p, id) => { if (vals[p.key] !== undefined) a.setParam(id, vals[p.key]); }); a.prepare();
  const inb = new Float32Array(B), lb = new Float32Array(B), rb = new Float32Array(B);
  const c0 = process.cpuUsage();
  for (let i = 0; i < N; i += B) { inb.set(x.subarray(i, i + B)); a.process(inb, lb, rb, B); }
  const c = process.cpuUsage(c0); a.destroy();
  console.log(`${name}: ${((c.user + c.system) * 1e3 / N).toFixed(0)} ns CPU per output sample`);
}
