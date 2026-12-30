"""opamp_swing.py LABEL [k=v...] [tree=PATH]: the op-amp swing audit (kept beside opamp_headroom.py, which runs the limiter's makeup over
the whole stress set on the engine). The Red Rocks riff, its loudest 2.4 s, +12 dB (GAIN_DB), through the tree's netlist (netlist_run) at
the given knobs (default every knob at 10); every behavioural op-amp output (B<NAME> node 0 V=softrail(...)) recorded; per op-amp: its
peak excursion against its rails' knee (hi-knee / lo+knee), the share of time past the knee, and the margin to it. EXTRA="node ..." adds
nodes read for their range only. Writes LABEL.json beside its work files (OUT, default a temporary directory). About a minute of
ngspice per second of audio.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, subprocess, numpy as np, soundfile as sf
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
LAB = sys.argv[1]; KV = dict(a.split("=", 1) for a in sys.argv[2:])
TREE = os.path.abspath(os.path.expanduser(KV.pop("tree", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))))
sys.path.insert(0, os.path.join(TREE, "hardware", "spice")); os.chdir(os.path.join(TREE, "hardware", "spice")); import rhythm
x, sr = sf.read(os.path.join(TREE, "tests/reference/signals/red-rocks-riff.flac")); x = x.mean(1) if x.ndim > 1 else x
W = int(2.4 * sr); e = np.convolve(x ** 2, np.ones(W) / W, "valid"); i0 = int(np.argmax(e)); GDB = float(os.environ.get("GAIN_DB", "12")); seg = x[i0:i0 + W] * 10 ** (GDB / 20)
D = scratch.folder(prefix=f"opamp_swing_{LAB}_", dir=os.environ.get("OUT")); raw = os.path.join(D, "x.f32"); seg.astype("<f4").tofile(raw)
kn = dict(volume=10, treble=10, middle=10, bass=10, presence=10, jubilee=10, master=10, drive=10, sag=10, bright=0, shift=0)
kn.update({k: float(v) for k, v in KV.items()}); TE = len(seg) / sr
kn.update(pwl=raw, pwl_rate=float(sr), tend=TE, tstart=0.0, pwl_inc=os.path.join(D, "pwl.txt"))
n = rhythm.netlist_run(1.0, kn, os.path.join(D, "s.txt"))
ops = []
for m in re.finditer(r"^B(\w+) (\w+) 0 V=\(\(V\(x\w+\)\) > \(([-\d.e]+)\) \? \(([-\d.e]+)\)-([\d.e]+)\*exp.*?: \(\(V\(x\w+\)\) < \(([-\d.e]+)\) \? \(([-\d.e]+)\)", n, re.M):
    ops.append(dict(name=m.group(1), node=m.group(2), hik=float(m.group(3)), hi=float(m.group(4)), lok=float(m.group(6)), lo=float(m.group(7))))
have = {o["node"] for o in ops}
for nm, nd in (("CL", "co"), ("MKF", "mkf"), ("MK", "mko")):   # the Clip drive amp and the makeup stage: +/-13.5 V, knee 13 (their own clamp form)
    if re.search(rf"^B{nm} {nd} 0 V=", n, re.M) and nd not in have: ops.append(dict(name=nm, node=nd, hik=13.0, hi=13.5, lok=-13.0, lo=-13.5))
for nm, nd in (("REF", "b1c"), ("BLD", "bdx"), ("LVC", "lvc"), ("REC", "lrc"), ("LSB", "lsm")):   # unclamped behavioural outputs: range only
    if re.search(rf"^B{nm} {nd} 0 V=", n, re.M): ops.append(dict(name=nm + "*", node=nd, hik=1e9, hi=1e9, lok=-1e9, lo=-1e9))
for nd in os.environ.get("EXTRA", "").split():
    ops.append(dict(name="node", node=nd, hik=1e9, hi=1e9, lok=-1e9, lo=-1e9))
f = os.path.join(D, "o"); nodes = " ".join(f"v({o['node']})" for o in ops)
n = re.sub(r"\.tran [^\n]*", f".tran 5u {TE} 0 5u", n); n = re.sub(r"wrdata \S+ [^\n]*", f"wrdata {f}.dat {nodes}", n)
c = os.path.join(D, "b.cir"); open(c, "w").write(n); r = ngrun.run(c)
A = np.loadtxt(f + ".dat"); t = A[:, 0]; m = t > 0.2; res = []
print(f"{LAB}: {', '.join(f'{k}={v}' for k, v in KV.items())}; {len(ops)} op-amps; riff {GDB:+g} dB from {i0 / sr:.2f} s")
for i, o in enumerate(ops):
    v = A[m, 2 * i + 1]; past = np.mean((v > o["hik"]) | (v < o["lok"])); mx, mn = v.max(), v.min()
    row = dict(o, max=float(mx), min=float(mn), past=float(past), hm=float(o["hik"] - mx), lm=float(mn - o["lok"])); res.append(row)
    print(f"  {o['name']:7s} {o['node']:6s} {mn:+7.2f} .. {mx:+7.2f} V  rails {o['lo']:+.2f}/{o['hi']:+.2f} (knee {o['lok']:+.2f}/{o['hik']:+.2f})  margin {min(row['hm'], row['lm']):+6.2f} V  past knee {100 * past:5.2f} %{'  <-- AT RAIL' if past > 0 else ''}")
json.dump(res, open(os.path.join(D, f"{LAB}.json"), "w"), indent=1); print(f"  ({D})")
