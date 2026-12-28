"""flt3.py FILE T: s12/flt2.py on the final tree (R161): a DC fault from T; the FETs' event, the TVS against its Fig. 1 at 70 C, its clamp"""
import sys, os, numpy as np
sys.path.insert(0, os.path.expandvars('$UH20_WORK/m050/tree/hardware/spice')); import spk_switch, supply
f, T = sys.argv[1], float(sys.argv[2]); names = "g s out spk isp t1 t2 prc gb3 prqbb rp rn".split()
D = np.loadtxt(f); t = D[:, 0]; z = {n: D[:, i + 1] for i, n in enumerate(names)}; k = t >= T
RT = float(spk_switch.tvs_model(spk_switch.tvs_for(supply.RAIL_HI))[1]); first = lambda m: (t[k & m][0] - T) * 1e3 if (k & m).any() else np.nan
i = z['isp']; vgs = z['g'] - z['s']; itv = (z['t1'] - z['t2']) / RT; ipk = np.abs(i[k & (t < T + .3)]).max()
g45, g1 = first(vgs < 4.5), first(vgs < 1); ts = first((t > T + g45 / 1e3) & (np.abs(i) < .1 * ipk)); m = k & (t < T + (g1 + 60) / 1e3); tt = t[m]; vds = z['out'][m] - z['spk'][m]
ifet = i[m] + z['spk'][m] / 470. + z['spk'][m] / 20.1e3 - itv[m]; pf = vds * ifet; pk = pf.max(); E = np.trapezoid(pf, tt); kk = np.nonzero(pf > pk / 10)[0]; tp = tt[kk[-1]] - tt[kk[0]]
r = max(abs(ifet[q]) / spk_switch.soa_i(max(abs(vds[q]), 1.), tp) for q in range(kk[0], kk[-1] + 1)); p = np.abs(vds * itv[m]); h = 1e-6; tu = np.arange(tt[0], tt[-1], h); pu = np.interp(tu, tt, p); cs = np.concatenate([[0], np.cumsum(pu) * h]); w0 = (0, 0, 0)
for w in np.logspace(-5, -2, 31):
    n = int(round(w / h)); pm = float(((cs[n:] - cs[:-n]) / (n * h)).max()); rt = spk_switch.interp(spk_switch.TVS_PPPM, w, log=True) * spk_switch.interp(spk_switch.TVS_DERATE, 70)
    if pm / rt > w0[0]: w0 = (pm / rt, w, pm)
print(f"{os.path.basename(os.path.dirname(f))}: trip +{first(z['prqbb'] < .45):.1f} ms, VGS < 4.5 V +{g45:.1f}, < 1 V +{g1:.1f}; speaker {ipk:.2f} A, under 10 % +{ts:.1f} ms; across the switch at most {np.abs(vds).max():.1f} V; "
      f"FETs {E * 1e3:.1f} mJ, {pk:.0f} W peak, safe-area margin {1 / r:.2f}; TVS {np.trapezoid(p, tt) * 1e3:.0f} mJ, {p.max():.0f} W and {np.abs(itv[m]).max():.2f} A peak, worst window {w0[2]:.0f} W over {w0[1] * 1e3:.2f} ms = {100 * w0[0]:.0f} % of its rating at 70 C")
