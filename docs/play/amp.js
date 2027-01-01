// The UH-20 in the browser: everything amp-specific the shared player (player/) needs. The engine binding is
// web/uh20_web.cpp; this file names its parameters (in the binding's id order), their ranges, defaults and labels
// exactly as the plug-in has them (source/PluginProcessor.cpp, source/PluginEditor.cpp), the panel layout, the wordmark
// and the colours. The panel's own look (flat, light, German labels with English under them, the REC / AMP pair) is
// uh20.css plus decorate() below; the player itself is unchanged.
// SPDX-License-Identifier: AGPL-3.0-or-later

const one = v => v.toFixed(1);

export const amp = {
  name: 'Unterholz',
  wasm: 'uh20.wasm',
  tagline: 'UH-20   JFET-VORVERSTÄRKER',
  footer: 'OPEN HARDWARE  /  ENTWURF 11.2026',
  site: '../',
  source: 'https://github.com/ClayShentrup/unterholz-uh20',
  // the plug-in's palette (source/PluginEditor.h: kPanel, kInk, kBand, kOrange, kRule, kMuted)
  colours: { black: '#dbd9cf', graphite: '#dbd9cf', steel: '#595955', ink: '#1a1a1a', brass: '#cccac0', mute: '#6b6b66', glow: '#e05c1f',
             band: '#141414', rule: '#b3b0a6' },
  fonts: { display: 'Helvetica Neue' },

  // In the binding's id order (the plug-in's parameter order). key: the name in the address and in tools/uh20_cli;
  // label: the panel's German name; sub: the English one under it; def: the plug-in's default. Every knob is linear,
  // 0 to 10 in steps of 0.1, as in the plug-in. kind: knob, toggle, or input (not on the panel).
  params: [
    { key: 'volume', cli: 'volume', label: 'LAUT', sub: 'volume', min: 0, max: 10, step: 0.1, def: 5, fmt: one,
      help: 'LAUT (volume): preamp gain, after the tone stack. Clean up to about 5, edge of breakup at 6-7, crunch above.' },
    { key: 'drive', cli: 'drive', label: 'ANTRIEB', sub: 'drive', min: 0, max: 10, step: 0.1, def: 0, fmt: one,
      help: 'ANTRIEB (drive): one more J201 gain stage ahead of the tone stack. 0 = switched out (the clean amp); up to about 6.5 it blends in (the tone fills out rather than thinning: edge of breakup, then crunch), then more sustain and compression from a JFET limiter ahead of the stage: a clear, singing lead at 9-10 rather than more fizz.' },
    { key: 'treble', cli: 'treble', label: 'HÖHEN', sub: 'treble', min: 0, max: 10, step: 0.1, def: 4.4, fmt: one,
      help: 'HÖHEN (treble): top end. The tone stack comes before the last gain stages, so more treble also drives them harder.' },
    { key: 'middle', cli: 'middle', label: 'MITTEN', sub: 'middle', min: 0, max: 10, step: 0.1, def: 8.2, fmt: one,
      help: 'MITTEN (middle): midrange body. Low = the scooped Mark-style stack; high = fuller, and more mids pushed into the gain stages.' },
    { key: 'bass', cli: 'bass', label: 'TIEFEN', sub: 'bass', min: 0, max: 10, step: 0.1, def: 5.1, fmt: one,
      help: 'TIEFEN (bass): low end, across the whole travel (about 15 dB at 100 Hz), with a bass shelf after the gain stages so it still moves the sound at high gain. With high LAUT or ANTRIEB keep it in the lower half, or the low end gets loose.' },
    { key: 'presence', cli: 'presence', label: 'PRÄSENZ', sub: 'presence', min: 0, max: 10, step: 0.1, def: 5, fmt: one,
      help: "PRAESENZ (presence): treble character, both ways from 5 (flat). Up = brighter and more cutting; down = smoother and darker; part of it works after the clipping, so it works at every gain." },
    { key: 'clip', cli: 'clip', label: 'CLIP', sub: 'LED clip', accent: true, min: 0, max: 10, step: 0.1, def: 0, fmt: one,
      help: "CLIP: a character knob. Gain sets how much distortion there is; Clip changes how it is made, at the same amount and the same level: from the JFET stages' soft squash at 0 to asymmetric red-LED clipping at 10 (a tighter, squarer, more aggressive edge). Little to change at clean settings. The diode-clipping idea of Marshall's JCM800 2205/2210 (1982) and Silver Jubilee 2555 (1987, LEDs). 0 = off." },
    { key: 'sag', cli: 'sag', label: 'DURCHHANG', sub: 'sag', accent: true, min: 0, max: 10, step: 0.1, def: 0, fmt: one,
      help: "DURCHHANG (sag): the power section's supply gives way when you dig in, as a real one does: it droops over a few tens of milliseconds and comes back over about 100 ms as you ease off. A harder pick against a softer body, earlier breakup and a longer tail, most at high SUMME; 10 is a brown-out, 2.5 dB quieter at the default settings and up to 6 dB with everything loud; it never swells back." },
    { key: 'reverb', cli: 'reverb', label: 'HALL', sub: 'reverb', accent: true, min: 0, max: 10, step: 0.1, def: 0, fmt: one,
      help: 'HALL (reverb): an Accutronics Type 9 three-spring reverb tank (9EB3C1B) tapped after the preamp and summed ahead of SUMME so both REC and AMP hear it. 0 = off; 2-4 = subtle room and studio halo; 5-7 = lush classic spring reverb; 8-10 = deep drenched wash.' },
    { key: 'master', cli: 'master', label: 'SUMME', sub: 'master', min: 0, max: 10, step: 0.1, def: 7.8, fmt: one,
      help: 'SUMME (master): level into the power stage. 7.8 = the studio clean tone; higher = more power-amp crunch and compression.' },
    { key: 'bright', cli: 'bright', label: 'HELL', sub: 'bright', kind: 'toggle', min: 0, max: 1, step: 1, def: 0,
      help: 'HELL (bright): treble bleed across LAUT. Adds sparkle at low LAUT settings and fades out as LAUT goes up.' },
    { key: 'shift', cli: 'shift', label: 'TIEF', sub: 'shift', kind: 'toggle', min: 0, max: 1, step: 1, def: 0,
      help: 'TIEF (bass shift): deeper, looser lows: more low end into the first stage, and less feedback for the lows in the power section (about +4 dB at 80 Hz at clean). Strongest at clean and edge of breakup, subtle when the power section is saturated.' },
    // the plug-in's Output choice (0 = REC, 1 = AMP), drawn as its pair of switches by decorate()
    { key: 'output', cli: 'output', label: 'AMP', sub: 'no cab', kind: 'toggle', min: 0, max: 1, step: 1, def: 0,
      help: 'AMP: no cabinet. For a real amp and speaker, or your own cabinet impulse response after the plugin.',
      helpRec: 'REC: the analog cab-sim output (the hardware\'s REC jack). For recording straight into a DAW.' },
    { key: 'involts', cli: 'involts', label: 'input volts', kind: 'input', min: 0.1, max: 4, step: 0.01, def: 1.6 },
    // Output trim: a plug-in parameter with no knob on its panel (the monitor's Volume does that job here). At 0 dB, as in
    // the plug-in: since v0.4.1 the plug-in's own output is calibrated (2.4 V at its jack = 0 dBFS), so the recordings peak
    // 7 to 10 dB under full scale at the defaults and stay under 0 dBFS at the hottest settings.
    { key: 'trim', cli: 'trim', label: 'trim', kind: 'input', link: true, min: -24, max: 24, step: 0.1, def: 0 },
  ],

  // shared links: v0.5 changed what the knobs' numbers mean, so its links carry v=5 (the plug-in's stateVersion). One without it is from v0.4.x,
  // where a knob the link doesn't name stood at these defaults; it opens at the settings that sound like it did (source/dsp/UH20Migrate.h)
  saved: { version: 5, before: 4, defaults: { volume: 5, drive: 0, treble: 3, middle: 7, bass: 5, presence: 5, clip: 0, sag: 0, reverb: 0, master: 6.5, bright: 0, shift: 0, output: 0, trim: 0 } },

  // the plug-in's panel: one row of knobs in its three sections (the switches sit under them)
  layout: [
    [ { title: 'VORSTUFE / preamp', keys: ['volume', 'drive', 'treble', 'middle', 'bass', 'presence'] },
      { title: 'CHARAKTER', keys: ['clip', 'sag', 'reverb'] }, { title: 'AUSGANG', keys: ['master'], align: 'end' } ],
  ],
  // the plug-in has no presets
  presets: [],
  idleHelp: 'Point at any knob or switch to see what it does.',

  // live input: the engine reads 0 dBFS as this many volts at the guitar jack (the plug-in's default calibration)
  input: {
    volts: 1.6,
    aimDb: -6,
    note: 'The UH-20 reads full scale (0 dBFS) as 1.6 volts from the guitar, as the plug-in does by default (its EINGANG setting). A passive guitar played hard peaks at roughly 0.5 to 1 volt, about -6 dBFS here, so set the input trim until your hardest playing peaks near -6 on the input meter. Much hotter and the amp hears a hotter guitar than yours; much quieter and it cleans up.',
  },
};

// The plug-in's panel details the shared player doesn't draw: the English name under each German one, Clip and Sag's
// orange pointers, the switches under the knobs, and the Output choice as its REC / AMP pair.
export function decorate(root, player) {
  const P = amp.params;
  const NS = 'http://www.w3.org/2000/svg';
  const svgEl = (name, attrs) => { const e = document.createElementNS(NS, name); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
  for (const face of root.querySelectorAll('.knob-face')) {
    const p = P.find(q => q.label === face.getAttribute('aria-label'));
    if (!p) continue;
    const k = face.closest('.knob');
    k.dataset.key = p.key;
    if (p.accent) k.classList.add('accent');
    const sub = document.createElement('div'); sub.className = 'knob-sub'; sub.textContent = p.sub;
    k.querySelector('.knob-label').after(sub);
    // the plug-in's knob (source/PluginEditor.cpp, KnobLook): eleven ticks round a flat black cap, and a ring inside it.
    // Its cap is 27 px in radius; the shared knob's is 30, so its 5-9 px ticks and 6 px ring inset scale by 30 / 27.
    const svg = face.querySelector('svg'), ptr = svg && svg.querySelector('.k-ptr');
    if (!ptr) continue;
    const c = svg.viewBox.baseVal.width / 2, r = 30, s = r / 27;
    let d = '';
    for (let t = 0; t <= 10; t++) {
      const a = (-135 + 27 * t) * Math.PI / 180, x = Math.sin(a), y = -Math.cos(a);
      d += `M${(c + x * (r + 5 * s)).toFixed(2)} ${(c + y * (r + 5 * s)).toFixed(2)}L${(c + x * (r + 9 * s)).toFixed(2)} ${(c + y * (r + 9 * s)).toFixed(2)}`;
    }
    svg.insertBefore(svgEl('path', { d, class: 'k-ticks' }), svg.firstChild);
    svg.insertBefore(svgEl('circle', { cx: c, cy: c, r: (r - 6 * s).toFixed(2), class: 'k-ring' }), ptr);
  }
  // the header band: the wordmark on the left, the model line and the draft line on the right, the orange bar at the end
  const head = root.querySelector('.phead'), mark = root.querySelector('.phead .mark'), cap = root.querySelector('.pfoot .cap'), jewel = root.querySelector('.phead .jewel');
  if (head && mark) {
    const side = document.createElement('div'); side.className = 'side';
    const tag = mark.querySelector('.tag'); if (tag) side.append(tag);
    if (cap) { cap.classList.add('draft'); side.append(cap); }
    head.append(side);
    if (jewel) head.append(jewel);
  }
  const sw = root.querySelector('.phead .sw'), rows = root.querySelector('.rows');
  if (sw && rows) { sw.classList.add('switches'); rows.after(sw); }
  const help = root.querySelector('.help');
  const show = t => { help.textContent = t || amp.idleHelp; help.classList.toggle('on', !!t); };
  for (const b of root.querySelectorAll('.toggle')) {
    const p = P.find(q => q.label === b.getAttribute('aria-label'));
    if (!p) continue;
    b.dataset.key = p.key;
    const s = document.createElement('span'); s.className = 'sub'; s.textContent = p.sub; b.append(s);
    if (p.key !== 'output') continue;
    // REC and AMP: one choice, two switches (REC on = AMP off); the original toggle stays as AMP
    const rec = document.createElement('button');
    rec.type = 'button'; rec.className = 'toggle rec'; rec.setAttribute('aria-label', 'REC');
    rec.innerHTML = '<span class="dot"></span><span class="t">REC</span><span class="sub">analog cab</span>';
    const draw = () => { const on = player.values.output < 0.5; rec.classList.toggle('on', on); rec.setAttribute('aria-pressed', String(on)); };
    rec.addEventListener('click', () => { player.set('output', 0); draw(); });
    // AMP only switches AMP on (as the plug-in's does), instead of the shared toggle's on/off
    b.addEventListener('click', e => { e.stopImmediatePropagation(); player.set('output', 1); draw(); }, true);
    for (const ev of ['pointerenter', 'focus']) rec.addEventListener(ev, () => show(p.helpRec));
    for (const ev of ['pointerleave', 'blur']) rec.addEventListener(ev, () => show(null));
    b.before(rec);
    root.addEventListener('settings', draw);   // a link opened in place
    draw();
  }
  for (const el of root.querySelectorAll('.knob-face, .toggle'))
    for (const ev of ['pointerenter', 'focus']) el.addEventListener(ev, () => help.classList.add('on'));
  for (const el of root.querySelectorAll('.knob-face, .toggle'))
    for (const ev of ['pointerleave', 'blur']) el.addEventListener(ev, () => help.classList.remove('on'));
  // no presets in the plug-in: no preset menu
  if (!(amp.presets || []).length) { const ps = root.querySelector('select[aria-label="Preset"]'); if (ps) ps.classList.add('hide'); }
  root.classList.add('decorated');
}
