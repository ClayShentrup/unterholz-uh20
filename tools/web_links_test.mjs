// Old shared links: the browser engine's map of v0.4.x settings (amp_migrate) against the tables in source/dsp/UH20Migrate.h, at the tables' own points,
// and the page's id order and old defaults against the engine's.   node tools/web_links_test.mjs [--wasm docs/play/uh20.wasm]
// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root = join(dirname(fileURLToPath(import.meta.url)), '..'), i = process.argv.indexOf('--wasm');
const { amp } = await import(pathToFileURL(join(root, 'docs/play/amp.js'))), { loadAmp } = await import(pathToFileURL(join(root, 'docs/play/player/wasm-amp.js')));
const e = await loadAmp(readFileSync(i > 0 ? process.argv[i + 1] : join(root, 'docs/play/uh20.wasm')));
const src = readFileSync(join(root, 'source/dsp/UH20Migrate.h'), 'utf8');
const table = n => src.match(new RegExp(`${n}(?:\\[\\d*\\])+ = \\{([\\s\\S]*?)\\};`))[1].replace(/\/\/.*/g, '').match(/-?\d+\.?\d*/g).map(Number);
const id = Object.fromEntries(amp.params.map((p, k) => [p.key, k])), old = o => amp.params.map(p => ({ ...amp.saved.defaults, involts: p.def, ...o }[p.key]));
let n = 0, bad = 0; const is = (what, a, b) => { n++; if (!(Math.abs(a - b) < 1e-9)) { bad++; console.log(`FAIL ${what}: ${a}, the table says ${b}`); } };
const x = table('kKnob');
for (const [key, t] of [['volume', 'kVolume'], ['master', 'kMaster'], ['middle', 'kMiddle'], ['bass', 'kBass']])
  table(t).forEach((y, k) => is(`${key} ${x[k]}`, e.migrate(4, old({ [key]: x[k] }))[id[key]], y));
const T = table('kTreble'), P = table('kPresence');
for (let t = 0; t <= 10; t++) for (let p = 0; p <= 10; p++) { const v = e.migrate(4, old({ treble: t, presence: p })); is(`treble ${t}/${p}`, v[id.treble], T[11 * t + p]); is(`presence ${t}/${p}`, v[id.presence], P[11 * t + p]); }
const same = old({ volume: 3, drive: 4, sag: 6, trim: 2 }); e.migrate(5, same).forEach((v, k) => is(`version 5, ${amp.params[k].key}`, v, same[k]));
for (const k of ['drive', 'clip', 'bright', 'shift', 'output', 'involts']) { const o = old({ drive: 4, clip: 3, bright: 1, shift: 1, output: 1 }); is(`${k} kept`, e.migrate(4, o)[id[k]], o[id[k]]); }
console.log(`old links: ${n} values, ${bad} FAIL`); process.exit(bad ? 1 : 0);
