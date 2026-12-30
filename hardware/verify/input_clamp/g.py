"""SPDX-License-Identifier: AGPL-3.0-or-later
g.py: the input section standalone (fix05 rhythm.py's lines: jack, CJK, CIN, RINB, RPI, the OPA1655 macro, RIN, Q1 and its source
network) with the clamps: none / plain (BAV199 bin to +/-15 V) / guard (BAV199 antiparallel bin<->grd, grd fed from the follower's
output through RGD, BAV99 from grd to the rails). The OPA1655's own input ESD diodes to its rails are included (bpi), and the op-amp's
output current is read through VOUT."""
import os, re, subprocess, tempfile, numpy as np
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spice")); import rhythm
OP = rhythm.opamp("BUFI", "bpi", "V(gin)", "gin", rhythm.aol.gbw(rhythm.OPA1655), rhythm.OPA1655["sr"], -13.5, 13.5, 0.5, rhythm.srail("V(bpi)", -13.5, 13.5, 0.5), {}).replace("BBUFI gin 0 V=", "BBUFI gox 0 V=")
LIB = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spice", "j201_ps.lib"))
MODELS = (f""".include {LIB}
* BAV199 (Nexperia): VF max 0.9 V @ 1 mA, 1.0 @ 10 mA, 1.1 @ 50 mA (N, IS, RS fitted to the maxima); Cd 2 pF; trr 3 us max (TT)
.model BAV199 D(IS=9.6e-13 N=1.68 RS=0.6 CJO=2p M=0.33 VJ=0.7 TT=2u BV=85 IBV=1u)
* BAV99 (onsemi BAV99LT1): VF max 715 mV @ 1 mA, 855 @ 10 mA, 1 V @ 50 mA, 1.25 @ 150 mA; Cd 1.5 pF; trr 6 ns
.model BAV99 D(IS=7.9e-9 N=2.36 RS=1.5 CJO=1.5p M=0.33 VJ=0.7 TT=6n BV=100 IBV=1u)
* the op-amp's own input protection diodes to its supplies (conducting about 0.6 V past a rail)
.model ESDI D(IS=1e-14 N=1 RS=5)
""")
def net(clamp, src, analysis, rgd=1000, rpi=220, cjk=22e-12, extra=""):
    cl = {"none": "",
          "plain": "DP1 bin vp BAV199\nDP2 vn bin BAV199\n",
          "guard": f"DG1 grd bin BAV199\nDG2 bin grd BAV199\nRGD gin grd {rgd:g}\nDB1 grd vp BAV99\nDB2 vn grd BAV99\n"}[clamp]
    return f"""* input section, clamp {clamp}
{MODELS}
VDD dd 0 DC 18
VP vp 0 DC 15
VN vn 0 DC -15
{src}
RJK in 0 2.2Meg
CJK in 0 {cjk:g}
CIN in bin 100n
RINB bin 0 1Meg
RPI bin bpi {rpi:g}
DE1 bpi vp ESDI
DE2 vn bpi ESDI
{cl}{OP}
VOUT gox gin 0
RIN gin g1 100
X1 d1 g1 s1 J201MX
RD1 dd d1 68k
RS1 s1 m1 3.3k
RS1B m1 0 1.5k
CS1 m1 0 0.68u
CS1T m1 tfb 22u
RS1T tfb 0 100k
{extra}
{analysis}
.end
"""
def run(text, vecs, tag="g"):
    d = tempfile.mkdtemp(prefix="uh20_clamp_" + tag + "_"); f = os.path.join(d, "n.cir"); o = os.path.join(d, "o.txt")
    text = text.replace("@OUT@", o).replace("@VECS@", " ".join(vecs)); open(f, "w").write(text)
    r = ngrun.run(f)
    if not os.path.exists(o): raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    a = np.loadtxt(o); return a
