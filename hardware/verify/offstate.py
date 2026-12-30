#!/usr/bin/env python3
"""offstate.py: every BJT in a deck is declared, no base is left open, and a transistor that must stay off stays off at the
leakage corner (a family check for the JFET + class AB amps; written 2026-12-17 for UH-20, amp-neutral: no amp names inside).

Inputs
  - one built deck per circuit state (state=path), as the amp's netlist builder writes it, at NOMINAL parts (no leakage elements);
  - declarations, as comment lines in the decks (a line in any deck counts for all):
        * bjt <Qname> offstate states=<s1,s2,...> ion=<A>   must be off in those states; ion is its on-current (the comparison scale)
        * bjt <Qname> active                             switches or conducts in use; declared, not checked further
        * bjt <Qname> linear imin=<A>                     works in its linear range at a stated minimum current
        * bjt <Qname> photo states=<s1,...> ion=<A> [dark=<part>]
                                                          an optocoupler's phototransistor stand-in, dark (its LED off) in those
                                                          states: no base pin, so no open-base check; its dark current ICEO (the
                                                          leak table's figure for <part>, default its model) is injected
                                                          collector -> emitter, and its own collector current must stay under 1 %
                                                          of ion
    <Qname> is the element name, case-insensitive; a transistor inside a subcircuit is <SUBCKT>/<Qname>, and <SUBCKT>/* declares
    every transistor of a subcircuit at once (a vendor macro).
  - a leakage table: a Python file (leak.py) defining CORNERS {name: degC} and leak_amps(model, corner) -> A (sheet maximum at the
    corner, 0 for an unlisted part), and the corner name.

Checks (each row PASS / FAIL / FLAG; any FAIL exits 1)
  1. declared: every BJT, top level and inside subcircuits, has a declaration (else FAIL: "undeclared").
  2. open base (static, every BJT): the base node must reach ground through DC paths (R, L, V, E, H, voltage-B, switches, and
     subcircuit instances through the subcircuit's own internal DC paths); through junctions or capacitors only is an open base.
  3. offstate, per declared state, one .op per state at the corner temperature (one ngspice process per state):
       ASSERTION   with the corner's sheet-maximum collector-base leakage built in for every listed transistor, the transistor's
                   collector current (device + leakage) is under 1 % of its ion. This fails the build.
       SUMMED RULE (the design rule, 2026-12-17): with EVERY sheet-bound leakage at the corner injected at once (each offstate
                   transistor's collector-base leakage, each dark photo stand-in's ICEO, and each reverse-biased diode's or
                   zener's IR, not in breakdown, cathode -> anode), the base node moves by at most 0.2 V from its nominal
                   operating point (one .op without, one with). Fails the build; over 0.16 V (under 20 % margin) is flagged.
       DIAGNOSTIC  base Thevenin resistance (nominal parts, +/-10 nA into the base) x its own sheet leakage, printed beside it.
     Transistors inside subcircuits cannot be checked this way (no top-level element reaches their nodes): a declared offstate one
     there is a FAIL ("flatten or move to top level").
  4. linear: sheet leakage at the corner under 1 % of imin, else FLAG (a reported row, not a failure: it goes to a graded corner).

Usage
  offstate.py --leak path/to/leak.py --corner sheet70 [--ngrun path/to/ngrun.py] state1=deck1.cir [state2=deck2.cir ...]
  offstate.py --selftest
With --ngrun, each .op runs through ngrun (the stamp is printed; the checker's injected elements are registered as measurement).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import importlib.util
import scratch
import os
import re
import subprocess
import sys

DELTA = 10e-9          # the Thevenin probe current (A): small, so an off junction stays where it is
RULE_V = 0.2           # the design rule: the base's shift with every sheet leakage at the corner injected at once, volts
MARGIN_V = 0.16        # 20 % margin on the rule (flagged, not failed)
OFF_FRAC = 0.01        # the assertion: collector current under this fraction of ion
SPICE_SUF = [("meg", 1e6), ("mil", 25.4e-6), ("t", 1e12), ("g", 1e9), ("k", 1e3), ("m", 1e-3), ("u", 1e-6), ("n", 1e-9),
             ("p", 1e-12), ("f", 1e-15)]


def num(s):
    t = s.strip().lower()
    m = re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)([a-z]*)", t)
    if not m: raise ValueError(f"not a number: {s!r}")
    v, u = float(m.group(1)), m.group(2)
    for k, f in SPICE_SUF:
        if u.startswith(k): return v * f
    return v


def logical_lines(text):
    """the deck's lines with '+' continuations joined; comment lines kept (declarations live there)"""
    out = []
    for ln in text.splitlines():
        s = ln.rstrip()
        if s.lstrip().startswith("+") and out: out[-1] += " " + s.lstrip()[1:]
        else: out.append(s)
    return out


def load_deck(path, seen=None):
    """a deck's logical lines with .include files read in place (relative to the including file); .lib sections are not followed"""
    seen = seen if seen is not None else set()
    path = os.path.abspath(path)
    if path in seen: return []
    seen.add(path)
    out = []
    for ln in logical_lines(open(path).read()):
        m = re.match(r"^\s*\.include\s+[\"']?([^\"'\s]+)", ln, re.I)
        if m:
            inc = m.group(1) if os.path.isabs(m.group(1)) else os.path.join(os.path.dirname(path), m.group(1))
            out += load_deck(inc, seen) if os.path.exists(inc) else [f"* offstate: include not found: {inc}"]
        else:
            out.append(ln)
    return out


class Deck:
    """the parts of a deck this check needs: top-level elements, subcircuit bodies, models, declarations"""

    def __init__(self, lines):
        self.top, self.subckts, self.models, self.decl, self.mparams = [], {}, {}, {}, {}
        cur = None
        for ln in lines:
            s = ln.strip()
            if not s: continue
            m = re.match(r"^\*\s*bjt\s+(\S+)\s+(offstate|active|linear|photo)\b(.*)$", s, re.I)
            if m:
                kv = dict(re.findall(r"(\w+)=(\S+)", m.group(3)))
                self.decl[m.group(1).lower()] = (m.group(2).lower(), {k.lower(): v for k, v in kv.items()})
                continue
            if s.startswith("*"): continue
            lo = s.lower()
            if lo.startswith(".subckt"):
                t = s.split()
                pins = [p for p in t[2:] if "=" not in p and p.lower() != "params:"]
                cur = t[1].lower(); self.subckts[cur] = {"pins": [p.lower() for p in pins], "lines": []}
                continue
            if lo.startswith(".ends"): cur = None; continue
            mm = re.match(r"^\.model\s+(\S+)\s+(\w+)", s, re.I)
            if mm:
                self.models[mm.group(1).lower()] = mm.group(2).lower()
                self.mparams[mm.group(1).lower()] = {k.lower(): v for k, v in re.findall(r"(\w+)\s*=\s*([^\s()]+)", s[mm.end():])}
            if s.startswith("."): continue
            (self.subckts[cur]["lines"] if cur else self.top).append(s)

    def bjts(self, lines):
        """[(name, c, b, e, model)] for the Q lines in lines"""
        out = []
        for s in lines:
            t = s.split()
            if not t[0].lower().startswith("q") or len(t) < 5: continue
            if t[4].lower() in self.models: model = t[4]
            elif len(t) > 5 and t[5].lower() in self.models: model = t[5]
            else: model = t[4]
            out.append((t[0].lower(), t[1].lower(), t[2].lower(), t[3].lower(), model))
        return out

    def polarity(self, model):
        return "pnp" if self.models.get(model.lower(), "npn") == "pnp" else "npn"


class UF:
    def __init__(self): self.p = {}
    def f(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x: self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x
    def u(self, a, b): self.p[self.f(a)] = self.f(b)


def _dc_edges(deck, lines, sub_cache, depth=0):
    """pairs of nodes joined by a DC path element in lines; subcircuit instances by their own internal paths"""
    edges = []
    for s in lines:
        t = s.split(); k = t[0][0].lower()
        if k in "rlvehsw" and len(t) >= 3:
            edges.append((t[1].lower(), t[2].lower()))
        elif k == "b" and len(t) >= 3 and re.search(r"\bv\s*=", s, re.I):
            edges.append((t[1].lower(), t[2].lower()))
        elif k == "x":
            nodes = [x.lower() for x in t[1:] if "=" not in x and x.lower() != "params:"]
            name = nodes[-1] if nodes else ""
            conn = nodes[:-1]
            groups = _sub_groups(deck, name, sub_cache, depth + 1)
            if groups is None:   # an unresolved subcircuit: its pins are taken as driven (stated in the report)
                edges += [(n, "0") for n in conn]
                continue
            for gi, grounded in groups:
                ns = [conn[i] for i in gi if i < len(conn)]
                for a in ns[1:]: edges.append((ns[0], a))
                if grounded and ns: edges.append((ns[0], "0"))
    return edges


def _sub_groups(deck, name, cache, depth):
    """for a subcircuit: [(pin indices joined by internal DC paths, reaches the subcircuit's ground or a driven node)]"""
    if name in cache: return cache[name]
    sc = deck.subckts.get(name)
    if sc is None or depth > 20: cache[name] = None; return None
    cache[name] = [([i], True) for i in range(len(sc["pins"]))]   # recursion guard
    uf = UF()
    for a, b in _dc_edges(deck, sc["lines"], cache, depth): uf.u(a, b)
    groups = {}
    for i, p in enumerate(sc["pins"]): groups.setdefault(uf.f(p), []).append(i)
    g0 = uf.f("0")
    cache[name] = [(gi, root == g0) for root, gi in groups.items()]
    return cache[name]


def open_bases(deck):
    """(rows, notes): for every BJT, whether its base reaches ground through DC paths"""
    rows, cache = [], {}
    uf = UF()
    for a, b in _dc_edges(deck, deck.top, cache): uf.u(a, b)
    for q in deck.bjts(deck.top):
        rows.append((q[0], uf.f(q[2]) == uf.f("0")))
    for sname, sc in deck.subckts.items():
        u2 = UF()
        for a, b in _dc_edges(deck, sc["lines"], cache): u2.u(a, b)
        roots = {u2.f(p) for p in sc["pins"]} | {u2.f("0")}
        for q in deck.bjts(sc["lines"]):
            rows.append((f"{sname}/{q[0]}", u2.f(q[2]) in roots))   # inside a subcircuit: reaching a pin or its ground counts
    unresolved = sorted({s.split()[-1].lower() for s in deck.top if s[0].lower() == "x"
                         and s.split()[-1].lower() not in deck.subckts and "=" not in s.split()[-1]})
    return rows, unresolved


def declaration(deck, name):
    d = deck.decl.get(name.lower())
    if d is None and "/" in name: d = deck.decl.get(name.split("/")[0].lower() + "/*")
    return d


def run_op(text, tag, ngrun_mod, meas_names):
    """run a deck with a control block; stdout (raises on a run that does not count or reaches its point by fallback)"""
    d = scratch.folder(prefix="offstate_")
    p = os.path.join(d, f"{tag}.cir"); open(p, "w").write(text)
    if ngrun_mod is not None:
        ngrun_mod.register_measurement("offstate", meas_names)
        r = ngrun_mod.run(p, cwd=d, nice=10, quiet=True, settle=False, label=f"offstate {tag}")
        if r.ngrun_op in ("fallback", "failed"):
            raise RuntimeError(f"offstate {tag}: operating point by {r.ngrun_op}, not converged")
        print(r.ngrun_stamp, file=sys.stderr)
        return r.stdout
    r = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", p], capture_output=True, text=True)
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    if r.returncode != 0 or re.search(r"transient op|gmin stepping failed.*\n.*source stepping failed|singular matrix|"
                                      r"timestep too small|no convergence", out, re.I):
        raise RuntimeError(f"offstate {tag}: ngspice did not reach a converged operating point (rc {r.returncode})\n{out[-1500:]}")
    return r.stdout


def _strip(path_lines):
    """the deck without its control block and analysis cards"""
    keep, inctl = [], False
    for ln in path_lines:
        lo = ln.strip().lower()
        if lo.startswith(".control"): inctl = True; continue
        if lo.startswith(".endc"): inctl = False; continue
        if inctl or re.match(r"^\.(end|tran|ac|noise|op|dc|meas|measure|print|save|probe)\b", lo): continue
        keep.append(ln)
    return keep


def _parse(out):
    vals = re.findall(r"^\s*(@@ .*|[@v]\S*\s*=\s*[-+0-9.eE]+)", out, re.M)
    cur, res = None, {}
    for v in vals:
        if v.startswith("@@"): cur = v[3:].strip(); continue
        k, x = [t.strip() for t in v.split("=")]
        res.setdefault(cur, {})[k.lower()] = float(x)
    return res


def _in_states(d, state):
    return state in [x.strip().lower() for x in d[1].get("states", "").split(",")]


def check_state(deck, state, path_lines, leakmod, corner, ngrun_mod):
    """the offstate and photo rows for one state: [(name, ic_total, ion, rth, ileak, verdict, note, shift)]"""
    temp = leakmod.CORNERS[corner]
    todo, photo = [], []
    for q in deck.bjts(deck.top):
        d = declaration(deck, q[0])
        if d and d[0] == "offstate" and _in_states(d, state): todo.append((q, num(d[1]["ion"])))
        if d and d[0] == "photo" and _in_states(d, state): photo.append((q, num(d[1]["ion"]), d[1].get("dark", q[4])))
    if not todo and not photo: return []
    keep = _strip(path_lines)
    diodes = []
    for s_ in deck.top:
        t = s_.split()
        if t[0][0].lower() == "d" and len(t) >= 4 and leakmod.leak_amps(t[3], corner) > 0:
            bv = deck.mparams.get(t[3].lower(), {}).get("bv")
            diodes.append((t[0].lower(), t[1].lower(), t[2].lower(), t[3], num(bv) if bv else None))
    nodes = sorted({b for (n, c, b, e, m), _ in todo if not _base_grounded(b)}
                   | {x for _, a, k, _, _ in diodes for x in (a, k) if not _base_grounded(x)})
    # run A: nominal parts, no leakage
    ctl = [f"option temp={temp:g}", "op", 'echo "@@ nominal"'] + [f"print v({x})" for x in nodes]
    resA = _parse(run_op("\n".join(keep + [".control"] + ctl + [".endc", ".end"]) + "\n", state + "_nom", ngrun_mod, []))
    va = resA.get("nominal", {})
    V = lambda x: 0.0 if _base_grounded(x) else va.get(f"v({x})")
    # run B: every leakage at once, then (leakage off) the Thevenin probes
    add, meas, injected = [], [], []
    for (n, c, b, e, model), ion in todo:
        il = leakmod.leak_amps(model, corner)
        a, z = (c, b) if deck.polarity(model) == "npn" else (b, c)   # collector -> base for NPN, base -> collector for PNP
        add.append(f"IOSLK_{n} {a} {z} DC {il:.6g}"); meas.append(f"IOSLK_{n}"); injected.append(f"IOSLK_{n}")
        if not _base_grounded(b): add.append(f"IOSIN_{n} 0 {b} DC 0"); meas.append(f"IOSIN_{n}")
    for (n, c, b, e, model), ion, part in photo:
        il = leakmod.leak_amps(part, corner)
        a, z = (c, e) if deck.polarity(model) == "npn" else (e, c)
        add.append(f"IOSPH_{n} {a} {z} DC {il:.6g}"); meas.append(f"IOSPH_{n}"); injected.append(f"IOSPH_{n}")
    dnotes = []
    for n, a, k, model, bv in diodes:
        if V(a) is None or V(k) is None: continue
        vr = V(k) - V(a)
        if vr < 0.1: continue                                   # forward or unbiased: no reverse leakage counted
        if bv and vr >= 0.9 * bv: dnotes.append(f"{n} in breakdown ({vr:.3g} V of BV {bv:.3g})"); continue
        il = leakmod.leak_amps(model, corner)
        add.append(f"IOSD_{n} {k} {a} DC {il:.6g}"); meas.append(f"IOSD_{n}"); injected.append(f"IOSD_{n}")
    ctl = [f"option temp={temp:g}", "op", 'echo "@@ corner"'] + [f"print @{n}[ic]" for (n, *_), _ in todo] \
        + [f"print @{n}[ic]" for (n, *_), _, _ in photo] + [f"print v({x})" for x in nodes]
    ctl += [f"alter {x.lower()} dc = 0" for x in injected]
    for (n, c, b, e, model), _ in todo:
        if _base_grounded(b): continue   # a base tied to ground has a Thevenin of 0: nothing to probe
        for sgn, lab in ((+1, "p"), (-1, "m")):
            ctl += [f"alter iosin_{n} dc = {sgn * DELTA:g}", "op", f'echo "@@ {lab} {n}"', f"print v({b})"]
        ctl.append(f"alter iosin_{n} dc = 0")
    res = _parse(run_op("\n".join(keep + add + [".control"] + ctl + [".endc", ".end"]) + "\n", state, ngrun_mod, meas))
    corner_vals = res.get("corner", {})
    rows = []
    for (n, c, b, e, model), ion in todo:
        il = leakmod.leak_amps(model, corner)
        icv = corner_vals.get(f"@{n}[ic]")
        if _base_grounded(b): vp, vm, vb0, vb1 = 0.0, 0.0, 0.0, 0.0
        else:
            vp, vm = res.get(f"p {n}", {}).get(f"v({b})"), res.get(f"m {n}", {}).get(f"v({b})")
            vb0, vb1 = V(b), corner_vals.get(f"v({b})")
        if None in (icv, vp, vm, vb0, vb1):
            rows.append((n, None, ion, None, il, "FAIL", "not measured (parse)", None)); continue
        itot = abs(icv) + il          # the collector terminal carries the device current and the junction leakage
        rth = abs(vp - vm) / (2 * DELTA)
        shift = abs(vb1 - vb0)
        a_ok, s_ok = itot < OFF_FRAC * ion, shift <= RULE_V
        note = []
        if a_ok != s_ok: note.append("DISAGREE: " + ("the summed shift passes but the transistor conducts" if not a_ok else
                                                      "off, but its base moves past the rule"))
        if s_ok and shift > MARGIN_V: note.append(f"under 20 % margin (> {MARGIN_V:g} V)")
        if il <= 0: note.append(f"no sheet leakage for {model} in the table")
        rows.append((n, itot, ion, rth, il, "PASS" if (a_ok and s_ok and il > 0) else "FAIL", "; ".join(note), shift))
    for (n, c, b, e, model), ion, part in photo:
        il = leakmod.leak_amps(part, corner)
        icv = corner_vals.get(f"@{n}[ic]")
        if icv is None: rows.append((n, None, ion, None, il, "FAIL", "not measured (parse)", "photo")); continue
        ok = abs(icv) < OFF_FRAC * ion and il > 0
        rows.append((n, abs(icv), ion, None, il, "PASS" if ok else "FAIL",
                     "" if il > 0 else f"no dark current for {part} in the table", "photo"))
    if dnotes: rows.append(("diodes", None, None, None, None, "note", "; ".join(dnotes), None))
    return rows


def _base_grounded(node):
    """the base node is ground itself (ngspice: 0, or the gnd alias)"""
    return node.strip().lower() in ("0", "gnd")


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--leak", required=True); ap.add_argument("--corner", required=True); ap.add_argument("--ngrun")
    ap.add_argument("states", nargs="+")
    a = ap.parse_args(argv)
    spec = importlib.util.spec_from_file_location("leak_table", a.leak); leakmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(leakmod)
    ngrun_mod = None
    if a.ngrun:
        spec = importlib.util.spec_from_file_location("ngrun", a.ngrun); ngrun_mod = importlib.util.module_from_spec(spec)
        sys.modules["ngrun"] = ngrun_mod; spec.loader.exec_module(ngrun_mod)
    return check(dict(s.split("=", 1) for s in a.states), leakmod, a.corner, ngrun_mod)


def check(states, leakmod, corner, ngrun_mod=None, out=sys.stdout):
    if corner not in leakmod.CORNERS: raise SystemExit(f"offstate: unknown corner {corner!r}")
    decks = {st.lower(): load_deck(p) for st, p in states.items()}
    st0 = {st.lower(): st for st in states}   # (2026-12-23) each run takes the deck's own lines (not the joined, include-expanded reading), so a registered deck stays registered
    allines = [ln for ls in decks.values() for ln in ls]
    union = Deck(allines)                        # declarations from any deck
    fails = 0
    print(f"offstate: corner {corner} ({leakmod.CORNERS[corner]:g} C), states {', '.join(decks)}", file=out)
    for st, lines in decks.items():
        dk = Deck(lines); dk.decl = union.decl
        rows, unresolved = open_bases(dk)
        names = [n for n, _ in rows]
        for n, ok in rows:
            d = declaration(dk, n)
            if d and d[0] == "photo": ok = True        # a phototransistor stand-in has no base pin by nature
            if d is None: print(f"  FAIL [{st}] {n}: undeclared (offstate, active or linear)", file=out); fails += 1
            if not ok: print(f"  FAIL [{st}] {n}: open base (no DC path from the base to ground)", file=out); fails += 1
            if d and d[0] == "offstate" and "/" in n:
                print(f"  FAIL [{st}] {n}: offstate inside a subcircuit cannot be checked: flatten or move to top level", file=out)
                fails += 1
        for u in unresolved: print(f"  note [{st}] subcircuit {u} not resolved: its pins were taken as driven", file=out)
        for n, itot, ion, rth, il, v, note, shift in check_state(dk, st, open(states[st0[st]]).read().splitlines(), leakmod, corner, ngrun_mod):
            if itot is None:
                print(f"  {v} [{st}] {n}: {note}", file=out); fails += v == "FAIL"; continue
            if shift == "photo":
                print(f"  {v} [{st}] {n}: photo  dark Ic at corner {itot:.3g} A = {100 * itot / ion:.3g} % of ion {ion:.3g} A (limit "
                      f"{100 * OFF_FRAC:g} %); its ICEO {il:.3g} A injected for the others" + (f"  [{note}]" if note else ""), file=out)
            else:
                print(f"  {v} [{st}] {n}: offstate  Ic at corner {itot:.3g} A = {100 * itot / ion:.3g} % of ion {ion:.3g} A (limit "
                      f"{100 * OFF_FRAC:g} %)  |  summed: base moves {shift:.3g} V (rule {RULE_V:g} V)  |  own: Thevenin {rth:.4g} ohm "
                      f"x leak {il:.3g} A = {rth * il:.3g} V" + (f"  [{note}]" if note else ""), file=out)
            fails += v == "FAIL"
        for q in dk.bjts(dk.top):
            d = declaration(dk, q[0])
            if d and d[0] == "linear":
                il = leakmod.leak_amps(q[4], corner); imin = num(d[1]["imin"])
                tag = "PASS" if il < OFF_FRAC * imin else "FLAG"
                print(f"  {tag} [{st}] {q[0]}: linear  sheet leakage {il:.3g} A against imin {imin:.3g} A = "
                      f"{100 * il / imin:.3g} % (limit {100 * OFF_FRAC:g} %)" + ("  (graded: report the corner)" if tag == "FLAG" else ""),
                      file=out)
    print(f"offstate: {'0 FAIL' if not fails else f'{fails} FAIL'}", file=out)
    return 1 if fails else 0


def selftest():
    import io, types
    lk = types.SimpleNamespace(CORNERS={"hot": 70.0},
                               leak_amps=lambda m, c: {"qn": 3.15e-6, "qp": 3.15e-6, "dzt": 2.26e-6}.get(m.lower(), 0.0) if c else 0.0)
    base = ("* offstate selftest\nVCC vc 0 15\nRC vc c 10k\n.model QN NPN(IS=1e-14 BF=200)\n.model QP PNP(IS=1e-14 BF=200)\n")
    cases = [
        ("an open base", base + "Q1 c b 0 QN\nCB b 0 1n\n* bjt Q1 offstate states=s ion=1m\n", 1, "open base"),
        ("a 1M base fails", base + "Q1 c b 0 QN\nRB b 0 1Meg\n* bjt Q1 offstate states=s ion=1m\n", 1, "FAIL [s] q1: offstate"),
        ("a 47k base passes", base + "Q1 c b 0 QN\nRB b 0 47k\n* bjt Q1 offstate states=s ion=1m\n", 0, "PASS [s] q1: offstate"),
        ("a PNP 47k base passes", "* p\nVEE ve 0 15\nRC c 0 10k\n.model QP PNP(IS=1e-14 BF=200)\nQ1 c b ve QP\nRB b ve 47k\n"
         "* bjt Q1 offstate states=s ion=1m\n", 0, "PASS [s] q1: offstate"),
        ("a PNP 1M base fails", "* p\nVEE ve 0 15\nRC c 0 10k\n.model QP PNP(IS=1e-14 BF=200)\nQ1 c b ve QP\nRB b ve 1Meg\n"
         "* bjt Q1 offstate states=s ion=1m\n", 1, "FAIL [s] q1: offstate"),
        ("an undeclared transistor", base + "Q1 c b 0 QN\nRB b 0 47k\nQ2 c b 0 QN\n* bjt Q1 offstate states=s ion=1m\n", 1, "q2: undeclared"),
        ("a linear transistor at nA", base + "Q1 c b e QN\nRB b 0 1k\nRE e 0 10Meg\n* bjt Q1 linear imin=1.7n\n", 0, "FLAG [s] q1: linear"),
        ("a base reached through a subcircuit's resistor",
         base + ".subckt BIAS a\nR1 a 0 47k\n.ends\nQ1 c b 0 QN\nX1 b BIAS\n* bjt Q1 offstate states=s ion=1m\n", 0, "PASS [s] q1"),
        ("a base tied to ground passes (Thevenin 0)", base + "VE e 0 1\nQ1 c 0 e QN\n* bjt Q1 offstate states=s ion=1m\n", 0,
         "PASS [s] q1: offstate"),
        ("the summed rule: a zener leaking into a 47k base fails though the transistor alone passes",
         base + "VZ vz 0 30\nRZ1 vz k 1k\nDZ b k DZT\n.model DZT D(IS=1e-14 BV=60)\nQ1 c b 0 QN\nRB b 0 47k\n"
         "* bjt Q1 offstate states=s ion=1m\n", 1, "summed: base moves"),
        ("a dark photo stand-in with no base pin passes; its ICEO counts for others",
         base + "Q2 c nb 0 QN\n* bjt Q2 photo states=s ion=1m dark=QN\n", 0, "PASS [s] q2: photo"),
        ("a base only on a subcircuit's capacitor",
         base + ".subckt CAP a\nC1 a 0 1n\n.ends\nQ1 c b 0 QN\nX1 b CAP\n* bjt Q1 offstate states=s ion=1m\n", 1, "open base"),
    ]
    bad = 0
    d = scratch.folder(prefix="offstate_selftest_")
    for name, text, want_rc, frag in cases:
        p = os.path.join(d, re.sub(r"\W+", "_", name) + ".cir"); open(p, "w").write(text + ".end\n")
        buf = io.StringIO()
        try: rc = check({"s": p}, lk, "hot", None, out=buf)
        except Exception as e: rc, buf = 99, io.StringIO(str(e))
        rep = buf.getvalue()
        ok = rc == want_rc and frag.lower() in rep.lower()
        bad += not ok
        print(f"offstate selftest: {'ok  ' if ok else 'FAIL'} {name}: rc {rc}" + ("" if ok else f"\n{rep}"))
    print("offstate selftest: " + ("all ok" if not bad else f"{bad} FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(selftest() if sys.argv[1:] == ["--selftest"] else main(sys.argv[1:]))
