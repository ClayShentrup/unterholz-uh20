"""The yardstick (core.py) on PRÄSENZ: pres_pots_mc.py's network and tolerances (gang A's module +/-10 %, B and C +/-20 %, the linear
tracks' +/-5 % independent linearity, gang A's smooth 5 % rms conformity, 1 % resistors, 5 % capacitors), plus rotation 0.25 % sd and
travel 266..280 deg per module (A, B, C1, C2). Conformity and linearity are read on the track (after the travel map). Rows: each gang
alone, and the shaft at its two outputs (AMP: A + B, REC: A + B + C) with one x' for the gangs together. Bands 20 Hz - 20 kHz.
    presence.py N"""
import os, sys, time
import numpy as np
import core as C
import rhythm
PR = rhythm.PRES; PC = dict(ra=46.4e3, r1=59.0e3, c=820e-12, r2=137e3, p=4.7e3); REND = PR["rend"]; ROT = C.ROT
F = (C.CENT[:, None] * 2.0 ** ((np.arange(6) - 2.5) / 18)[None, :]).ravel(); S = 2j * np.pi * F
def bands(h): p = np.abs(h) ** 2; return 10 * np.log10(p.reshape(p.shape[:-1] + (len(C.CENT), 6)).mean(-1))
def ta(x): return np.array([rhythm.presence_track_a(v) for v in np.atleast_1d(x)])
AT, BCT = float(os.environ.get('PRES_A_TOL', 0.10)), float(os.environ.get('PRES_BC_TOL', 0.20))   # gang A's total, B's and C's (uniform)
LIN = float(os.environ.get('PRES_LIN', 0.05))        # B's and C's independent linearity (P11 J145: 0.02, J123: 0.03)
RT = float(os.environ.get("PRES_R_TOL", 0.01)); CT = float(os.environ.get("PRES_C_TOL", 0.05)); FIXNOM = os.environ.get('PRES_FIXED_NOM') == '1'      # the 1 % resistors and 5 % capacitors at nominal (pots as drawn)
TAX = np.linspace(0, 1, 4001); TAY = ta(TAX)
GP = np.linspace(0, 1, 1001 if C.CONF_MODE else 41); TAG = ta(GP)   # the bound table's points (0.1 % of travel)
def track_a(u): return np.interp(u, TAX, TAY)

class Unit:
    def __init__(self, rng=None):
        self.nom = rng is None; r = rng
        u = (lambda t: 1.0) if self.nom else (lambda t: 1.0 if (FIXNOM and t in (0.01, 0.05)) else 1 + r.uniform(-t, t))
        self.tau = {k: (0.0 if self.nom else C.draw_tau(r)) for k in ("A", "B", "C1", "C2")}
        self.off = {k: (0.0 if self.nom else r.normal(0, ROT) / 100) for k in ("A", "B", "C1", "C2")}
        self.kt = u(AT); self.c0 = np.zeros(3) if self.nom else r.normal(0, 1, 3); self.rs = PR["a_rs"] * u(RT); self.ca = 0.1e-6 * u(CT)
        self.b = dict(rin=PR["b_ra"] * u(RT), rf=PR["b_ra"] * u(RT), r3=PR["b_r3"] * u(RT), c=PR["b_c"] * u(CT), pt=PR["b_p"] * u(BCT), ri1=10e3 * u(RT), ri2=10e3 * u(RT))
        self.c = dict(rin=PC["ra"] * u(RT), rf=PC["ra"] * u(RT), r1=PC["r1"] * u(RT), c=PC["c"] * u(CT), r2=PC["r2"] * u(RT),
                      p1=PC["p"] * u(BCT), p2=PC["p"] * u(BCT), ri1=10e3 * u(RT), ri2=10e3 * u(RT))
        self.e = {k: (0.0 if self.nom else r.uniform(-LIN, LIN)) for k in ("B", "C1", "C2")}
        # the bound table (core.CONF_MODE set): curve_draw's units on a 0.1 % grid in place of the smooth / sine shapes (A: its
        # resistance share; B, C: the linear share a)
        self.pp = None
        if C.CONF_MODE and not self.nom:
            self.pp = {"A": C.make_unit(r, "PA", GP, TAG, (0, 1), float(TAG.max()), kind="linear", used=(GP > 0) & (GP < 1)),
                       **{k: C.make_unit(r, "P" + k, GP, GP, (0, 1), 1.0, kind="linear") for k in ("B", "C1", "C2")}}   # curve_draw's units
    def pos(self, k, x): return np.clip(C.track_pos(x, self.tau[k]) / 10 - self.off[k], 0, 1)   # the track's place (0..1) under the wiper
    def gangA(self, x):
        X = self.pos("A", x); sh = np.vstack([np.sin(np.pi * X), np.sin(2 * np.pi * X), np.cos(np.pi * X)])
        GX = np.linspace(0, 1, 41); shg = np.vstack([np.sin(np.pi * GX), np.sin(2 * np.pi * GX), np.cos(np.pi * GX)])
        conf = 1 + 0.05 / 3 * (self.c0 @ sh) / np.sqrt(np.mean((shg ** 2).sum(0)))
        R = self.rs + REND + PR["a_rm"] * self.kt * (track_a(X) * conf if self.pp is None else self.pp["A"](X))
        z1a = 4700 + 1 / (S * 1.5e-6); z1b = R[:, None] + 1 / (S * self.ca); Z1 = z1a * z1b / (z1a + z1b); return 1 + 100e3 / Z1
    def lin(self, k, x):
        a = 1 - self.pos(k, x)
        if self.pp is not None: return np.clip(self.pp[k](a), 0, 1)
        return np.clip(a + self.e[k] * np.sin(np.pi * a), 0, 1)
    @staticmethod
    def thev(a, Pt): r1 = REND + a * Pt; r2 = REND + (1 - a) * Pt; t = r1 + r2; return r2 / t, r1 / t, r1 * r2 / t
    def gangB(self, x):
        b = self.b; w1, w2, rth = self.thev(self.lin("B", x), b["pt"]); Y = S * b["c"] / (1 + S * b["c"] * (b["r3"] + rth[:, None]))
        return (1 / b["rin"] + w1[:, None] * Y) / (1 / b["rf"] + w2[:, None] * Y) * (b["ri2"] / b["ri1"])
    def gangC(self, x):
        c = self.c; w1i, w1o, rt1 = self.thev(self.lin("C1", x), c["p1"]); w2o, w2i, rt2 = self.thev(self.lin("C2", x), c["p2"])
        Y1 = S * c["c"] / (1 + S * c["c"] * (c["r1"] + rt1[:, None])); y2 = (1 / (c["r2"] + rt2))[:, None]
        return (1 / c["rin"] + w2i[:, None] * y2 + w1i[:, None] * Y1) / (1 / c["rf"] + w2o[:, None] * y2 + w1o[:, None] * Y1) * (c["ri2"] / c["ri1"])
    def rows(self, x):
        a, b, c = bands(self.gangA(x)), bands(self.gangB(x)), bands(self.gangC(x)); return dict(A=a, B=b, C=c, AMP=a + b, REC=a + b + c)

def run(N):
    t0 = time.time(); rng = np.random.default_rng(13); nom = Unit().rows(C.XS); acc = {k: C.Acc(f"PRÄSENZ {k}") for k in nom}
    for _ in range(N):
        C.new_unit(); u = Unit(rng); C.align(); u = u.rows(C.XF)
        for k in nom: acc[k].add(*C.score(nom[k], u[k]))
    print(f"{N} units in {time.time() - t0:.0f} s")
    C.report([acc[k].summary(at=9.75) for k in nom], os.environ.get("OUTJ", f"pres_crit_{os.environ.get('TRAVEL', 'corners')}_{N}.json"))

if __name__ == "__main__": run(int(sys.argv[1]))
