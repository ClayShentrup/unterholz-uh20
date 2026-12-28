"""curve_draw.py: a pot track's conformity error drawn on the shaft, not on a law's table.

The error is one smooth curve over the electrical travel t (0 .. 1):

    error(t) = U(t) * w(t)        (in units of the whole track: the wiper's share of E, or R / R_total for a rheostat)

U: one uniform value in [-1, 1] at each node of a fixed grid 0, h, 2h .. 1 on the electrical travel (h: the error's correlation
length, an argument; read every verdict at several h), joined by SciPy's PchipInterpolator (Fritsch-Carlson monotone cubic: each
piece is monotone between its two node values, so U(t) stays in [-1, 1] at every t).
w: the half-width, evaluated at t itself (never interpolated):
    relative form   w(t) = max(b * s(t), floor)             s(t) the nominal law's local share at t (floor None: w = b * s)
    sheet form      w(t) = a (absolute)                      over the centered 90 % of travel (0.05 <= t <= 0.95)
                    w(t) = r * s(t)                          outside it (the ends)
Fixed regions carry no error (w = 0): lands and terminations, a function the caller passes. Lugs at share 0 get none from the
relative form by itself.

A drawn unit (class Unit): the law resampled densely (densify), the curve read at every node (y = s (1 + e), |y - s| <= w there),
made monotone in the law's own direction and held inside monotone envelopes of the band [s - w, s + w] at the nodes; between nodes
the unit's interpolant (the law's own: pchip, linear or PCHIP through log(y + offset)), and every value it returns is clipped to
[n(t) - w(t), n(t) + w(t)], n the nominal law's interpolant through the same nodes and w taken at that t.

Guarantee: |unit(t) - n(t)| <= w(t) at every angle t the unit is read at, ends included, exactly (the final clip). The unit is
monotone in the law's direction at every angle: the node values are monotone and inside the band, PCHIP and linear interpolation
keep each piece monotone, and clipping a monotone piece to edges that are themselves monotone over the piece keeps it monotone
(the edges n -/+ w are monotone wherever w is continuous, since w is nondecreasing in s with b < 1 and r < 1; where w steps,
at the sheet form's 0.05 / 0.95 and at the ends of fixed regions, a node sits on the step and takes the narrower side's w).
Unit counts how often that final clip changes a value (bites) and the largest pre-clip |unit - n| / w.

How densely a law happens to be tabulated adds no independent errors and no extra slope: the curve is drawn on the travel, once.
Amp-neutral: numpy and scipy only; laws, b, floor, h, the sheet parameters and the rng are all arguments.
SPDX-License-Identifier: AGPL-3.0-or-later
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

SHARE_MIN = 1e-12   # shares below this count as 0 (a lug)
SEAMS = (0.05, 0.95)


def u_curve(rng, h, pin=False):
    """U(t) on t in [0, 1]: uniform [-1, 1] at nodes 0, h, 2h .. 1 (h a fraction of travel, e.g. 0.05 / 0.10 / 0.25), monotone cubic
    between them. Draws exactly round(1 / h) + 1 values from rng.
    pin: no error at t = 1 (a divider whose wiper stands on the termination there has a share of exactly 1)"""
    g = np.linspace(0, 1, int(round(1 / h)) + 1); v = rng.uniform(-1, 1, len(g))
    if pin: v[-1] = 0.0
    return PchipInterpolator(g, v)


def u_at(rng, h, t, pin=False):
    """one curve U drawn from rng, read at travel positions t (clipped to [0, 1]; the result clipped to [-1, 1] for rounding only)"""
    return np.clip(u_curve(rng, h, pin)(np.clip(np.asarray(t, float), 0, 1)), -1, 1)


def half_width(t, s, b=None, floor=None, sheet=None):
    """w at travel positions t for nominal shares s (fractions of the whole track). Relative form: b, floor (floor None: purely
    relative, w = b * s). Sheet form: sheet = (a, r), absolute a in the centered 90 %, relative r * s at the ends."""
    t = np.asarray(t, float); s = np.abs(np.asarray(s, float))
    if sheet is not None:
        a, r = sheet; return np.where((t >= SEAMS[0]) & (t <= SEAMS[1]), a, r * s)
    return b * s if floor is None else np.maximum(b * s, floor)


def relative_error(rng, h, t, s, b=None, floor=None, sheet=None, fixed=None, pin=False):
    """the curve's error at positions t as a fraction of the local nominal share s (the unit there is s * (1 + e)); |e * s| <= w.
    Relative form (floor None): e = U * b. Relative form with a floor: e = U * max(b * s, floor) / s. Sheet form: e = U * a / s in
    the centered 90 %, U * r at the ends. fixed: a mask of points held exact; lugs at share 0 stay 0 anyway."""
    t = np.asarray(t, float); u = u_at(rng, h, t, pin)
    if sheet is not None:
        a, r = sheet; e = u * np.where((t >= SEAMS[0]) & (t <= SEAMS[1]), a / np.maximum(np.abs(np.asarray(s, float)), SHARE_MIN), r)
    elif floor is None:
        e = u * b
    else:
        sa = np.maximum(np.abs(np.asarray(s, float)), SHARE_MIN); e = u * np.maximum(b * sa, floor) / sa
    if fixed is not None: e = np.where(np.asarray(fixed, bool), 0.0, e)
    return e


def densify(x, y, step, kind="pchip", offset=0.0, extra=()):
    """a law's table (x ascending, y) resampled at `step` (in x's units), the original points and `extra` points kept, through the
    law's own interpolant: "pchip", "linear", or "logpchip" (PCHIP through log(y + offset))"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    ex = [v for v in extra if x[0] <= v <= x[-1]]
    xd = np.unique(np.concatenate([x, np.arange(x[0], x[-1], step), [x[-1]], ex]))
    if kind == "linear": return xd, np.interp(xd, x, y)
    if kind == "logpchip": return xd, np.exp(PchipInterpolator(x, np.log(y + offset))(xd)) - offset
    return xd, PchipInterpolator(x, y)(xd)


class Unit:
    """one drawn module: Unit(rng, h, x, y0, span, full, ...)(xq) -> its values at xq, in the caller's units.
    x, y0: the law's nodes (ascending x, densely resampled) and nominal values there; span = (x at t 0, x at t 1): the electrical
    travel in x's units (the nodes may cover part of it); full: the whole track's value in y's units (share = y / full); kind:
    "pchip", "linear" or "logpchip" (through log(y + offset)); b / floor / sheet: the half-width (see half_width); tally: an optional
    list [reads, bites, largest ratio] the reads add to; fixed: a function
    of x, True where the track carries no error (lands, terminations), with nodes on its boundaries; lo / hi: the value's range
    (default 0 .. full). Each Unit draws round(1 / h) + 1 values from rng, whatever the nodes."""

    def __init__(self, rng, h, x, y0, span, full, kind="pchip", b=None, floor=None, sheet=None, fixed=None, lo=0.0, hi=None,
                 offset=0.0, tally=None, pin=False):
        x = np.asarray(x, float); y0 = np.asarray(y0, float); hi = full if hi is None else hi
        self.x0, self.sp, self.full, self.kind, self.off = span[0], span[1] - span[0], full, kind, offset
        self.wargs, self.fixed, self.xa, self.xb = (b, floor, sheet), fixed, x[0], x[-1]
        self.fn = self._interp(x, y0)
        t = self._t(x); e = relative_error(rng, h, t, y0 / full, b, floor, sheet, pin=pin)
        y = np.clip(y0 * (1 + e), lo, hi)
        inc = y0[-1] >= y0[0]
        y = np.maximum.accumulate(y) if inc else np.minimum.accumulate(y)
        eps = 1e-9 * max(self.sp, 1e-300)                    # at a step of w the node takes the narrower side
        wn = np.minimum(np.minimum(self._w(x - eps), self._w(x)), self._w(x + eps))
        L, H = y0 - wn, y0 + wn
        if inc: Lm, Hm = np.maximum.accumulate(L), np.minimum.accumulate(H[::-1])[::-1]
        else: Lm, Hm = np.maximum.accumulate(L[::-1])[::-1], np.minimum.accumulate(H)
        y = np.clip(y, Lm, Hm)
        for i in (0, -1):
            if y0[i] in (lo, hi): y[i] = y0[i]
        self.y = y; self.fu = self._interp(x, y)
        self.n_eval = 0; self.n_bite = 0; self.max_ratio = 0.0; self.tally = tally   # tally: an optional [reads, bites, max ratio] to add to

    def _t(self, x): return (np.asarray(x, float) - self.x0) / self.sp

    def _interp(self, x, y):
        if self.kind == "linear": return lambda q: np.interp(q, x, y)
        if self.kind == "logpchip":
            f = PchipInterpolator(x, np.log(np.maximum(y + self.off, 1e-300))); return lambda q: np.exp(f(q)) - self.off
        f = PchipInterpolator(x, y); return f

    def _w(self, xq):
        xq = np.clip(np.asarray(xq, float), self.xa, self.xb); n = self.fn(xq)
        w = half_width(self._t(xq), n / self.full, *self.wargs) * self.full
        if self.fixed is not None: w = np.where(self.fixed(xq), 0.0, w)
        return w

    def __call__(self, xq):
        xq = np.clip(np.asarray(xq, float), self.xa, self.xb); u = self.fu(xq); n = self.fn(xq); w = self._w(xq)
        d = np.abs(u - n); over = d > w                     # (the count includes rounding-level bites; the clip is exact either way)
        self.n_eval += int(np.size(xq)); self.n_bite += int(np.count_nonzero(over & (d - w > 1e-12 * self.full)))
        pos = w > 0
        if pos.any(): self.max_ratio = max(self.max_ratio, float(np.max(d[pos] / w[pos])))
        if self.tally is not None:
            self.tally[0] += int(np.size(xq)); self.tally[1] += int(np.count_nonzero(over & (d - w > 1e-12 * self.full)))
            if pos.any(): self.tally[2] = max(self.tally[2], float(np.max(d[pos] / w[pos])))
        return np.clip(u, n - w, n + w)
