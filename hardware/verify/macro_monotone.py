"""macro_monotone.py: every behavioural block's output must be monotone in its input at every supply span (the lead, 2026-12-15, after
Rickhouse found OPAMPX's swing limits crossing below dhi + dlo of span: a negative-slope clamp, regenerative, ngspice's timestep
collapses). For each block, DC: the supplies at each span from 0 to full (symmetric, + alone, - alone), the input swept across its
working range, the output (or the comparator's sink current) read; FAIL where it falls by more than 1e-6 of its range as the input rises,
or where ngspice gives no solution.

The method is Rickhouse's self-check (its OPAMPX finding, 2026-12-15): a negative slope anywhere in a block's transfer is a loop gain
of the wrong sign for any feedback around it, which ngspice meets as a timestep collapse. A fall is reported, not excused: where it is
the real part's own behaviour (the LM393B's older die with both inputs above its range, TI SNOAA35F 6.8 / table 3-1), the report says
so in DESIGN.md, and whether any loop closes around it.

rhythm.opamp has fixed rails (its swing is a constant): the span sweep does not reach it, and its row checks its input alone.

usage: macro_monotone.py [TREE] [vendor=DIR]   (TREE: the repo, default this file's; vendor=: a directory holding TI's cards
lm2903b.lib / lm2903b_vendor.lib / lm4040.lib / lm4040_vendor.lib, run with ngbehavior=psa; the repo carries no vendor files)"""
import sys, os, subprocess, numpy as np
import scratch
pos = [a for a in sys.argv[1:] if '=' not in a]; opts = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
TREE = os.path.abspath(pos[0]) if pos else os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
TMP = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'macro_monotone'); os.makedirs(TMP, exist_ok=True)
SP = os.path.join(TREE, 'hardware/spice'); sys.path.insert(0, SP); os.chdir(SP)
import supply, rhythm
SPANS = [0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0, 1.4, 1.7, 2.0, 2.5, 3, 4, 5, 6, 8, 10, 15, 20, 30]
def rails(mode, full):   # B-sources from the span node s
    # the span node s runs 0..30; the span itself is s x full / 30 (sym: half each side; pos / neg: one rail only, the other at 0)
    if mode == 'sym': return f"BVC vcc 0 V=V(s)*{full / 60:g}\nBVE vee 0 V=-V(s)*{full / 60:g}"
    if mode == 'pos': return f"BVC vcc 0 V=V(s)*{full / 30:g}\nBVE vee 0 V=0"
    return f"BVC vcc 0 V=0\nBVE vee 0 V=-V(s)*{full / 30:g}"
# each block: (name, models/includes, instance text using inp / vcc / vee, what to read, input sweep (lo, hi, step), full span V, vendor?)
def blocks():
    ox = f".include {SP}/uh20_opamps.lib"
    b = [("OPAMPX OPA2134 (B3's inverter SHQ)", ox, "X1 inp 0 out vcc vee OPA2134\nRL out 0 10k", "v(out)", (-0.05, 0.05, 2e-4), 30, 0),
         ("OPAMPX OPA2140X (Clip's makeup)", ox, "X1 inp 0 out vcc vee OPA2140X\nRL out 0 10k", "v(out)", (-0.05, 0.05, 2e-4), 30, 0),
         ("OPAMPX OPA197X (the servo's F buffer)", ox, "X1 inp 0 out vcc vee OPA197X\nRL out 0 10k", "v(out)", (-0.05, 0.05, 2e-4), 30, 0),
         ("supply.py OPA (OPA197-class, the supply's error amps)", supply.MODELS, "X1 inp 0 vcc vee out OPA\nRL out 0 10k", "v(out)", (-0.05, 0.05, 2e-4), 30, 0),
         ("rhythm.opamp (round-6 macro: the integrator DCS, LT1012; fixed rails +/-13 V)", "",
          rhythm.opamp("DCS", "inp", "0", "out", rhythm.aol.GBW(0.8e6, "LT1012"), 0.2e6, -13.0, 13.0, 0.25) + "\nRL out 0 10k", "v(out)", (-0.05, 0.05, 2e-4), 30, 0),
         ("supply.lm3886_live (the LM3886 on its reservoirs, unmuted)", "", supply.lm3886_live("inp", "0", mute=False).replace("V(rp)", "V(vcc)").replace("V(rn)", "V(vee)") + "RL out 0 8",
          "v(out)", (-0.05, 0.05, 2e-4), 59, 0),
         ("LM393BX und=0 (detector window, sink current vs inn - inp)", supply.PROTECT_MODELS, "X1 0 inp vcc vee out LM393BX\nVO out 0 DC 0", "-i(VO)", (-0.02, 0.02, 1e-4), 30, 0),
         ("LM393BX und=1", supply.PROTECT_MODELS, "X1 0 inp vcc vee out LM393BX und=1\nVO out 0 DC 0", "-i(VO)", (-0.02, 0.02, 1e-4), 30, 0),
         ("LM4040X25 (current vs voltage, + reference from vcc through 1.5k)", supply.PROTECT_MODELS, "RR vcc k 1.5k\nX1 k 0 LM4040X25\nBIN inp2 0 V=V(inp)", "i(VK)", None, 30, 0)]
    if 'vendor' in opts:
        R = os.path.abspath(os.path.expanduser(opts['vendor']))
        b += [("TI LM2903B card (vendor, psa)", f".include {R}/lm2903b.lib", "X1 0 inp vcc vee out LM2903B\nVO out 0 DC 0", "-i(VO)", (-0.02, 0.02, 1e-4), 30, 1),
              ("TI LM2903B card as downloaded (vendor, psa)", f".include {R}/lm2903b_vendor.lib", "X1 0 inp vcc vee out LM2903B\nVO out 0 DC 0", "-i(VO)", (-0.02, 0.02, 1e-4), 30, 1),
              ("TI LM4040-N card, E_Estart edit (vendor, psa; + reference from vcc through 1.5k)", f".include {R}/lm4040.lib", "RR vcc k 1.5k\nX1 k 0 LM4040_NC2P5", "i(VK)", None, 30, 1),
              ("TI LM4040-N card as downloaded (vendor, psa)", f".include {R}/lm4040_vendor.lib", "RR vcc k 1.5k\nX1 k 0 LM4040_NC2P5", "i(VK)", None, 30, 1)]
    return b
def run(name, mods, inst, rd, sw, full, vendor, mode):
    d = scratch.folder(dir=TMP)
    if vendor: open(os.path.join(d, '.spiceinit'), 'w').write('set ngbehavior=psa\n')
    if sw is None:   # the reference: sweep the span itself, read the reference's current through VK
        inst = inst.replace("X1 k 0", "VK k k2 0\nX1 k2 0")
        net = f"* mono\n{mods}\nVS s 0 DC 0\nVIN inp 0 DC 0\n{rails(mode, full)}\n{inst}\n.options gmin=1e-12 reltol=1e-7 vntol=1e-10 abstol=1e-15 itl1=1000\n.control\ndc VS 0 30 0.01\nwrdata {d}/o.txt {rd}\n.endc\n.end\n"
        open(os.path.join(d, 'm.cir'), 'w').write(net); subprocess.run(['nice', '-n', '10', 'ngspice', '-b', 'm.cir'], cwd=d, capture_output=True, text=True)
        try: a = np.loadtxt(f"{d}/o.txt")
        except Exception: return [(None, 'no solution')]
        y = a[:, 1]; dy = np.diff(y); bad = dy < -1e-6 * (np.ptp(y) + 1e-12)
        return [(None, 'ok' if not bad.any() else f"falls at span {a[np.argmax(bad), 0] * full / 30:.3g} V")]
    lo, hi, st = sw; res = []
    ctl = "".join(f"alter VS dc={s:g}\ndc VIN {lo:g} {hi:g} {st:g}\nwrdata {d}/o_{k}.txt {rd}\n" for k, s in enumerate(SPANS))
    net = f"* mono\n{mods}\nVS s 0 DC 0\nVIN inp 0 DC 0\n{rails(mode, full)}\n{inst}\n.options gmin=1e-12 reltol=1e-7 vntol=1e-10 abstol=1e-15 itl1=1000\n.control\n{ctl}.endc\n.end\n"
    open(os.path.join(d, 'm.cir'), 'w').write(net); subprocess.run(['nice', '-n', '10', 'ngspice', '-b', 'm.cir'], cwd=d, capture_output=True, text=True)
    for k, s in enumerate(SPANS):
        span = s * full / 30
        try: a = np.loadtxt(f"{d}/o_{k}.txt")
        except Exception: res.append((span, 'no solution')); continue
        if a.ndim < 2 or len(a) < int((hi - lo) / st * 0.9): res.append((span, f'incomplete ({len(a)} points)')); continue
        y = a[:, 1]; dy = np.diff(y); tol = max(1e-6 * np.ptp(y), ATOL[rd])
        bad = dy < -tol
        if bad.any(): res.append((span, f"FALLS by {-dy.min():.3g} at input {a[np.argmax(dy < -tol), 0]:+.4g} V"))
    return res or [(None, 'ok')]
ATOL = {'v(out)': 1e-6, '-i(VO)': 1e-10}   # with reltol 1e-7 the DC solutions are good to about 1.5 uV at 15 V: falls under 1 uV (0.1 nA) are the solver's
fails = 0
for blk in blocks():
    for mode in ('sym', 'pos', 'neg'):
        r = run(*blk, mode)
        bad = [x for x in r if x[1] not in ('ok',)]
        print(f"{blk[0]:70s} {mode}: " + ("monotone at every span" if not bad else "; ".join(f"span {s if s is None else round(s, 3)}: {m}" for s, m in bad[:6])))
        fails += bool(bad)
print(f"macro_monotone: {fails} FAIL")
sys.exit(1 if fails else 0)
