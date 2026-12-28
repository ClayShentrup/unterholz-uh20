"""ngrun.py: the one way UH-20's tools run ngspice. A simulation counts only if ngspice exited cleanly AND every analysis reached its
requested end; the harness says so for every run (one 'ngrun:' line on stderr), and a run that fails either test raises NgRunError
(unless check=False, when the caller gets .ngrun_ok False and must not read the run as data).
(2026-12-16) The lead's rule, after opamp_headroom read 67 nodes at [0, 0] from dead ngspice runs as the worst case.

What is checked:
  * ngspice's return code is 0, and its output holds none of the abort markers (FATAL below);
  * every analysis wrote a NEW plot (a run that dies before its plot exists leaves the previous one current, which must not pass);
  * .tran / tran: the last time point is within one print step of tstop;
  * .ac / ac: the last frequency is within one sweep point of fstop;
  * .noise / noise: the integrated noise (onoise_total) exists, which ngspice writes only when the sweep is complete;
  * .op / .dc: a new plot and no abort marker;
  * every XSPICE filesource table reaches tstop (past its last row filesource restarts from its first: a step the circuit never had);
  * the operating point: how ngspice reached it (direct, gmin stepping, source stepping, or its transient-op FALLBACK, or none: uic),
    recorded on every run (.ngrun_op, and in the 'ngrun:' line); an .ac, .noise, .op or .dc about a FALLBACK point never counts
    (lead, 2026-12-16, from Hanwell's port: stability margins and hiss figures rest on the operating point as much as transients do);
  * (2026-12-17, the lead's ruling after Clip's tree_S stop) a node with no DC path: any "singular matrix" message fails the run and
    names the node ngspice names (one at a time: fix it and the next shows). Reaching the operating point by gmin stepping over a
    singular node made such a result readable as clean; it never is. ngspice's output does not separate the operating point's
    messages from later ones, so every singular-matrix message counts. A deck may declare a node intentionally floating at DC only
    with a registered reason: the line "* ngrun floating <node> <reason key>" in the deck, and the key registered by the tool that
    builds it (register_floating_reason(key, text)), as hiss injections are registered; an unregistered key does not excuse it.
    Gmin or source stepping with no singular-matrix message stays allowed; every run's method (direct, gmin stepping, source
    stepping, fallback, failed, none (uic)) and any excused floating nodes are logged per deck, one line a run, to NGRUN_OPLOG
    (default: ngrun_op.log beside this file).
  * the settled start (lead, 2026-12-16, after a WIDE run began from a fallback point with vref at 6.44 V against its 12.4 V rest and
    read confident wrong demand): run(..., settle=dict(t0=, tol=, ref={node: converged V})) measures each listed slow node (rests,
    references) at t0, and the run does not count if any is off its converged value by more than tol. t0 is the stimulus start (the
    end of a silent pre-roll, or 1 us with none), not the start of measurement: the guard tests the start state; nodes that
    legitimately follow the signal's mean must not fail it (lead's ruling, 2026-12-16).
    A transient (not uic) whose operating point fell back and that gives no settle check does not count either: a level, peak or
    headroom figure needs one. settle=False is the caller's statement that the run's result is none of those (it is then reported as
    'settle waived'). op_ref() gives the converged values: an .op of the same circuit, refused if it too falls back (.nodeset to seed).
How: probes are injected (into a copy, <cir>.ngrun.cir; the caller's file is untouched) into the netlist's .control block right after each analysis line (echo + print of the plot's last scale
point); a netlist with no .control block and only a .tran gets an isolated B-source of time and a .meas of its maximum instead. A
netlist whose end cannot be checked (several dot analyses under one 'run', an unparsable tstop) is refused, not passed.
    from ngrun import run, NgRunError
    r = run(cir_path, nice=10)            # r.stdout, r.stderr, r.returncode as subprocess.run's; r.ngrun_ok, r.ngrun_report
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, subprocess, sys, threading

SUF = [("meg", 1e6), ("mil", 25.4e-6), ("f", 1e-15), ("p", 1e-12), ("n", 1e-9), ("u", 1e-6), ("m", 1e-3), ("k", 1e3), ("g", 1e9), ("t", 1e12)]
FATAL = re.compile(r"simulation\(s\) aborted|simulation interrupted|incomplete or empty netlist|timestep too small|doAnalyses:|"
                   r"analysis not run|fatal error|no data saved for|"
                   r"cannot (?:open|find) (?:file|model)|unknown subckt|could not find a valid modelname|unable to find definition", re.I)
ANA = ("tran", "ac", "noise", "op", "dc")
NEST_OPEN = ("if", "while", "repeat", "dowhile", "foreach")


class NgRunError(RuntimeError):
    pass


# (2026-12-16, the lead's ruling after Hanwell's tree audit) the tree stamp: every run prints which tree's netlist, constants and
# engine it ran on (treestamp.py, beside this file), and any override, as a STUDY RESULT. The tree's deck builders register what
# they return (register()); a deck run here that carries a registered builder's title line but differs from what that builder
# returned in its circuit (element, model, .param, .include, .subckt or .lib lines; analysis, measurement, .save, .ic / .nodeset,
# .options and comment lines may differ) was edited after the builder: an override, named by the elements it changed.
# (2026-12-23, found on Rickhouse: a clean run carried another thread's "deck edited") what belongs to one run (its edits, its corner
# and stimulus tags) is made fresh in run() and passed to the stamp; the registry keeps every build of a title (KEEP_BUILDS of them),
# so a deck is compared with the build it came from when threads, or a build inside another's run, share the title.
_DECKS_LOCAL, _BUILDS_LOCAL, _LOCK_LOCAL = {}, {}, threading.RLock()
KEEP_BUILDS = 256   # a build dropped from the list can only make a deck read as a study, never as clean


def _ts():
    """treestamp.py beside this file, one instance per process (sys.modules), or None. Its DECKS dict is the registry, shared by
    every copy of this module a process loads (rhythm.py loads its own by file location)"""
    if "treestamp" in sys.modules:
        try:
            import treestamp   # (not sys.modules[...]: another thread may still be executing it, and the import waits for that)
            return treestamp
        except ImportError: return None
    with _LOCK_LOCAL:
        here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
        try:
            import treestamp
            return treestamp
        except ImportError:
            return None
        finally:
            sys.path.remove(here)


def _decks():
    t = _ts()
    return t.__dict__.setdefault("DECKS", {}) if t else _DECKS_LOCAL


def _builds():
    """title line -> [(builder, text, outside, environment overrides at the build)], newest last"""
    t = _ts()
    return t.__dict__.setdefault("DECK_BUILDS", {}) if t else _BUILDS_LOCAL


def _lock():
    return getattr(_ts(), "LOCK", _LOCK_LOCAL)


_CTRL = re.compile(r"^\s*(\*|\.(save|meas|measure|print|probe|plot|tran|ac|noise|op|dc|options|option|opt|ic|nodeset|width|temp|end|"
                   r"control|endc|four|sens|tf|pz|disto|csparam)\b)", re.I)


STIM_NODE = "in"   # the amp's input node: a STIMULUS-named element counts as the stimulus only between it and ground
STIMULUS = {"vin", "bin"}   # the input source: what the measurement drives the amp with (a sine, a recording, an AC source), not design


def _circuit_lines(text, built_nodes=None):
    out, ctl = set(), False
    for ln in text.splitlines():
        s = ln.strip()
        if not s: continue
        lo = s.lower()
        if lo.startswith(".control"): ctl = True; continue
        if lo.startswith(".endc"): ctl = False; continue
        if ctl or _CTRL.match(s): continue
        nm = s.split()[0].lower()
        # (2026-12-17) the input source by name AND node: supply()'s rest load is also "BIN" (BIN 0 rn I=...), so a name alone
        # would hide an edit to a design element; only VIN / BIN driving node "in" against ground is the stimulus
        tk = s.split()
        # (or between ground and a node the builder's deck does not have: a registered fixture's own node, e.g. the pickup's pk)
        if nm in STIMULUS and len(tk) >= 3 and "0" in (tk[1].lower(), tk[2].lower()):
            x = tk[2].lower() if tk[1].lower() == "0" else tk[1].lower()
            if x == STIM_NODE or (built_nodes is not None and x not in built_nodes): continue
        if nm in _meas_names(): continue
        out.add(" ".join(s.split()))
    return out


def _meas_names():
    t = _ts()
    m = t.__dict__.setdefault("MEAS", {}) if t else {}
    return {n for names in m.values() for n in names}


def register_measurement(tool, names):
    """(2026-12-17, the lead's ruling) a measurement tool's own injected elements (the hiss tool's noise-equivalent sources: the op-amp
    macros are noiseless), by their exact names, the same on every tree: they are measurement, not design, and the stamp line lists
    them as measurement injections. Any other element changed after the builder still reads as an override."""
    t = _ts()
    if t is None: return
    t.__dict__.setdefault("MEAS", {}).setdefault(tool, set()).update(n.lower() for n in names)


def register(builder, text):
    """a tree deck builder's output, kept for the edit check; returns text unchanged (return ngrun.register("rhythm.netlist", n))"""
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    # (2026-12-17, the lead's ruling) only a module under one of the tree's DECLARED builder roots (treestamp.json, read by
    # treestamp.builder_roots) may vouch for a deck: a script elsewhere registering its own text would hide its added lines from
    # the edit check. A tree that declares no builder root has every deck flagged.
    t = _ts(); roots = t.builder_roots() if t is not None and hasattr(t, "builder_roots") else []
    caller = os.path.realpath(sys._getframe(1).f_code.co_filename)
    if not roots: outside = f"{caller} (the tree declares no builder root in treestamp.json)"
    elif any(caller.startswith(r + os.sep) for r in roots): outside = None
    else: outside = f"{caller} (outside the declared builder roots)"
    b = (builder, text, outside, tuple(t.env_overrides()) if hasattr(t, "env_overrides") else ())
    with _lock():
        _decks()[first] = b[:3]; L = _builds().setdefault(first, [])
        if b in L: L.remove(b)
        L.append(b); del L[:-KEEP_BUILDS]
    return text


def _registered_split(el, ref, got, reftext, text):
    """(2026-12-17) a measurement's series noise at an ideal source: element el is the builder's line with exactly one node X renamed
    to X_n (X_n not a node of the built deck), and a REGISTERED measurement element joins X and X_n. Nothing else on the line may
    differ. Physically the same source with a series injection; anything else stays an override."""
    r = [x for x in ref if x.split()[0] == el]; g = [x for x in got if x.split()[0] == el]
    if len(r) != 1 or len(g) != 1: return False
    rt, gt = r[0].split(), g[0].split()
    if len(rt) != len(gt): return False
    diff = [i for i in range(1, len(rt)) if rt[i].lower() != gt[i].lower()]
    if len(diff) != 1: return False
    i = diff[0]; x = rt[i].lower()
    if gt[i].lower() != x + "_n": return False
    built_nodes = {t.lower() for ln in ref for t in ln.split()[1:3]}
    if x + "_n" in built_nodes: return False
    if sum(1 for ln in got if x + "_n" in (t.lower() for t in ln.split()[1:])) != 1: return False   # one element moved per split
    M = _meas_names()
    for ln in text.splitlines():
        t = ln.split()
        if len(t) >= 3 and t[0].lower() in M and {t[1].lower(), t[2].lower()} == {x, x + "_n"}: return True
    return False


def deck_overrides(text):
    """[] for a deck as its builder returned it; else what was changed after the builder (against the nearest of the title's builds),
    or that it comes from no registered builder"""
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    with _lock():
        L = list(_builds().get(first) or ()); last = _decks().get(first)
    if last is not None and not any(b[:3] == last for b in L): L.append(tuple(last) + ((),))   # (registered by an older copy of this file)
    if not L: return ["deck from no registered builder: its circuit is not identified by any hash"]
    best = None
    for b in reversed(L):
        o, n = _build_overrides(text, b)
        if not o: return []
        if best is None or n < best[1]: best = (o, n)
    return best[0]


def _build_overrides(text, build):
    """(overrides of the deck against one build, how many circuit lines differ)"""
    b, reftext, outside, env = build
    bn = {t.lower() for ln in reftext.splitlines() if ln.strip() and not ln.lstrip().startswith(("*", "."))
          for t in ln.split()[1:3]}
    ref = _circuit_lines(reftext, bn); got = _circuit_lines(text, bn); n = len(ref ^ got)
    if outside: return [f"deck registered as {b} by {outside}: its lines are not covered by net="], n
    # a measurement name may only ADD an element: one that names an element the builder made would exempt a design change
    built = {ln.split()[0].lower() for ln in reftext.splitlines() if ln.strip() and not ln.lstrip().startswith(("*", "."))}
    shadow = sorted(built & _meas_names())
    if shadow: return [f"deck edited after {b}: a measurement injection names its design element {','.join(shadow[:8])}"], n
    # an environment override that was set at the build and is not now: the stamp's own environment check cannot see it
    t = _ts(); gone = [e for e in env if e not in t.env_overrides()] if env else []
    if got == ref: return ([f"deck built with {'; '.join(gone)}"] if gone else []), n
    name = lambda ln: ln.split()[0]
    added, removed = {name(x) for x in got - ref}, {name(x) for x in ref - got}
    ch = sorted(added & removed)
    ch = [e for e in ch if not _registered_split(e, ref, got, reftext, text)]; add = sorted(added - removed); rem = sorted(removed - added)
    parts = ([f"changed {','.join(ch[:8])}{'...' if len(ch) > 8 else ''}"] if ch else []) + \
            ([f"added {','.join(add[:8])}{'...' if len(add) > 8 else ''}"] if add else []) + \
            ([f"removed {','.join(rem[:8])}{'...' if len(rem) > 8 else ''}"] if rem else []) + ([f"built with {'; '.join(gone)}"] if gone else [])
    return ([f"deck edited after {b}: " + "; ".join(parts)] if parts else []), n


def _stamp(src):
    """the stamp of this run (its line printed by treestamp when it changes); None when treestamp.py is not beside this file"""
    treestamp = _ts()
    if treestamp is None: return None
    # a design corner the builder built the deck at (2026-12-17): "* corner leak=sheet70" or blocks' "* leakage corner sheet70:" lines
    corner, stim = {}, {}
    for m in re.finditer(r"^\*\s*(?:corner\s+(\w+)=(\S+)|leakage corner (\S+?):)", src, re.M | re.I):
        if m.group(1): corner[m.group(1).lower()] = m.group(2)
        else: corner["leak"] = m.group(3)
    # (2026-12-17, s13 corner design) the deck's stated stimulus: "* stimulus kind=value" lines (several of one kind join with "+")
    for m in re.finditer(r"^\*\s*stimulus\s+(\w+)=(\S+)", src, re.M | re.I):
        k = m.group(1).lower(); stim[k] = stim[k] + "+" + m.group(2) if k in stim else m.group(2)
    declared = deck_overrides(src)
    try: return treestamp.emit(file=sys.stderr, declared=declared, corner=corner, stim=stim)
    except TypeError:   # an older treestamp.py takes no per-run tags: refuse to vouch rather than drop them
        return {"line": "STAMP unavailable (treestamp.py is older than ngrun.py: the two go together)   STUDY RESULT", "overrides": ["unavailable"]}


def num(s):
    """a SPICE number: 5m, 10u, 1Meg, 2.2e-3, 20k; trailing unit letters after the scale are ignored (5ms, 1kHz)"""
    t = s.strip().lower()
    m = re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)([a-z]*)$", t)
    if not m:
        raise ValueError(s)
    v, u = float(m.group(1)), m.group(2)
    for k, f in SUF:
        if u.startswith(k):
            return v * f
    return v


def _want(kind, args):
    """what the analysis must reach: ('tran', tstop, tol) / ('ac', fstop, ratio_or_step, lin) / (kind,)"""
    a = [x for x in re.split(r"[\s,()]+", args.strip()) if x]
    if kind == "tran":
        a = [x for x in a if x.lower() != "uic"]
        if len(a) < 2:
            raise NgRunError(f"ngrun: cannot read tstop from 'tran {args}'")
        step, stop = num(a[0]), num(a[1])
        return ("tran", stop, max(step, stop * 1e-9))
    if kind in ("ac", "noise"):
        k = next((i for i, x in enumerate(a) if x.lower() in ("dec", "oct", "lin")), None)   # noise: output and source come first
        a = a[k:] if k is not None else a
        if len(a) < 4 or a[0].lower() not in ("dec", "oct", "lin"):
            raise NgRunError(f"ngrun: cannot read the sweep from '{kind} {args}'")
        typ, n, f1, f2 = a[0].lower(), num(a[1]), num(a[2]), num(a[3])
        if typ == "lin":
            return (kind, f2, (f2 - f1) / max(n - 1, 1), True)
        return (kind, f2, (10.0 if typ == "dec" else 2.0) ** (1.0 / max(n, 1)), False)
    return (kind,)


def _split(text):
    lines = text.split("\n")
    c0 = next((i for i, l in enumerate(lines) if l.strip().lower() == ".control"), None)
    c1 = next((i for i, l in enumerate(lines) if l.strip().lower() == ".endc"), None) if c0 is not None else None
    return lines, c0, c1


def _dot_analyses(lines, c0, c1):
    out = []
    for i, l in enumerate(lines):
        if c0 is not None and c0 <= i <= c1:
            continue
        m = re.match(r"^\s*\.(tran|ac|noise|op|dc)\b(.*)$", l, re.I)
        if m:
            out.append((m.group(1).lower(), m.group(2)))
    return out


def _last_row_time(path):
    with open(path, "rb") as f:
        f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 4096)); tail = f.read().decode(errors="replace").strip().split("\n")
    for l in reversed(tail):
        w = l.split()
        if w and not w[0].startswith(("#", "*")):
            return float(w[0])
    return None


def filesource_cover(text, dots, lines, c0, c1, base):
    """XSPICE's filesource starts its table again from its first row once time passes the last row (found 2026-12-16: drive_sweep's
    tables ended one sample before tstop, every source stepped back to t = 0's value and ngspice died 23 us short). A table that does
    not reach the transient's tstop is a step the circuit never had, so the run is refused before it starts"""
    stops = [ _want("tran", a)[1] for k, a in dots if k == "tran"]
    if c0 is not None:
        for l in lines[c0 + 1:c1]:
            w = l.strip().split()
            if w and w[0].lower() == "tran":
                stops.append(_want("tran", l.strip()[4:])[1])
    if not stops:
        return
    stop = max(stops)
    for m in re.finditer(r"filesource\s*\(([^)]*)\)", text, re.I):
        body = m.group(1)
        fm = re.search(r'file\s*=\s*"([^"]+)"', body, re.I)
        if not fm:
            continue
        fp = fm.group(1) if os.path.isabs(fm.group(1)) else os.path.join(base, fm.group(1))
        if re.search(r"timerelative\s*=\s*true", body, re.I):
            raise NgRunError(f"ngrun: filesource {fp} with timerelative=true: its coverage of tstop cannot be checked")
        off = float(re.search(r"timeoffset\s*=\s*([-+0-9.eE]+)", body).group(1)) if re.search(r"timeoffset\s*=\s*([-+0-9.eE]+)", body) else 0.0
        sc = float(re.search(r"timescale\s*=\s*([-+0-9.eE]+)", body).group(1)) if re.search(r"timescale\s*=\s*([-+0-9.eE]+)", body) else 1.0
        if not os.path.exists(fp):
            raise NgRunError(f"ngrun: filesource table {fp} does not exist")
        t = _last_row_time(fp)
        if t is None or t * sc + off < stop:
            raise NgRunError(f"ngrun: filesource table {fp} ends at {(t or 0) * sc + off:.9g} s, before tstop {stop:.9g} s: XSPICE would "
                             f"restart it from its first row; extend the table past tstop")


def _sexpr(node):
    """a settle-list entry as an ngspice vector: a bare node name is v(node); anything with a '(' is taken as written"""
    return node if "(" in node else f"v({node})"


SINGULAR = re.compile(r"singular matrix:?\s*check nodes?\s+(\S+)(?:\s+and\s+(\S+))?", re.I)
SINGULAR_ANY = re.compile(r"singular matrix", re.I)
_FLOAT_DECL = re.compile(r"^\s*\*\s*ngrun\s+floating\s+(\S+)\s+(\S+)", re.I | re.M)


def register_floating_reason(key, text):
    """(2026-12-17) a registered reason a deck may cite to declare a node intentionally floating at DC ('* ngrun floating <node> <key>')"""
    t = _ts()
    reasons = t.__dict__.setdefault("FLOATING", {}) if t else _FLOATING_LOCAL
    reasons[key.lower()] = text


_FLOATING_LOCAL = {}


def _floating_reasons():
    t = _ts()
    return t.__dict__.setdefault("FLOATING", {}) if t else _FLOATING_LOCAL


def singular_nodes(out):
    """the nodes ngspice named in its singular-matrix messages (in order, once each); [''] if it said singular without a node"""
    nodes = []
    for m in SINGULAR.finditer(out):
        for n in m.groups():
            if n and n.lower() not in nodes: nodes.append(n.lower())
    if not nodes and SINGULAR_ANY.search(out): nodes = [""]
    return nodes


def singular_verdict(src, out):
    """(failing nodes, excused {node: reason key}): every named singular node fails unless the deck declares it floating with a
    registered reason"""
    decl = {n.lower(): k.lower() for n, k in _FLOAT_DECL.findall(src)}
    reasons = _floating_reasons()
    bad, excused = [], {}
    for n in singular_nodes(out):
        k = decl.get(n)
        if n and k and k in reasons: excused[n] = k
        else: bad.append(n)
    return bad, excused


def _oplog(path, label, st, excused, stamp):
    p = os.environ.get("NGRUN_OPLOG") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "ngrun_op.log")
    try:
        import time
        with open(p, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')}\t{os.path.abspath(path)}\t{label or ''}\top {st}\t"
                    f"{('floating ' + ','.join(f'{n}:{k}' for n, k in excused.items())) if excused else '-'}\t{(stamp or '')[:120]}\n")
    except OSError:
        pass


def op_status(out):
    """how ngspice reached the operating point, from its own notes: 'fallback' (its transient-op, the start this guard is about),
    'failed', 'source stepping', 'gmin stepping' or 'direct'"""
    if re.search(r"Transient op failed", out):
        return "failed"
    if "Transient op started" in out:
        return "fallback"
    if re.search(r"Source stepping completed", out):
        return "source stepping"
    if re.search(r"gmin stepping completed", out, re.I):
        return "gmin stepping"
    return "direct"


def _settle_lines(settle, pid, control):
    """the measures of the settle list at t0, one per node, named ngrun_s<pid>_<k>"""
    pre = "" if control else "."
    return [f"{pre}meas tran ngrun_s{pid}_{k} find {_sexpr(n)} at={settle['t0']!r}" for k, n in enumerate(settle["ref"])]


def _check_settle(settle):
    if not isinstance(settle, dict) or not {"t0", "tol", "ref"} <= set(settle) or not settle["ref"]:
        raise NgRunError("ngrun: settle must be dict(t0=<start of measurement, s>, tol=<V, or {node: V}>, ref={node: converged V, ...})")
    tol = settle["tol"]
    for n in settle["ref"]:
        t = tol.get(n) if isinstance(tol, dict) else tol
        if t is None or not t > 0:
            raise NgRunError(f"ngrun: settle: no stated tolerance for {n}")


def instrument(text, base=".", settle=None):
    """the netlist with the probes in, and the list of expectations by probe id"""
    if "NGRUN_PROBE" in text or "Bngrun " in text:
        raise NgRunError("ngrun: netlist already instrumented")
    if settle:
        _check_settle(settle)
    lines, c0, c1 = _split(text)
    dots = _dot_analyses(lines, c0, c1)
    filesource_cover(text, dots, lines, c0, c1, base)
    saves = []
    if settle and (any(re.match(r"^\s*\.save\b", l, re.I) for l in lines) or
                   (c0 is not None and any(re.match(r"^\s*save\b", l, re.I) for l in lines[c0 + 1:c1]))):
        saves = [f".save {_sexpr(n)}" for n in settle["ref"]]     # a restricted save list must still hold the settle nodes
    if saves:
        at = c0 if c0 is not None else next((i for i, l in enumerate(lines) if l.strip().lower() == ".end"), len(lines))
        lines = lines[:at] + saves + lines[at:]
        lines, c0, c1 = _split("\n".join(lines))
        if c0 is not None:                 # a control-block 'save' replaces the list: add the settle nodes right after each one
            out = lines[:c0 + 1]
            for l in lines[c0 + 1:c1]:
                out.append(l)
                if re.match(r"^\s*save\b", l, re.I):
                    out.append("save " + " ".join(_sexpr(n) for n in settle["ref"]))
            lines = out + lines[c1:]
            lines, c0, c1 = _split("\n".join(lines))
    exp = {}
    if c0 is None:
        if dots and all(k == "tran" for k, _ in dots) and len(dots) == 1:
            w = _want("tran", dots[0][1]); exp[0] = dict(kind="tran", want=w, nested=False, via="meas",
                                                         uic=bool(re.search(r"\buic\b", dots[0][1], re.I)))
            end = next(i for i, l in enumerate(lines) if l.strip().lower() == ".end") if any(l.strip().lower() == ".end" for l in lines) else len(lines)
            add = ["Bngrun ngrun_t 0 V=time", "Rngrun ngrun_t 0 1G", ".meas tran ngrun_tend max v(ngrun_t)"]
            if any(re.match(r"^\s*\.save\b", l, re.I) for l in lines):
                add.append(".save v(ngrun_t)")
            if settle:
                add += _settle_lines(settle, 0, control=False)
            return "\n".join(lines[:end] + add + lines[end:]), exp
        raise NgRunError(f"ngrun: no .control block and analyses {[k for k, _ in dots]}: the end cannot be checked; give the netlist a "
                         f".control block with run")
    out, depth, pid = lines[:c0 + 1], 0, 0
    for l in lines[c0 + 1:c1]:
        out.append(l)
        w0 = l.strip().split()[0].lower() if l.strip() else ""
        if w0 in NEST_OPEN:
            depth += 1
        elif w0 == "end":
            depth = max(depth - 1, 0)
        if w0 not in ANA + ("run",):
            continue
        if w0 == "run":
            if len(dots) != 1:
                raise NgRunError(f"ngrun: 'run' with {len(dots)} dot analyses ({[k for k, _ in dots]}): one analysis per run, or "
                                 f"name them as control commands")
            kind, args = dots[0]
        else:
            kind, args = w0, l.strip()[len(w0):]
        exp[pid] = dict(kind=kind, want=_want(kind, args), nested=depth > 0, via="probe", uic=bool(re.search(r"\buic\b", args, re.I)))
        out.append(f"echo NGRUN_PROBE {pid} {kind} $curplot")
        if kind == "tran":
            out.append("print time[length(time)-1]")
            if settle:
                out += _settle_lines(settle, pid, control=True)
        elif kind == "ac":
            out.append("print frequency[length(frequency)-1]")
        elif kind == "noise":
            out.append("print onoise_total")
        pid += 1
    if not exp:
        raise NgRunError("ngrun: the .control block runs no analysis")
    return "\n".join(out + lines[c1:]), exp


def _val(s):
    m = re.search(r"=\s*([-+0-9.eE]+)", s)
    return float(m.group(1)) if m else None


def _verify_start(stdout, allout, exp, settle, bad, got):
    """the operating point and the settled start: (op status, settle verdict text)"""
    trans = [e for e in exp.values() if e["kind"] == "tran"]
    st = op_status(allout)
    if trans and all(e.get("uic") for e in trans) and not [e for e in exp.values() if e["kind"] in ("op", "dc", "ac", "noise")]:
        st = "none (uic)" if st == "direct" else st
    got.insert(0, f"op {st}")
    if st == "failed":
        bad.append("the operating point failed (transient op failed too)")
    lin = sorted({e["kind"] for e in exp.values() if e["kind"] in ("ac", "noise", "op", "dc")})
    if st == "fallback" and lin:   # (lead, 2026-12-16, from Hanwell's port) a small-signal or DC result about a fallback point does not count
        bad.append(f"{'/'.join(lin)} about a fallback operating point (ngspice's transient-op): stability, hiss and operating figures "
                   f"rest on the operating point; seed it (.nodeset from op_ref) until it converges")
    if not trans:
        return st
    if settle:
        rows = {}
        for m in re.finditer(r"^ngrun_s(\d+)_(\d+)\s*=\s*([-+0-9.eE]+)", stdout, re.M):
            rows.setdefault(int(m.group(2)), []).append(float(m.group(3)))
        worst = None
        for k, (n, ref) in enumerate(settle["ref"].items()):
            tol = settle["tol"][n] if isinstance(settle["tol"], dict) else settle["tol"]
            vs = rows.get(k)
            if not vs:
                bad.append(f"settle: {n} not measured at t0 {settle['t0']:g} s (not saved, or t0 outside the run)")
                continue
            for v in vs:
                d = v - ref
                if worst is None or abs(d) / tol > abs(worst[1]) / worst[2]:
                    worst = (n, d, tol)
                if abs(d) > tol:
                    bad.append(f"settle: {n} = {v:.6g} V at t0 {settle['t0']:g} s, {d:+.4g} V off its converged {ref:.6g} V (tol {tol:g})")
        if worst:
            got.insert(1, f"settle {len(settle['ref'])} nodes at {settle['t0']:g} s, worst {worst[0]} {worst[1]:+.3g} V (tol {worst[2]:g})")
    elif settle is False:
        got.insert(1, "settle waived" + (" (op fell back)" if st == "fallback" else ""))
    elif st == "fallback" and not all(e.get("uic") for e in trans):
        bad.append("the operating point fell back to ngspice's transient-op and the run has no settled-start check: a level, peak or "
                   "headroom figure from it does not count (settle=dict(t0=, tol=, ref=) from op_ref(), or settle=False if the result is none of those)")
    else:
        got.insert(1, "settle unchecked")
    return st


def verify(stdout, stderr, rc, exp, settle=None, src=""):
    """(ok, report): the return code, the abort markers, singular nodes, the operating point and settled start, and each probe
    against its expectation"""
    bad, got = [], []
    if rc != 0:
        bad.append(f"ngspice exit code {rc}")
    allout = stdout + "\n" + stderr
    sbad, sexc = singular_verdict(src, allout)
    if sbad:
        bad.append("singular matrix: no DC path at node " + ", ".join(n or "(unnamed)" for n in sbad) +
                   " (a model or netlist defect: give the node its DC path; a deliberate float needs '* ngrun floating <node> <registered reason>')")
    if sexc:
        got.append("floating (registered) " + ", ".join(f"{n}:{k}" for n, k in sexc.items()))
    for m in FATAL.finditer(allout):
        ln = allout[allout.rfind("\n", 0, m.start()) + 1: allout.find("\n", m.end()) if allout.find("\n", m.end()) >= 0 else None]
        bad.append(f"abort marker: {ln.strip()[:160]}")
        break
    _verify_start(stdout, allout, exp, settle, bad, got)
    if any(e["via"] == "meas" for e in exp.values()):
        e = exp[0]; m = re.search(r"^ngrun_tend\s*=\s*([-+0-9.eE]+)", stdout, re.M)
        if not m:
            bad.append("tran: the end-time measure is missing (the run did not finish)")
        else:
            t = float(m.group(1)); _, stop, tol = e["want"]; got.append(f"tran end {t:.6g} of {stop:.6g}")
            if t < stop - tol:
                bad.append(f"tran stopped at {t:.6g} s of {stop:.6g} s")
        return (not bad), ("; ".join(got) + ("; FAIL: " + "; ".join(bad) if bad else "")).strip("; ")
    ls = stdout.split("\n"); seen = {k: 0 for k in exp}; prevplot = None
    for i, l in enumerate(ls):
        m = re.match(r"^NGRUN_PROBE (\d+) (\w+) (\S*)", l.strip())
        if not m:
            continue
        pid, kind, plot = int(m.group(1)), m.group(2), m.group(3)
        e = exp[pid]; seen[pid] += 1
        if plot == prevplot:
            bad.append(f"{kind} #{pid}: no new plot ({plot} still current): the analysis did not run")
        prevplot = plot
        if kind == "op" or kind == "dc":
            got.append(f"{kind} {plot}")
            continue
        v = None
        for l2 in ls[i + 1:i + 4]:
            if "NGRUN_PROBE" in l2:
                break
            if "=" in l2:
                v = _val(l2); break
        if v is None:
            bad.append(f"{kind} #{pid}: its end point is missing (the analysis did not finish)")
            continue
        w = e["want"]
        if kind == "tran":
            got.append(f"tran end {v:.6g} of {w[1]:.6g}")
            if v < w[1] - w[2]:
                bad.append(f"tran #{pid} stopped at {v:.6g} s of {w[1]:.6g} s")
        elif kind == "ac":
            lo = (w[1] - w[2]) if w[3] else w[1] / w[2]
            got.append(f"ac end {v:.6g} of {w[1]:.6g}")
            if v < lo * (1 - 1e-9):
                bad.append(f"ac #{pid} ended at {v:.6g} Hz of {w[1]:.6g} Hz")
        elif kind == "noise":
            got.append(f"noise total {v:.4g}")
    for pid, e in exp.items():
        if not seen[pid] and not e["nested"]:
            bad.append(f"{e['kind']} #{pid}: never reported (ngspice stopped before it)")
    rep = "; ".join(got[:4]) + (f" (+{len(got) - 4} more)" if len(got) > 4 else "")
    return (not bad), (rep + ("; FAIL: " + "; ".join(bad[:4]) if bad else "")).strip("; ")


def run(cir, *, cwd=None, nice=None, timeout=None, check=True, text=True, label=None, quiet=False, settle=None):
    """run ngspice -b on the netlist file cir (instrumented in place), verify it, say so; the subprocess result, plus .ngrun_ok,
    .ngrun_report and .ngrun_op (how the operating point was reached). check=True raises NgRunError on a run that does not count.
    nice: the niceness ngspice runs at (absolute: 10 for UH-20's jobs, whatever the caller's own). settle: the settled-start check
    (module docstring): dict(t0=, tol=, ref={node: V}), False (the result is no level, peak or headroom figure), or None."""
    path = cir if cwd is None or os.path.isabs(cir) else os.path.join(cwd, cir)
    src = open(path).read()
    st = _stamp(src)
    inst, exp = instrument(src, base=cwd or os.getcwd(), settle=settle)
    run_path = path + ".ngrun.cir"   # the instrumented copy, beside the original (the same directory for relative .include paths)
    open(run_path, "w").write(inst)
    # nice is the niceness ngspice should END at, not an increment: a caller already at nice 10 asking for 10 adds nothing (nice -n
    # adds to the caller's own, and 10 on top of 10 put ngspice at 20, which UH-20's jobs must never be)
    inc = max(0, int(nice) - os.nice(0)) if nice is not None else 0
    cmd = (["nice", "-n", str(inc)] if inc else []) + ["ngspice", "-b", run_path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired as e:
        msg = f"ngrun: FAIL {label or path}: timed out after {timeout} s"
        print(msg, file=sys.stderr, flush=True)
        if check:
            raise NgRunError(msg) from e
        r = subprocess.CompletedProcess(cmd, -9, e.stdout or "", e.stderr or "")
        r.ngrun_ok, r.ngrun_report, r.ngrun_op = False, "timed out", "unknown"
        r.ngrun_stamp, r.ngrun_study = (st["line"] if st else None), True
        return r
    ok, rep = verify(r.stdout or "", r.stderr or "", r.returncode, exp, settle=settle, src=src)
    allout = (r.stdout or "") + "\n" + (r.stderr or "")
    r.ngrun_ok, r.ngrun_report, r.ngrun_op = ok, rep, op_status(allout)
    r.ngrun_singular = singular_verdict(src, allout)
    _oplog(path, label, r.ngrun_op, r.ngrun_singular[1], st["line"] if st else None)
    r.ngrun_stamp = st["line"] if st else "STAMP unavailable (no treestamp.py beside ngrun.py)   STUDY RESULT"
    r.ngrun_study = (not st) or bool(st.get("overrides"))
    if r.ngrun_study: rep += " [STUDY RESULT: overrides, see the STAMP line]"; r.ngrun_report = rep
    if ok:
        os.remove(run_path)
    else:
        log = path + ".ngrun.log"
        open(log, "w").write(f"returncode {r.returncode}\n{rep}\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}")
        rep += f" (log {log})"
    if not quiet or not ok:
        print(f"ngrun: {'OK' if ok else 'FAIL'} {label or os.path.basename(path)}: {rep}", file=sys.stderr, flush=True)
    if not ok and check:
        raise NgRunError(f"ngrun: {label or path} does not count: {rep}")
    if not text:
        r.stdout = (r.stdout or "").encode(); r.stderr = (r.stderr or "").encode()
    return r


def op_ref(cir, nodes, *, cwd=None, nodeset=None, nice=None, label=None):
    """the converged operating-point values of nodes ({node: V}) for a settle check: the same circuit with its analyses replaced by one
    .op (control block, .tran/.ac/.noise/.dc lines and .ic dropped; .nodeset kept, and nodeset={node: V} adds seeds). Refused
    (NgRunError) if ngspice reaches the point only through its transient-op fallback: that is not a converged value."""
    path = cir if cwd is None or os.path.isabs(cir) else os.path.join(cwd, cir)
    lines, c0, c1 = _split(open(path).read())
    keep = [l for i, l in enumerate(lines) if not (c0 is not None and c0 <= i <= c1)
            and not re.match(r"^\s*\.(tran|ac|noise|op|dc|ic|meas|measure|save|print|probe|four)\b", l, re.I)
            and l.strip().lower() != ".end"]
    seeds = [f".nodeset {_sexpr(n)}={v!r}" for n, v in (nodeset or {}).items()]
    ex = [_sexpr(n) for n in nodes]
    body = keep + seeds + [".control", "op"] + [f"print {e}" for e in ex] + [".endc", ".end"]
    op_path = path + ".ngrun_op.cir"
    open(op_path, "w").write("\n".join(body) + "\n")
    r = run(op_path, cwd=cwd, nice=nice, check=True, label=label or (os.path.basename(path) + " op_ref"), quiet=True)
    if r.ngrun_op in ("fallback", "failed"):
        raise NgRunError(f"ngrun: op_ref {label or path}: the operating point is ngspice's transient-op fallback ({r.ngrun_op}), not a "
                         f"converged value; seed it (nodeset=)")
    out, vals = r.stdout, {}
    for n, e in zip(nodes, ex):
        m = re.search(r"^" + re.escape(e) + r"\s*=\s*([-+0-9.eE]+)", out, re.M | re.I)
        if not m:
            raise NgRunError(f"ngrun: op_ref {label or path}: {e} not printed")
        vals[n] = float(m.group(1))
    os.remove(op_path)
    return vals


def _thread_selftest(d, rounds=25):
    """(2026-12-23) clean, edited, corner and stimulus decks run at once in threads, and a build of the same title inside another run's
    preparation: every run's stamp must be its own. The decks share one title, as a builder's decks do at the same knobs."""
    from concurrent.futures import ThreadPoolExecutor
    head = "thread test deck\n"; body = "V1 a 0 SIN(0 1 1k)\nR1 a b {r}\nC1 b 0 1u\n{tag}.tran 10u 1m\n.control\nrun\n.endc\n.end\n"
    mk = lambda r="1k", tag="": register("selftest.builder", head + body.format(r=r, tag=tag))
    def clean(): return mk()
    def other(): return mk("2k")                                            # the same title at another part: clean
    def edited(): return mk().replace("R1 a b 1k", "R1 a b 470")
    def corner(): return mk("3k", "* corner leak=sheet70\n")
    def stim(): return mk("1k", "* stimulus load=4ohm\n")
    def nested():                                                           # another build and run between this deck's build and its run
        t = mk("4k"); f = os.path.join(d, f"in{threading.get_ident()}.cir"); open(f, "w").write(edited()); run(f, cwd=d, check=False, quiet=True); return t
    want = {"clean": (clean, None, None, None), "other part": (other, None, None, None), "edited": (edited, "changed R1", None, None),
            "corner": (corner, None, "leak:sheet70", None), "stimulus": (stim, None, None, "load:4ohm"), "nested": (nested, None, None, None)}
    wrong = {k: 0 for k in want}; gate = threading.Barrier(len(want)); first = {}
    def job(k, i):
        f = os.path.join(d, f"th_{k.replace(' ', '_')}.cir"); gate.wait(); text = want[k][0]()
        open(f, "w").write(text); gate.wait(); r = run(f, cwd=d, check=False, quiet=True); ln = r.ngrun_stamp
        tag = lambda n: (re.search(rf" {n}=(\S+) ", ln) or [None, None])[1]
        deck = [x for x in ("deck edited", "deck from no") if x in ln]; ed = want[k][1]
        ok = r.ngrun_ok and (ed in ln and ln.count("deck edited") == 1 if ed else not deck) and tag("corner") == want[k][2] and tag("stim") == want[k][3]
        if not ok: wrong[k] += 1; first.setdefault(k, ln)
    err, sys.stderr = sys.stderr, open(os.devnull, "w")
    try:
        with ThreadPoolExecutor(len(want)) as ex:
            for i in range(rounds): [f.result() for f in [ex.submit(job, k, i) for k in want]]
    finally: sys.stderr.close(); sys.stderr = err
    bad = sum(wrong.values())
    print(f"ngrun selftest: {'ok  ' if not bad else 'FAIL'} stamps in {len(want)} threads, {rounds} rounds: wrong stamps "
          + ", ".join(f"{k} {n}" for k, n in wrong.items()) + "".join(f"\n    {k}: [{v[:330]}]" for k, v in first.items()))
    return bool(bad)


def selftest():
    """the wrapper must pass whole runs and refuse every way a run can fall short; python3 ngrun.py --selftest"""
    import tempfile, json
    base = "t\nV1 a 0 SIN(0 1 1k) AC 1\nR1 a b 1k\nC1 b 0 1u\n"
    cases = [("tran", ".tran 10u 5m\n.control\nrun\n.endc\n", True), ("tran, no .control", ".tran 10u 5m\n", True),
             ("ac", ".ac dec 5 10 20k\n.control\nrun\n.endc\n", True), ("noise", ".noise v(b) V1 dec 5 10 20k\n.control\nrun\n.endc\n", True),
             ("tran, op, ac as commands", ".control\ntran 10u 5m\nop\nac lin 11 0 20k\n.endc\n", True),
             ("tran in a loop", ".control\nforeach r 1k 2k\nalter R1 $r\ntran 10u 5m\nend\n.endc\n", True),
             ("tran stopped early", ".control\nstop when time > 2m\ntran 10u 5m\n.endc\n", False),
             ("noise with nothing saved", ".noise v(b) V1 dec 5 10 20k\n.control\nsave v(b)\nrun\n.endc\n", False),
             ("tstart past tstop", ".tran 10u 5m 6m\n.control\nrun\n.endc\n", False),
             ("bad element", "X9 a b nosuch\n.tran 10u 5m\n.control\nrun\n.endc\n", False),
             ("filesource table short of tstop", "AFS %v([f]) MFS\n.model MFS filesource (file=\"fs.txt\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 "
              "timerelative=false amplstep=false)\nRFS f 0 1k\n.tran 10u 5m\n.control\nrun\n.endc\n", False),
             ("filesource table past tstop", "AFS %v([f]) MFS\n.model MFS filesource (file=\"fl.txt\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 "
              "timerelative=false amplstep=false)\nRFS f 0 1k\n.tran 10u 5m\n.control\nrun\n.endc\n", True)]
    # the settled start: a 1 Meg / 10 uF slow node (tau 10 s) behind a 0.6 V diode rest; the options force ngspice past its direct
    # point and both steppings into its transient-op, which starts the slow node near 0 (found 2026-12-16 on the WIDE run, vref)
    slow = "s\nV1 vcc 0 15\nR1 vcc m 100k\nR2 m 0 100k\nD1 m 0 dmod\nRs m s 1Meg\nCs s 0 10u\n.model dmod d(is=1e-14)\n"
    force = ".options noopiter gminsteps=0 srcsteps=0\n"
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "conv.cir"), "w").write(slow + ".tran 1m 20m\n.end\n")
        ref = op_ref("conv.cir", ["s", "m"], cwd=d)
        ok_ref = abs(ref["s"] - 0.6039) < 2e-3
        print(f"ngrun selftest: {'ok  ' if ok_ref else 'FAIL'} op_ref converged: s {ref['s']:.5g} V"); bad += not ok_ref
        st = dict(t0=10e-3, tol=0.01, ref=ref)
        cases += [("fallback start, no settle check", slow + force, ".tran 1m 20m\n.control\nrun\n.endc\n", False, {}),
                  ("fallback start, settle check off", slow + force, ".tran 1m 20m\n.control\nrun\n.endc\n", False, dict(settle=st)),
                  ("fallback start, no .control, settle check off", slow + force, ".tran 1m 20m\n", False, dict(settle=st)),
                  ("fallback start, settle waived", slow + force, ".tran 1m 20m\n.control\nrun\n.endc\n", True, dict(settle=False)),
                  ("converged start, settle check", slow, ".tran 1m 20m\n.control\nrun\n.endc\n", True, dict(settle=st)),
                  ("converged start, no .control, settle check", slow, ".tran 1m 20m\n", True, dict(settle=st)),
                  ("converged start, restricted save, settle check", slow, ".control\nsave v(m)\ntran 1m 20m\n.endc\n", True, dict(settle=st)),
                  ("converged start, settle in a loop", slow, ".control\nforeach r 1Meg 2Meg\nalter Rs $r\ntran 1m 20m\nend\n.endc\n", True, dict(settle=st)),
                  ("settle t0 past tstop", slow, ".tran 1m 20m\n.control\nrun\n.endc\n", False, dict(settle=dict(st, t0=30e-3))),
                  ("uic start, settle waived", slow, ".tran 1m 20m uic\n.control\nrun\n.endc\n", True, dict(settle=False)),
                  ("ac about a converged point", slow.replace("V1 vcc 0 15", "V1 vcc 0 15 AC 1"), ".ac dec 5 1 1k\n.control\nrun\n.endc\n", True, {}),
                  ("ac about a fallback point", slow.replace("V1 vcc 0 15", "V1 vcc 0 15 AC 1") + force, ".ac dec 5 1 1k\n.control\nrun\n.endc\n", False, {}),
                  ("noise about a fallback point", slow.replace("V1 vcc 0 15", "V1 vcc 0 15 AC 1") + force, ".noise v(m) V1 dec 5 10 20k\n.control\nrun\n.endc\n", False, {}),
                  ("op that fell back", slow + force, ".control\nop\n.endc\n", False, {})]
        for i, c in enumerate(cases):
            name, tail, want = c[0], c[-3] if len(c) == 5 else c[1], c[-2] if len(c) == 5 else c[2]
            head, kw = (c[1], c[4]) if len(c) == 5 else (base, {})
            f = os.path.join(d, f"c{i}.cir"); open(f, "w").write(head + tail + ".end\n")
            open(os.path.join(d, "fs.txt"), "w").write("0 0\n0.004 1\n"); open(os.path.join(d, "fl.txt"), "w").write("0 0\n0.006 1\n")
            try:
                r = run(f, cwd=d, check=False, quiet=True, **kw); got, rep = r.ngrun_ok, r.ngrun_report
            except NgRunError as e:
                got, rep = False, str(e)
            print(f"ngrun selftest: {'ok  ' if got == want else 'FAIL'} {name}: {'counts' if got else 'refused'}"
                  + (f"  [{rep[:150]}]" if len(c) == 5 else "")); bad += got != want
        # (2026-12-17) a node with no DC path: refused, named; excused only by a deck declaration citing a registered reason
        flo = "f\nV1 a 0 1\nR1 a b 1k\nC1 b c 1u\nC2 c 0 1u\n"
        register_floating_reason("selftest.coupled", "selftest: a capacitive divider's midpoint, AC only")
        old_log = os.environ.get("NGRUN_OPLOG"); os.environ["NGRUN_OPLOG"] = os.path.join(d, "op.log")
        for name, text, want, frag in (
                ("op over a singular node (gmin / fallback)", flo + ".control\nop\n.endc\n", False, "node c"),
                ("tran over a singular node, settle waived", flo + ".tran 10u 1m\n.control\nrun\n.endc\n", False, "node c"),
                ("singular node declared with a registered reason (tran, settle waived)", flo + "* ngrun floating c selftest.coupled\n.tran 10u 1m\n.control\nrun\n.endc\n", True, "floating (registered) c"),
                ("singular node declared with an unregistered reason", flo + "* ngrun floating c no.such.reason\n.control\nop\n.endc\n", False, "node c"),
                ("another node declared, c still singular", flo + "* ngrun floating b selftest.coupled\n.control\nop\n.endc\n", False, "node c"),
                ("gmin stepping without a singular node is allowed", slow + ".options noopiter\n.control\nop\n.endc\n", True, None)):
            f = os.path.join(d, "flo.cir"); open(f, "w").write(text + ".end\n")
            r = run(f, cwd=d, check=False, quiet=True, settle=False if ".tran" in text else None)
            ok = (r.ngrun_ok == want) and (frag is None or frag in r.ngrun_report)
            print(f"ngrun selftest: {'ok  ' if ok else 'FAIL'} {name}: {'counts' if r.ngrun_ok else 'refused'}  [op {r.ngrun_op}; "
                  f"{r.ngrun_report[:120]}]"); bad += not ok
        logged = open(os.path.join(d, "op.log")).read().count("\n") if os.path.exists(os.path.join(d, "op.log")) else 0
        okl = logged >= 6
        print(f"ngrun selftest: {'ok  ' if okl else 'FAIL'} the op method is logged per deck ({logged} lines)"); bad += not okl
        if old_log is None: os.environ.pop("NGRUN_OPLOG", None)
        else: os.environ["NGRUN_OPLOG"] = old_log
        open(os.path.join(d, "fb.cir"), "w").write(slow + force + ".tran 1m 20m\n.end\n")
        try:
            op_ref("fb.cir", ["s"], cwd=d); got = True
        except NgRunError:
            got = False
        print(f"ngrun selftest: {'ok  ' if not got else 'FAIL'} op_ref on a fallback point: {'accepted' if got else 'refused'}"); bad += got
        # the tree stamp's deck check: a registered builder's deck run as built is not a study; one with an element changed or
        # added after the builder is, and names it; added measurements and analyses are not overrides
        # the stamp cases run under a declared builder root (this file's directory), restored afterwards
        ts = _ts(); cfgp = os.path.join(ts._ROOT, ts.CONFIG); had = os.path.exists(cfgp); saved = open(cfgp).read() if had else None
        here = os.path.dirname(os.path.realpath(__file__))
        json.dump({"builder_roots": [os.path.relpath(here, ts._ROOT)]}, open(cfgp, "w"))
        deck = "stamp test deck\nV1 a 0 SIN(0 1 1k)\nR1 a b 1k\nC1 b 0 1u\n.tran 10u 5m\n.control\nrun\n.endc\n.end\n"
        register("selftest.builder", deck); register_measurement("selftest.hiss", ["RENZTEST", "EZTEST"])
        for name, text, want_study, want_txt in (
                ("deck as built", deck, False, None),
                ("deck with a measurement added", deck.replace(".tran", ".meas tran vmax max v(b)\n.save v(b)\n.tran"), False, None),
                ("deck with the stimulus swapped", deck.replace("V1 a 0 SIN(0 1 1k)", "VIN in 0 DC 0 AC 1\nV1 a 0 SIN(0 1 1k)"), False, None),
                ("deck with a registered noise injection", deck.replace("C1 b 0 1u", "C1 b 0 1u\nRENZTEST b 0 1Meg"), False, None),
                ("deck with an unregistered injection", deck.replace("C1 b 0 1u", "C1 b 0 1u\nRENZOTHER b 0 1Meg"), True, "added RENZOTHER"),
                ("deck with R1 changed", deck.replace("R1 a b 1k", "R1 a b 470"), True, "changed R1"),
                ("a design element named like the stimulus, changed", deck.replace("C1 b 0 1u", "C1 b 0 1u\nBIN 0 b I=1m"), True, "added BIN"),
                ("the stimulus moved onto a fixture's own node", deck.replace("V1 a 0 SIN(0 1 1k)", "VIN pk 0 DC 0 AC 1\nV1 a 0 SIN(0 1 1k)"), False, None),
                ("deck with an element added", deck.replace("C1 b 0 1u", "C1 b 0 1u\nRX b 0 10k"), True, "added RX"),
                ("a registered series split at a source", deck.replace("V1 a 0", "V1 a_n 0").replace("C1 b 0 1u", "C1 b 0 1u\nEZTEST a a_n 0 0"), False, None),
                ("a split with no registered element", deck.replace("V1 a 0", "V1 a_n 0").replace("C1 b 0 1u", "C1 b 0 1u\nEZOTHER a a_n 0 0"), True, "changed V1"),
                ("a split that also changes a value", deck.replace("V1 a 0 SIN(0 1 1k)", "V1 a_n 0 SIN(0 2 1k)").replace("C1 b 0 1u", "C1 b 0 1u\nEZTEST a a_n 0 0"), True, "changed V1"),
                ("a deck built at a named corner", deck.replace("R1 a b 1k", "* corner leak=sheet70\nR1 a b 1k"), False, None),
                ("a measurement name shadowing a design element", "SHADOW", True, "names its design element")):
            if text == "SHADOW":
                register_measurement("selftest.bad", ["C1"]); text = deck.replace("C1 b 0 1u", "C1 b 0 2u")
            f = os.path.join(d, "stamp.cir"); open(f, "w").write(text)
            r = run(f, cwd=d, check=False, quiet=True)
            study = bool(r.ngrun_study) and ("unavailable" not in r.ngrun_stamp)
            deck_flag = "deck edited" in r.ngrun_stamp
            ok = (deck_flag == want_study) and (want_txt is None or want_txt in r.ngrun_stamp)
            print(f"ngrun selftest: {'ok  ' if ok else 'FAIL'} stamp, {name}: {'deck override' if deck_flag else 'no deck override'}"
                  f"  [{r.ngrun_stamp[:160]}]"); bad += not ok
        ts.__dict__["MEAS"].pop("selftest.bad", None)   # (C1 registered as a measurement above: it would shadow the decks below)
        bad += _thread_selftest(d)
        # a deck built under an environment override that is gone at the run is still that override's deck
        names = ts._env_names(os.path.realpath(ts._ROOT)); had_nm = "NGRUN_SELFTEST_ENV" in names; names.add("NGRUN_SELFTEST_ENV"); os.environ["NGRUN_SELFTEST_ENV"] = "x"
        text = register("selftest.builder", deck.replace("stamp test deck", "env test deck")); f = os.path.join(d, "stamp.cir"); open(f, "w").write(text); del os.environ["NGRUN_SELFTEST_ENV"]
        got = run(f, cwd=d, check=False, quiet=True).ngrun_stamp; register("selftest.builder", text); again = run(f, cwd=d, check=False, quiet=True).ngrun_stamp
        if not had_nm: names.discard("NGRUN_SELFTEST_ENV")
        ok = "built with env NGRUN_SELFTEST_ENV=x" in got and "built with" not in again
        print(f"ngrun selftest: {'ok  ' if ok else 'FAIL'} stamp, built under an environment override, run without it: {'deck override' if 'built with' in got else 'no deck override'}; built again without it: {'deck override' if 'built with' in again else 'no deck override'}"); bad += not ok
        # a builder outside hardware/spice registering its own deck: an override however unchanged the deck is
        outdeck = deck.replace("stamp test deck", "outside builder deck")
        ext = os.path.join(d, "extbuilder.py"); open(ext, "w").write("def build(reg, text):\n    return reg('ext.builder', text)\n")
        ns = {}; exec(compile(open(ext).read(), ext, "exec"), ns); ns["build"](register, outdeck)
        f = os.path.join(d, "stamp.cir"); open(f, "w").write(outdeck)
        r = run(f, cwd=d, check=False, quiet=True)
        ok = "outside the declared builder roots" in r.ngrun_stamp or "declares no builder root" in r.ngrun_stamp
        print(f"ngrun selftest: {'ok  ' if ok else 'FAIL'} stamp, a deck registered from outside the builder roots: "
              f"{'deck override' if ok else 'no deck override'}  [{r.ngrun_stamp[:160]}]"); bad += not ok
        # the builder root is the tree's declared setting: honored when declared, everything flagged when not
        try:
            for label, cfg, who, want_flag, frag in (
                    ("declared root honored", {"builder_roots": [os.path.relpath(here, ts._ROOT)]}, "self", False, None),
                    ("undeclared root flags everything", {}, "self", True, "declares no builder root"),
                    ("a file outside the declared root flagged", {"builder_roots": [os.path.relpath(here, ts._ROOT)]}, "ext", True, "outside the declared builder roots")):
                if cfg: json.dump(cfg, open(cfgp, "w"))
                elif os.path.exists(cfgp): os.remove(cfgp)
                dk = deck.replace("stamp test deck", f"root case {label}")
                if who == "self": register("selftest.builder", dk)
                else: ns["build"](register, dk)
                open(f, "w").write(dk); r = run(f, cwd=d, check=False, quiet=True)
                flag = "registered as" in r.ngrun_stamp
                ok = flag == want_flag and (frag is None or frag in r.ngrun_stamp)
                print(f"ngrun selftest: {'ok  ' if ok else 'FAIL'} builder root, {label}: {'flagged' if flag else 'not flagged'}"
                      f"  [{r.ngrun_stamp[:170]}]"); bad += not ok
            open(f, "w").write("never registered deck\n" + "\n".join(deck.splitlines()[1:]) + "\n"); r = run(f, cwd=d, check=False, quiet=True)
            ok = "deck from no registered builder" in r.ngrun_stamp
            print(f"ngrun selftest: {'ok  ' if ok else 'FAIL'} stamp, a deck from no registered builder: {'flagged' if ok else 'not flagged'}"); bad += not ok
        finally:
            if had: open(cfgp, "w").write(saved)
            elif os.path.exists(cfgp): os.remove(cfgp)
    return bad


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(1 if selftest() else 0)
    ok = True
    for c in sys.argv[1:]:
        try:
            ok &= run(c, check=False).ngrun_ok
        except NgRunError as e:
            print(f"ngrun: FAIL {c}: refused: {e}", file=sys.stderr); ok = False
    sys.exit(0 if ok else 1)
