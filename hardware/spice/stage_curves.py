"""stage_curves.py [LIB_A] [LIB_B]: the UH-20's J201 stages' transfer curves in ngspice with two J201 model cards, to show that a
model change leaves the voicing where it was.

For each stage (Q1, the Drive stage, Q2, Q3, the long-tailed pair) it sweeps the gate in ngspice and prints:
- the quiescent drain voltage and the small-signal gain at rest with each card;
- the fast transfer curve (the bypass capacitors hold the source at its rest voltage, as they do at audio rates): the drain
  voltage against the gate over the stage's whole swing, from cut-off to the gate conducting; its largest difference (mV) and the
  rms difference as a share of the swing;
- the same for the static (DC) curve, with the whole source resistance in circuit.
And the device itself: id(vgs) at vds = 5 V and its gm, over -1 to +0.3 V, in the square-law region and below Vto.

Defaults: LIB_A = j201_level1.lib (the vendor's level-1 card, v0.1-v0.4.1), LIB_B = j201_ps.lib (the smooth-cutoff J201 the engine
uses since v0.5; its J201X subcircuit, which keeps the vendor gate junctions)."""
import os, subprocess, sys, tempfile
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))

# (name, Rd, Vdd, unbypassed source R, bypassed source R (0: none), gate sweep low/high)
STAGES = [("Q1 (68k, 3.3k + 1.5k||0.68u)", 68e3, 18, 3.3e3, 1.5e3, -2.5, 0.8),
          ("Drive (68k, 1.5k||0.68u)", 68e3, 18, 0.0, 1.5e3, -1.5, 0.8),
          ("Q2 (47k, 2.2k||22u)", 47e3, 18, 0.0, 2.2e3, -1.5, 0.8),
          ("Q3 (47k, 2.2k||22u)", 47e3, 18, 0.0, 2.2e3, -1.5, 0.8)]

def dev(lib):   # the element for a card (LIB or LIB:SUBCKT): the named subcircuit, else J201MX / J201X where the card has them, else J201
    if ":" in lib: return ("X", lib.split(":")[1])
    t = open(lib).read()
    return ("X", "J201MX") if "J201MX" in t else (("X", "J201X") if "J201X" in t else ("J", "J201"))
def run(net, lib):
    x, m = dev(lib); net = net.replace(".include " + lib, ".include " + lib.split(":")[0]); lib = lib.split(":")[0]
    net = net.replace("J1 ", x + "1 ").replace("JA ", x + "A ").replace("JB ", x + "B ").replace(" J201\n", " " + m + "\n")
    d = tempfile.mkdtemp(); cir, out = os.path.join(d, "s.cir"), os.path.join(d, "s.txt")
    open(cir, "w").write(net.replace("OUT", out)); ngrun.run(cir, text=False)
    a = np.loadtxt(out); return a

def op_source(lib, rd, vdd, ru, rb):   # the rest voltages (gate at 0, capacitors open)
    rs = ru + rb
    a = run(f""".include {lib}
VDD dd 0 {vdd}
VG g 0 0
J1 d g s J201
RD dd d {rd}
RS s 0 {rs}
.dc VG 0 0 1
.control
run
wrdata OUT v(s) v(d)
.endc
.end
""", lib)
    vs, vd = a[1], a[3]
    return vs, vd, vs * rb / rs if rs > 0 else 0   # source, drain, the bypass node

def curve(lib, rd, vdd, ru, rb, lo, hi, fast):
    vs, vd, vb = op_source(lib, rd, vdd, ru, rb)
    if fast:   # the bypass capacitor holds its node at rest
        src = f"RSU s m {ru if ru > 0 else 1e-3}\nVB m 0 {vb}" if rb > 0 else f"RSU s 0 {ru}"
        g0 = 0.0
    else:
        src = f"RSU s m {ru if ru > 0 else 1e-3}\nRSB m 0 {rb}" if rb > 0 else f"RSU s 0 {ru}"
        g0 = 0.0
    # the gate driven through 1 ohm so the junction's conduction (gate above the source) shows as it would from a stiff source
    a = run(f""".include {lib}
VDD dd 0 {vdd}
VG gi 0 0
RG gi g 1
J1 d g s J201
RD dd d {rd}
{src}
.dc VG {lo} {hi} 0.0005
.control
run
wrdata OUT v(d)
.endc
.end
""", lib)
    return a[:, 0] + g0, a[:, 1], vd

def pair(lib):
    a = run(f""".include {lib}
VP vp 0 15
VN vn 0 -15
VG g1 0 0
JA pa g1 tail J201
JB pb 0 tail J201
RDA vp pa 22k
RDB vp pb 22k
RTL tail vn 30k
.dc VG -1.2 1.2 0.0005
.control
run
wrdata OUT v(pb)
.endc
.end
""", lib)
    return a[:, 0], a[:, 1]

def device(lib):
    a = run(f""".include {lib}
VD d 0 5
VG g 0 0
J1 d g 0 J201
.dc VG -1.0 0.3 0.0005
.control
run
wrdata OUT -i(VD)
.endc
.end
""", lib)
    return a[:, 0], a[:, 1]

def compare(name, x, ya, yb, qa=None, qb=None):
    d = yb - ya; sw = np.ptp(ya); i0 = int(np.argmin(np.abs(x)))
    ga = np.gradient(ya, x)[i0]; gb = np.gradient(yb, x)[i0]
    q = f", rest drain {qa:.3f} / {qb:.3f} V" if qa is not None else ""
    print(f"  {name:34s} max {1e3 * np.max(np.abs(d)):7.2f} mV, rms {100 * np.sqrt(np.mean(d ** 2)) / sw:6.3f}% of the {sw:.2f} V swing, "
          f"gain at rest {ga:+.3f} / {gb:+.3f} ({20 * np.log10(abs(gb / ga)):+.3f} dB){q}")
    return np.max(np.abs(d)), np.sqrt(np.mean(d ** 2)) / sw

if __name__ == "__main__":
    A = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(H, "j201_level1.lib")
    B = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(H, "j201_ps.lib")   # J201MX; "j201_ps.lib:J201X" for the Z = 0.01 knee
    print(f"A = {os.path.basename(A)}, B = {os.path.basename(B)}")
    worst = 0.0
    for fast in (True, False):
        print("fast transfer (bypass capacitors hold the source at rest):" if fast else "static (DC) transfer, the whole source resistance:")
        for nm, rd, vdd, ru, rb, lo, hi in STAGES:
            if not fast and rb == 0: continue
            x, ya, qa = curve(A, rd, vdd, ru, rb, lo, hi, fast); _, yb, qb = curve(B, rd, vdd, ru, rb, lo, hi, fast)
            worst = max(worst, compare(nm, x, ya, yb, qa, qb)[1])
    x, ya = pair(A); _, yb = pair(B)
    print("long-tailed pair (22k drains, 30k tail, +/-15 V; drain B against gate A):"); worst = max(worst, compare("pair", x, ya, yb)[1])
    x, ia = device(A); _, ib = device(B)
    print("the device, vds = 5 V:")
    for v in (-0.9, -0.7, -0.6, -0.58, -0.55, -0.5, -0.4, -0.2, 0.0):
        k = int(np.argmin(np.abs(x - v))); gma = np.gradient(ia, x)[k]; gmb = np.gradient(ib, x)[k]
        print(f"  vgs {v:+.2f} V: id {ia[k]:.4e} / {ib[k]:.4e} A, gm {gma:.4e} / {gmb:.4e} S")
    print(f"worst rms difference, all curves: {100 * worst:.3f}% of swing")
