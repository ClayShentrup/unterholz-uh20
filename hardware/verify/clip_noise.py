"""clip_noise.py: a REPORT on the speaker's idle noise from Clip, with one sanity GATE. At Clip 10 the hold (since 70a5446 at the
Q2 -> Q3 pad, R3B) lowers the signal into Q3 and the makeup stage (after SUMME, ahead of the pair) gives it back, so Q3's own noise
(its J201) rises against the signal by up to the makeup. At every clip_wide context (amp_sanity.clip_wide_contexts on the spec's
clip_character: crunch and lead with each tone knob at 0 and 10, SUMME 3, ANTRIEB 5, the hot context) and the 10 clip_character contexts the
speaker's rise from Clip 0 to Clip 10 is REPORTED (Clay, 2026-12-03: no limit; it is Q3's J201 noise made up by the makeup, largest at
quiet settings), and every Clip step's floor (0, 2.5, 5, 7.5, 10) is GATED under the amp's own all-knobs-10 Clip 0 floor (a broken
circuit, not a design trade). Exit 1 if any step's floor is above it.

ngspice .noise on rhythm.py's netlist (the macros), each context on the spec's base (the reference tone), Sag 0. Clip's parts come from
the firmware as built (hardware/verify/clip_ctl from build.sh: the laws' own hold and makeup); --tune uses a UH20_TUNE build of clip_ctl
instead, so env TRFIX / PXFIX fix the hold and the makeup at Clip 10 (experiments). The guitar: 10k + 3 H in series into the input jack (a
humbucker-class pickup; its 10k's thermal noise is the input's). ngspice models the resistors' thermal noise, the J201s' channel (thermal
and flicker, the vendor card's Kf) and the junctions' shot noise; the netlist's op-amps and gain blocks are behavioural (noiseless), so
each gets its data sheet's voltage noise as a resistor's thermal noise at its input (OPA2197 5.5 nV/rtHz, OPA2134 8, LM3886 17: its 2 uV
A-weighted), and Clip's PGA2311 gangs their output noise (20 nV/rtHz: 120 dB below 2.5 V, A-weighted) through their x4 stages; current
noise and op-amp flicker are left out. Output: the speaker (the LM3886's output), 20 Hz - 20 kHz, unweighted and A-weighted (IEC
61672); the top 3 contributors at Clip 10 (ngspice's per-device noise, A-weighted, grouped by stage).
    python3 hardware/verify/clip_noise.py [--tune] [--json PATH] [--jobs N]   (build hardware/verify/build.sh first)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, subprocess
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm
W = scratch.folder(prefix="clip_noise_")
KT4 = 4 * 1.380649e-23 * 300.15   # ngspice's 27 C
def rn(en): return en * en / KT4   # the resistor whose thermal noise is en (V/rtHz)
EN = {"OPA2197": 5.5e-9, "OPA2134": 8e-9, "LM3886": 17e-9, "PGA2311": 20e-9}
import threading
LOCK = threading.Lock()
CTL = None   # --tune: the UH20_TUNE build of clip_ctl (TRFIX / PXFIX act only with UH20_TUNE)
def build_tune():
    global CTL
    CTL = os.path.join(W, "clip_ctl_tune")
    subprocess.run(["c++", "-std=c++20", "-O2", "-DUH20_TUNE=1", f"-I{ROOT}/extern/rootstock/include", os.path.join(H, "clip_ctl.cpp"), "-o", CTL], check=True)
def clip_ctl_tune(panel):
    args = [f"{k}={float(panel[k])}" for k in ("volume", "treble", "middle", "bass", "presence", "master", "drive", "sag", "bright", "shift") if k in panel] + [f"clip={float(panel.get('jubilee', 0))}"]
    return json.loads(subprocess.run([CTL] + args, check=True, capture_output=True, text=True).stdout)
def noisy(net):
    """the netlist with the op-amps' and gain blocks' voltage noise added as resistors at their inputs"""
    extra = []
    def opamp_type(nm, line):   # the macros' GBW / slew: OPA2197 10 MHz (2 pi GBW / SR = 3.14), OPA2134 8 / 20 (2.51), LM3886 8 / 19 (2.65)
        k = float(re.search(r"tanh\(([0-9.]+)\*", line).group(1))
        return "LM3886" if abs(k - 2.6456) < 0.01 else ("OPA2134" if abs(k - 2.5133) < 0.01 else "OPA2197")
    out = []
    for line in net.splitlines():
        m = re.match(r"^B(\w+)I 0 x\1 I=(.*)tanh\(([0-9.]+)\*\(V\((\w+)\)-", line)
        if m:   # an op-amp macro: its + input V(inp) gets the noise node
            nm, inp = m.group(1), m.group(4); t = opamp_type(nm, line)
            line = line.replace(f"*(V({inp})-", f"*(V({inp})+V(nz_{nm})-", 1); extra.append(f"RNZ_{nm} nz_{nm} 0 {rn(EN[t]):.6g}")
        elif line.startswith("BCL "):   # Clip's drive: 1/4, PGA2311 channel 1, x4 (OPA2134): the PGA's and the x4's noise at its output
            en = np.hypot(4 * EN["PGA2311"], 4 * EN["OPA2134"]); line = line.replace("V=(", "V=V(nz_CL)+(", 1); extra.append(f"RNZ_CL nz_CL 0 {rn(en):.6g}")
        elif line.startswith("BREF "):  # Clip's return: the LED buffer (OPA2134) at its input; the PGA2311's channel 2, its x4 and the output stage (OPA2197, gain 2) at its output
            m2 = re.match(r"^BREF (\w+) 0 V=\(V\(cl\)-V\(vbf\)\)\*([0-9.eE+-]+)\+V\(vref\)$", line)
            g = m2.group(2); eo = np.sqrt((4 * EN["PGA2311"]) ** 2 + (4 * EN["OPA2134"]) ** 2 + (2 * EN["OPA2197"]) ** 2)
            line = f"BREF {m2.group(1)} 0 V=(V(cl)+V(nz_RFi)-V(vbf))*{g}+V(vref)+V(nz_RFo)"
            extra += [f"RNZ_RFi nz_RFi 0 {rn(EN['OPA2134']):.6g}", f"RNZ_RFo nz_RFo 0 {rn(eo):.6g}"]
        elif line.startswith("BVR "):   # the return reference's buffer (OPA2197)
            line = line.replace("V=V(vrf)", "V=V(vrf)+V(nz_VR)"); extra.append(f"RNZ_VR nz_VR 0 {rn(EN['OPA2197']):.6g}")
        elif line.startswith("BMKF "):  # the makeup's follower (OPA2134)
            line = line.replace("V(mki)", "(V(mki)+V(nz_MKF))"); extra.append(f"RNZ_MKF nz_MKF 0 {rn(EN['OPA2134']):.6g}")
        elif line.startswith("BMK "):   # the makeup's gain stage (OPA2134, non-inverting: its noise times its gain, referred to its input)
            line = line.replace("V(mkf)", "(V(mkf)+V(nz_MK))"); extra.append(f"RNZ_MK nz_MK 0 {rn(EN['OPA2134']):.6g}")
        elif line.startswith("BUPA "):  # (probe) the upstream hold's divider (5k Thevenin at most) and its follower (OPA2134), at its output
            line = line.replace("V=", "V=V(nz_UPA)+", 1); extra.append(f"RNZ_UPA nz_UPA 0 {rn(np.hypot(EN['OPA2134'], np.sqrt(KT4 * 5e3))):.6g}")
        elif line.startswith("BBLD "):  # the Drive blend (three OPA2197: two followers and the inverter): at its output
            line = line.replace("V=", "V=V(nz_BLD)+", 1); extra.append(f"RNZ_BLD nz_BLD 0 {rn(np.sqrt(3) * EN['OPA2197']):.6g}")
        out.append(line)
    for nz in ("nz_CL", "nz_RFi", "nz_VR", "nz_MKF", "nz_MK"):
        if not any(e.startswith(f"RNZ_{nz[3:]} ") for e in extra): raise SystemExit(f"clip_noise: the netlist's stage for {nz} was not found (rhythm.py changed?)")
    i = next(k for k, l in enumerate(out) if l.startswith(".tran"))
    return "\n".join(out[:i] + extra + out[i:]) + "\n"
def run(name, panel):
    """the speaker's noise spectra at panel (rhythm.py's knob names): {vector: array}, and Clip's controller outputs"""
    with LOCK:   # (rhythm.clip_ctl is swapped for --tune while the netlist is written: one thread at a time)
        orig = rhythm.clip_ctl
        if CTL: rhythm.clip_ctl = clip_ctl_tune
        try:
            ctl = rhythm.clip_ctl(panel); net = rhythm.netlist(0.1, dict(panel), os.path.join(W, name + ".txt"))
        finally: rhythm.clip_ctl = orig
    net = net.replace(re.search(r"^VIN in 0 .*$", net, re.M).group(0), "* the guitar: 10k + 3 H\nVIN pk 0 DC 0 AC 1\nRPU pk pk1 10k\nLPU pk1 in 3")
    net = noisy(net)
    raw = os.path.join(W, name + ".raw")
    net = re.sub(r"\.tran .*\n", ".noise v(out) VIN dec 40 20 20k 1\n", net)
    net = re.sub(r"\.control\nrun\n.*?\.endc", f".control\nrun\nset filetype=ascii\nsetplot noise1\nwrite {raw}\n.endc", net, flags=re.S)
    cir = os.path.join(W, name + ".cir"); open(cir, "w").write(net)
    r = ngrun.run(cir, nice=10)
    if not os.path.exists(raw): raise SystemExit(f"clip_noise: ngspice failed on {cir}\n{r.stdout[-2000:]}")
    return parse_raw(raw), ctl
def parse_raw(path):
    lines = open(path).read().splitlines(); nv = int(next(l for l in lines if l.startswith("No. Variables")).split(":")[1]); npnt = int(next(l for l in lines if l.startswith("No. Points")).split(":")[1])
    i = lines.index("Variables:"); names = [lines[i + 1 + k].split()[1] for k in range(nv)]
    j = lines.index("Values:") + 1; vals = []
    tok = " ".join(lines[j:]).split()
    k = 0
    for p in range(npnt):
        k += 1; vals.append([float(tok[k + q].split(",")[0]) for q in range(nv)]); k += nv
    a = np.array(vals); return {n: a[:, q] for q, n in enumerate(names)}
def aweight(f):
    f2 = f * f; ra = 12194.0 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2))
    return ra * 10 ** (2.0 / 20)   # 0 dB at 1 kHz
def integ(f, s, w=None):
    """rms of a density s (V/rtHz) over f, weighted by w (amplitude)"""
    p = s * s * (w * w if w is not None else 1); return np.sqrt((np.trapezoid if hasattr(np, 'trapezoid') else np.trapz)(p, f))
def dbv(x): return 20 * np.log10(x)
JF = {"x1": "Q1", "x2": "Q2", "x3": "Q3", "xa": "the pair", "xb": "the pair", "xd": "the Drive stage", "xl": "the limiter's VCR"}
def group(name):
    """a contribution's stage, from its element name"""
    n = name.replace("onoise_", "").lower()
    for pre, st in (("rnz_cl", "Clip's drive (PGA2311 ch 1 + x4)"), ("rnz_rfo", "Clip's return (PGA2311 ch 2 + x4 + output stage)"), ("rnz_rfi", "Clip's return, LED buffer"),
                    ("rnz_vr", "Clip's return reference buffer"), ("rnz_mk", "the makeup stage"), ("rnz_bld", "the Drive blend"), ("rnz_upa", "the upstream hold (probe)"), ("rnz_out", "the LM3886"),
                    ("rnz_bd2", "the pair's buffers"), ("rnz_brf", "the pair's buffers"), ("rnz_buf1", "Q1's follower"), ("rnz_buf3", "Q3's follower"),
                    ("rnz_bufd", "the Drive stage's follower"), ("rnz_shb", "the bass shelf"), ("rnz_shp", "the Presence shelf"), ("rnz_shq", "the Presence shelf"),
                    ("rnz_buft", "the bass trim's follower"), ("rnz_bufr", "the bass trim's replica"), ("rnz_blmk", "the limiter's makeup amp"), ("rpu", "the guitar (10k)")):
        if n.startswith(pre): return st
    m = re.match(r"^[jd]\.(x\w)\.", n)
    if m and m.group(1) in JF: return JF[m.group(1)] + " (J201)"
    return n.upper()
def devices(v):
    """the per-device noise vectors (not their components, which ngspice also lists as <device>_<part>)"""
    ns = set(k for k in v if k.startswith("onoise_") and k != "onoise_spectrum")
    return [k for k in ns if not any(k.startswith(o + "_") for o in ns if o != k)]
def contexts():
    """(name, knobs on the spec's base, in rhythm.py's names) for clip_wide's contexts and clip_character's"""
    sys.path.insert(0, os.path.join(ROOT, "tools")); import amp_sanity
    spec = json.load(open(os.path.join(ROOT, "tests", "sanity", "uh20.json"))); amp = amp_sanity.Amp(spec)
    cc = spec["clip_character"]; wide, _, _ = amp_sanity.clip_wide_contexts(amp, cc)
    out = [("clip_wide: " + n, kn) for n, kn, _ in wide] + [("clip_character: " + c["name"], c["knobs"]) for c in cc["contexts"]]
    def panel(kn):
        k = dict(spec.get("fixed", {})); k.update(spec["base"]); k.update(kn); k.setdefault("sag", 0)
        return {("jubilee" if a == cc.get("knob", "clip") else a): float(b) for a, b in k.items() if a not in ("output",)}
    return [(n, panel(kn)) for n, kn in out]
def one(job):
    name, pn, clip = job
    v, ctl = run(re.sub(r"\W+", "_", name)[:80] + f"_c{clip}", dict(pn, jubilee=clip))
    f = v["frequency"]; A = aweight(f); u, a = integ(f, v["onoise_spectrum"]), integ(f, v["onoise_spectrum"], A)
    con = {}
    for n in devices(v): g = group(n); con[g] = con.get(g, 0) + integ(f, v[n], A) ** 2
    top = sorted(con.items(), key=lambda kv: -kv[1])[:3]
    return dict(unweighted_dbv=dbv(u), a_dbv=dbv(a), ctl=ctl, top=[dict(stage=g, a_dbv=dbv(np.sqrt(p)), share=p / a ** 2) for g, p in top])
STEPS = (0, 2.5, 5, 7.5, 10)
def sanity_ref():
    """the amp's own hissiest Clip 0 setting (the spec's clip_noise.ceiling_knobs over its base: every knob at 10), its idle floor"""
    spec = json.load(open(os.path.join(ROOT, "tests", "sanity", "uh20.json"))); cc = spec["clip_character"]
    k = dict(spec.get("fixed", {})); k.update(spec["base"]); k.update(spec.get("clip_noise", {}).get("ceiling_knobs", {})); k.setdefault("sag", 0)
    pn = {("jubilee" if a == cc.get("knob", "clip") else a): float(b) for a, b in k.items() if a not in ("output",)}
    return pn, one(("ceiling (all knobs 10)", pn, 0))
if __name__ == "__main__":
    import argparse, time
    from concurrent.futures import ThreadPoolExecutor
    ap = argparse.ArgumentParser(); ap.add_argument("--tune", action="store_true", help="a UH20_TUNE clip_ctl: env TRFIX / PXFIX fix the hold and makeup at Clip 10")
    ap.add_argument("--json", default="clip_noise.json"); ap.add_argument("--jobs", type=int, default=1)   # (2026-12-16) was 2: one ngspice at a time unless asked
    a = ap.parse_args(); t0 = time.time()
    if a.tune: build_tune()
    else:
        sys.path.insert(0, os.path.join(ROOT, "tools")); from check_fresh import assert_fresh; assert_fresh(os.path.join(H, "clip_ctl"))
    cx = contexts(); jobs = [(n, pn, c) for n, pn in cx for c in STEPS]
    with ThreadPoolExecutor(a.jobs) as ex: res = dict(zip([(j[0], j[2]) for j in jobs], ex.map(one, jobs)))
    refpn, ref = sanity_ref(); ceil = ref["a_dbv"]
    print(f"== Clip's idle noise at the speaker (ngspice .noise, the guitar 10k + 3 H, op-amp voltage noise added), 20 Hz - 20 kHz;"
          f" {'TUNE clip_ctl (TRFIX ' + os.environ.get('TRFIX', '-') + ', PXFIX ' + os.environ.get('PXFIX', '-') + ')' if a.tune else 'the firmware as built'}")
    print(f"   REPORT: the rise from Clip 0 to 10 (Clay, 2026-12-03: no limit on it). GATE (a broken circuit, not a design trade): no Clip step's"
          f" floor above the amp's own all-knobs-10 Clip 0 floor, {ceil:.1f} dBV A")
    print(f"   {'context':58s} {'floor dBV A at Clip ' + '/'.join(f'{c:g}' for c in STEPS):>40s} {'rise A':>7s}  Clip 10's top 3 (A)")
    rows, bad = [], []
    for n, pn in cx:
        fl = [res[(n, c)]["a_dbv"] for c in STEPS]; c0, c1 = res[(n, 0)], res[(n, 10)]; rise = c1["a_dbv"] - c0["a_dbv"]; ok = max(fl) <= ceil
        if not ok: bad.append(n)
        print(f"   {n[:58]:58s} {' '.join(f'{v:6.1f}' for v in fl):>40s} {rise:+7.2f}{'' if ok else ' FAIL'}  " + "; ".join(f"{t['stage']} {100 * t['share']:.0f} %" for t in c1["top"]))
        rows.append(dict(context=n, knobs=pn, floors_a_dbv=dict(zip([f"{c:g}" for c in STEPS], fl)), clip0=c0, clip10=c1,
                         rise_unweighted_db=c1["unweighted_dbv"] - c0["unweighted_dbv"], rise_a_db=rise, passed=ok))
    dt = time.time() - t0; wr = max(rows, key=lambda r: r["rise_a_db"]); wf = max(rows, key=lambda r: max(r["floors_a_dbv"].values()))
    json.dump(dict(ceiling_a_dbv=ceil, ceiling_knobs=refpn, tune=a.tune, env={k: os.environ[k] for k in ("TRFIX", "PXFIX") if k in os.environ}, seconds=dt, contexts=rows,
                   fails=bad, verdict="PASS" if not bad else "FAIL"), open(a.json, "w"), indent=1, default=float)
    print(f"   {len(cx)} contexts, {len(jobs) + 1} noise runs in {dt:.0f} s; largest rise {wr['rise_a_db']:+.2f} dB A ({wr['context']}); highest floor "
          f"{max(wf['floors_a_dbv'].values()):.1f} dBV A ({wf['context']}); " + ("PASS" if not bad else f"FAIL: {len(bad)} above the ceiling") + f"; JSON {a.json}")
    sys.exit(1 if bad else 0)
