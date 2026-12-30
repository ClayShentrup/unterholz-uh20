"""check 2: jack-to-gate response (humbucker, humbucker on 1 nF, open jack), no clamp / clamps to the rails / guarded
SPDX-License-Identifier: AGPL-3.0-or-later"""
import numpy as np, g
SRC = {"humbucker": "VIN pk 0 DC 0 AC 1\nRPK pk pk1 8.2k\nLPK pk1 in 4.4\nCPK in 0 470p",
       "hb+1nF cable": "VIN pk 0 DC 0 AC 1\nRPK pk pk1 8.2k\nLPK pk1 in 4.4\nCPK in 0 470p\nCCAB in 0 1n",
       "open (1 A into jack)": "IIN 0 in DC 0 AC 1"}
AN = ".control\nac dec 200 10 100Meg\nwrdata @OUT@ vm(g1) vm(gin)\n.endc"
for s, txt in SRC.items():
    R = {}
    for c in ("none", "plain", "guard"):
        a = g.run(g.net(c, txt, AN), [], "ac"); f = a[:, 0]; R[c] = (f, 20 * np.log10(a[:, 1]))
    f = R["none"][0]
    for c in ("plain", "guard"):
        dv = R[c][1] - R["plain"][1] if c == "guard" else R[c][1] - R["none"][1]
    print(f"\n{s}:")
    for c in ("none", "plain", "guard"):
        f, m = R[c]; au = f < 20000; i = int(np.argmax(m * 1)); ia = int(np.argmax(np.where(au, m, -1e9)))
        hi = f > 20000; ih = int(np.argmax(np.where(hi, m, -1e9)))
        print(f"  {c:6s}: audio peak {m[ia]:7.2f} dB at {f[ia]:8.0f} Hz | above 20 kHz max {m[ih]:7.2f} dB at {f[ih]/1e6:8.3f} MHz | at 1 kHz {np.interp(1000, f, m):7.3f}")
    fg, mg = R["guard"]; fp, mp = R["plain"]
    d = mg - np.interp(fg, fp, mp); print(f"  guard - plain: audio {d[fg < 20000].min():+.3f}..{d[fg < 20000].max():+.3f} dB; 20k-1M {d[(fg>2e4)&(fg<1e6)].min():+.3f}..{d[(fg>2e4)&(fg<1e6)].max():+.3f}; 1M-100M max {d[fg>1e6].max():+.2f}")
