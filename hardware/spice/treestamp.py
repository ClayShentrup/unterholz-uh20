#!/usr/bin/env python3
"""treestamp.py: which design a figure was computed on (2026-12-16, the lead's ruling after Hanwell's tree audit).

Every figure-producing tool prints one stamp line naming the tree it ran on:

  STAMP tree=<git branch@sha clean|dirty, or scratch:<path>> net=<8 hex> const=<8 hex> eng=<8 hex> overrides=none

  net    SHA-256 over hardware/spice (the netlist source: blocks, pots, rhythm, supply, the .lib/.cir/.inc models, ngrun itself)
  const  SHA-256 over the design constants and limits: tests/sanity/uh20.json and every .json under hardware/
  eng    SHA-256 over the engine: the spec's engine_sources globs (the same digest as amp_sanity --stamp and check_fresh)
  ver    SHA-256 over the tree's verify tools: the "verify_globs" of treestamp.json ("none" when the tree declares none)

treestamp.json at the tree root (2026-12-17, the lead's ruling on builder provenance) is the tree's stamp configuration, read from
this one place and hashed into const=:
  {"builder_roots": ["hardware/spice"], "verify_globs": ["hardware/verify/**/*"]}
optional, for other layouts (the UH-20 values are the defaults): "net_globs" (["hardware/spice/**/*"]), "const_globs"
(["tests/sanity/uh20.json", "hardware/**/*.json"]; treestamp.json itself is always added), "engine_spec" ("tests/sanity/uh20.json",
whose engine_sources globs give eng=).
builder_roots: the directories whose modules may register a deck with ngrun.register(); a deck registered from anywhere else,
and every deck of a tree that declares no builder root, stamps as an override (ngrun.deck_overrides). Each amp declares its own
layout here; no path is assumed.

A figure is a design figure only when its stamp line says overrides=none. Anything else prints

  STAMP ... overrides=<n>: <what>   STUDY RESULT

and the figure is a study result and is called that. Overrides found mechanically:
  - environment variables the tree's own code reads (os.environ / getenv in hardware/, tools/, tests/), set in this process,
    other than plumbing (paths, job counts, CI flags: BENIGN below);
  - a tree module loaded from outside the tree (a scratch copy of blocks.py, pots.py ... shadowing the tree's own);
  - a tree module patched at run time: a function whose code was defined elsewhere (a monkeypatch), or a plain module-level
    constant (number, string, tuple, list, dict) whose value differs from a fresh execution of the module's own file;
  - anything a tool declares itself with treestamp.override(name, detail): a tool that edits a deck's text after the tree's
    builder returns it MUST declare it, since no check can see a string edit.

Use:
  import treestamp; treestamp.emit()          # prints the line when it differs from the last one printed in this process
  treestamp.override("RRF1", "1M -> 470k")    # a declared override
  python3 treestamp.py [ROOT]                 # the stamp of a tree from the shell
  python3 treestamp.py --selftest             # proves each override kind is caught and a clean tree reads overrides=none
What belongs to ONE run (a deck's text edits, its corner and stimulus tags) is passed to stamp() / emit() by that run
(declared=, corner=, stim=) and is never kept in this module: several threads of one process may stamp different decks at once
(2026-12-23). override(), CORNER and STIM are for what holds for the whole process.
ngrun.run() calls emit() before every run and check_fresh.assert_fresh() calls it, so every SPICE figure and every engine
measurement that checks its binary is stamped without further edits."""
import glob, hashlib, json, os, re, subprocess, sys, threading, types

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(HERE)) if os.path.basename(HERE) == "spice" else os.path.dirname(HERE)
BENIGN = {"HOME", "TMPDIR", "TMP", "TEMP", "PATH", "PWD", "USER", "SHELL", "LANG", "OUT", "OUTDIR", "SPICE_JOBS", "JOBS",
          "AMP_SANITY_CI", "CI", "GITHUB_ACTIONS", "NICE", "PY", "PYTHON", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
          "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "MCJSON", "NGSPICE", "SPICE_LIB_DIR"}
LOCK = threading.RLock()   # the shared caches, the deck registry and the printed line (ngrun takes it too)
_declared = []   # override(): what a tool declares for the whole process
STIM = {}    # a stated stimulus for the whole process (kind -> value), printed as stim=, not an override; a deck's own comes with its run
CORNER = {}  # a named design corner for the whole process (kind -> name); a deck's own comes with its run
MEAS = {}    # ngrun.register_measurement(): a measurement tool's injected elements by exact name (tool -> set), listed in the stamp
DECKS = {}   # ngrun.register(): a tree deck builder's latest output by its title line, for ngrun's edit check (one registry per process)
DECK_BUILDS = {}   # ngrun.register(): the builds kept per title line (the same title at other parts, corners or input files), newest last
_last = None
_cache = {}


def _digest(root, globs, exclude=("__pycache__",)):
    files = sorted({f for g in globs for f in glob.glob(os.path.join(root, g), recursive=True)
                    if os.path.isfile(f) and not any(x in f.split(os.sep) for x in exclude)})
    h = hashlib.sha256()
    for f in files:
        h.update(os.path.relpath(f, root).encode() + b"\0"); h.update(open(f, "rb").read()); h.update(b"\0")
    return h.hexdigest(), len(files)


CONFIG = "treestamp.json"


def config(root=None):
    """the tree's stamp configuration (treestamp.json at its root), {} when it has none or it does not parse"""
    try: return json.load(open(os.path.join(os.path.realpath(root or _ROOT), CONFIG)))
    except Exception: return {}


def builder_roots(root=None):
    """the declared builder directories, real paths; [] when the tree declares none (then every deck is flagged)"""
    r = os.path.realpath(root or _ROOT)
    return [os.path.realpath(os.path.join(r, d)) for d in (config(r).get("builder_roots") or []) if isinstance(d, str) and d.strip()]


def _engine_globs(root):
    try: return json.load(open(os.path.join(root, config(root).get("engine_spec") or os.path.join("tests", "sanity", "uh20.json")))).get("engine_sources") or []
    except Exception: return []


def _tree_label(root):
    try:
        top = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        if top.returncode != 0 or os.path.realpath(top.stdout.strip()) != os.path.realpath(root): raise RuntimeError
        sha = subprocess.run(["git", "-C", root, "rev-parse", "--short=9", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
        br = subprocess.run(["git", "-C", root, "branch", "--show-current"], capture_output=True, text=True, timeout=10).stdout.strip() or "detached"
        st = subprocess.run(["git", "-C", root, "status", "--porcelain", "--", "hardware", "source", "tools", "tests"],
                            capture_output=True, text=True, timeout=30).stdout.strip()
        return f"{br}@{sha} {'dirty' if st else 'clean'}"
    except Exception:
        return "scratch:" + root.replace(os.path.expanduser("~"), "~")


def _env_names(root):
    """names the tree's own code reads from the environment"""
    if root in _cache.get("env", {}): return _cache["env"][root]   # (a second thread at worst reads the files once more)
    names = set(); pat = re.compile(r"""(?:environ(?:\.get)?\s*[\(\[]\s*|getenv\s*\(\s*)["']([A-Za-z0-9_]+)["']""")
    for g in ("hardware/**/*.py", "tools/*.py", "tests/**/*.py"):
        for f in glob.glob(os.path.join(root, g), recursive=True):
            if "__pycache__" in f or os.path.basename(f) == "treestamp.py": continue
            try: names.update(pat.findall(open(f, errors="replace").read()))
            except Exception: pass
    _cache.setdefault("env", {})[root] = names
    return names


def _plain(v):
    return isinstance(v, (int, float, str, bool, tuple, list, dict, type(None))) and len(repr(v)) < 20000


def _fresh_globals(path):
    """module-level plain values of a fresh execution of the file (its imports resolve as the process has them)"""
    key = (path, os.path.getmtime(path))
    if key in _cache: return _cache[key]
    # (2026-12-23) the file's own prints are muted by name: swapping sys.stdout is process-wide and swallowed other threads' lines
    g = {"__name__": "_treestamp_fresh", "__file__": path, "print": lambda *a, **k: None}
    try:
        exec(compile(open(path).read(), path, "exec"), g)
        out = {k: v for k, v in g.items() if not k.startswith("_") and _plain(v)}
    except BaseException as e:
        out = None
    _cache[key] = out
    return out


def _module_overrides(root):
    out = []
    spice = os.path.join(root, "hardware", "spice"); verify = os.path.join(root, "hardware", "verify")
    tree_mods = {os.path.splitext(os.path.basename(f))[0] for d in (spice, verify) for f in glob.glob(os.path.join(d, "*.py"))}
    tree_mods.discard("treestamp")
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        if not f or name not in tree_mods: continue
        f = os.path.realpath(f)
        if not (f.startswith(os.path.realpath(spice) + os.sep) or f.startswith(os.path.realpath(verify) + os.sep)):
            own = next((os.path.join(d, name + ".py") for d in (spice, verify) if os.path.isfile(os.path.join(d, name + ".py"))), None)
            fs = f[:-1] if f.endswith(".pyc") else f
            try: same = own is not None and open(own, "rb").read() == open(fs, "rb").read()
            except OSError: same = False
            if not same: out.append(f"module {name} loaded from {f.replace(os.path.expanduser('~'), '~')}, not the tree's")
            continue   # (a byte-identical copy of the tree's own file is the tree's code: no override)
        src = f[:-1] if f.endswith(".pyc") else f
        for k, v in list(vars(m).items()):
            if isinstance(v, types.FunctionType) and getattr(v, "__module__", None) == name:
                cf = os.path.realpath(v.__code__.co_filename)
                if cf != src: out.append(f"{name}.{k} patched (defined in {os.path.basename(cf)})")
            elif isinstance(v, types.FunctionType) and k in getattr(m, "__dict__", {}) and not k.startswith("_"):
                cf = os.path.realpath(v.__code__.co_filename)
                if cf != src and os.path.dirname(cf) not in (os.path.realpath(spice), os.path.realpath(verify)) and \
                        "site-packages" not in cf and "/lib/python" not in cf:
                    out.append(f"{name}.{k} replaced by a function from {os.path.basename(cf)}")
        if not src.startswith(os.path.realpath(spice) + os.sep): continue   # (verify tools: the shadow check only; their settings are no design)
        fresh = _fresh_globals(src)
        if fresh is None: continue
        for k, v0 in fresh.items():
            if k in vars(m):
                v = vars(m)[k]
                try: same = (v == v0) if _plain(v) else True
                except Exception: same = True
                if not same: out.append(f"{name}.{k} = {repr(v)[:60]} (file: {repr(v0)[:60]})")
    return out


def env_overrides(root=None):
    """the environment variables the tree's code reads that are set now, other than plumbing: ["env NAME=value", ...]"""
    return [f"env {k}={os.environ[k][:40]}" for k in sorted(_env_names(os.path.realpath(root or _ROOT))) if k in os.environ and k not in BENIGN]


def override(name, detail=""):
    """declare, for the whole process, an override the checks cannot see (a deck text edit, an injected element)"""
    _declared.append(f"{name}{': ' + str(detail) if detail else ''}")


def stamp(root=None, declared=(), corner=None, stim=None):
    """the stamp of the tree now; declared, corner, stim: this run's own overrides and tags, added to the process's"""
    root = os.path.realpath(root or _ROOT); corner = {**CORNER, **(corner or {})}; stim = {**STIM, **(stim or {})}
    cfg = config(root)
    net, nn = _digest(root, cfg.get("net_globs") or ["hardware/spice/**/*"])
    const, nc = _digest(root, (cfg.get("const_globs") or ["tests/sanity/uh20.json", "hardware/**/*.json"]) + [CONFIG])
    eng, ne = _digest(root, _engine_globs(root))
    vg = config(root).get("verify_globs") or []
    ver, nv = _digest(root, vg) if vg else ("none", 0)
    ov = env_overrides(root)
    with LOCK: ov += _module_overrides(root)
    ov += [f"declared {d}" for d in list(_declared) + list(declared)]
    d = {"tree": _tree_label(root), "root": root, "net": net[:8], "const": const[:8], "eng": eng[:8] if ne else "none",
         "ver": ver[:8] if nv else "none", "files": {"net": nn, "const": nc, "eng": ne, "ver": nv}, "overrides": ov}
    line = f"STAMP tree={d['tree']} net={d['net']} const={d['const']} eng={d['eng']} ver={d['ver']} "
    if corner: line += "corner=" + ";".join(f"{k}:{v}" for k, v in sorted(corner.items())) + " "
    if stim: line += "stim=" + ";".join(f"{k}:{v}" for k, v in sorted(stim.items())) + " "
    if MEAS: line += "meas=" + ",".join(f"{t}({len(n)})" for t, n in sorted(MEAS.items())) + " "
    line += "overrides=none" if not ov else f"overrides={len(ov)}: " + "; ".join(ov) + "   STUDY RESULT"
    d["line"] = line
    return d


def emit(root=None, file=None, declared=(), corner=None, stim=None):
    """print the stamp line when it differs from the last one printed by this process; returns the stamp dict (this run's own)"""
    global _last
    try: d = stamp(root, declared, corner, stim)
    except Exception as e: d = {"line": f"STAMP unavailable ({e})   STUDY RESULT", "overrides": ["unavailable"]}
    with LOCK:
        if d["line"] != _last:
            print(d["line"], file=file or sys.stdout, flush=True); _last = d["line"]
    return d


def selftest():
    import shutil, tempfile, importlib
    fails = 0
    def chk(name, ok, detail=""):
        nonlocal fails; fails += not ok; print(f"  {'ok ' if ok else 'FAIL'} {name} {detail}")
    t = tempfile.mkdtemp(prefix="treestamp_")
    try:
        sp = os.path.join(t, "hardware", "spice"); os.makedirs(sp); os.makedirs(os.path.join(t, "tests", "sanity")); os.makedirs(os.path.join(t, "source"))
        open(os.path.join(sp, "tsblk.py"), "w").write("import os\nR1 = 1000.0\nMODE = os.environ.get('TS_MODE_X', 'a')\ndef deck():\n    return f'R1 a b {R1}'\n")
        json.dump({"engine_sources": ["source/*.h"]}, open(os.path.join(t, "tests", "sanity", "uh20.json"), "w"))
        open(os.path.join(t, "source", "e.h"), "w").write("int g = 1;")
        sys.path.insert(0, sp); os.environ.pop("TS_MODE_X", None)
        m = importlib.import_module("tsblk")
        s0 = stamp(t); chk("clean tree reads overrides=none", s0["overrides"] == [], s0["line"])
        chk("scratch tree labeled", s0["tree"].startswith("scratch:"), s0["tree"])
        os.environ["TS_MODE_X"] = "b"; s = stamp(t); chk("env override caught", any("TS_MODE_X" in o for o in s["overrides"]), s["line"]); del os.environ["TS_MODE_X"]
        m.R1 = 470.0; s = stamp(t); chk("constant patch caught", any("tsblk.R1" in o for o in s["overrides"]), s["line"]); m.R1 = 1000.0
        old = m.deck; m.deck = lambda: "R1 a b 470"; s = stamp(t)
        chk("function patch caught", any("tsblk.deck" in o for o in s["overrides"]), s["line"]); m.deck = old
        chk("restored reads none", stamp(t)["overrides"] == [])
        open(os.path.join(sp, "tsblk.py"), "a").write("# edit\n"); s1 = stamp(t); chk("netlist edit moves net", s1["net"] != s0["net"])
        open(os.path.join(t, "source", "e.h"), "a").write("//"); chk("engine edit moves eng", stamp(t)["eng"] != s0["eng"])
        sh = os.path.join(t, "scratchcopy"); os.makedirs(sh); shutil.copy(os.path.join(sp, "tsblk.py"), sh)
        del sys.modules["tsblk"]; sys.path.insert(0, sh); importlib.import_module("tsblk")
        chk("byte-identical copy is the tree's code", not any("loaded from" in o for o in stamp(t)["overrides"]))
        sys.path.remove(sh); del sys.modules["tsblk"]
        open(os.path.join(sh, "tsblk.py"), "a").write("R1 = 470.0\n")
        sys.path.insert(0, sh); importlib.import_module("tsblk")
        s = stamp(t); chk("shadowing scratch module caught", any("loaded from" in o for o in s["overrides"]), s["line"])
        sys.path.remove(sh); del sys.modules["tsblk"]; importlib.import_module("tsblk")
        override("deck text", "RRF1 1M -> 470k"); s = stamp(t); chk("declared override printed", any("declared deck text" in o for o in s["overrides"]), s["line"])
        _declared.clear()
        chk("STUDY RESULT marked", "STUDY RESULT" in s["line"])
        s = stamp(t, declared=["one run's edit"], corner={"leak": "x"}, stim={"load": "y"}); s9 = stamp(t)
        chk("a run's own override and tags are in its stamp", "declared one run's edit" in s["line"] and "corner=leak:x" in s["line"] and "stim=load:y" in s["line"], s["line"])
        chk("and in no other", s9["overrides"] == [] and "corner=" not in s9["line"] and "stim=" not in s9["line"], s9["line"])
        chk("no treestamp.json: no builder roots, ver=none", builder_roots(t) == [] and stamp(t)["ver"] == "none")
        vd = os.path.join(t, "hardware", "verify"); os.makedirs(vd); open(os.path.join(vd, "v.py"), "w").write("x = 1\n")
        c0 = stamp(t)["const"]
        json.dump({"builder_roots": ["hardware/spice"], "verify_globs": ["hardware/verify/**/*"]}, open(os.path.join(t, CONFIG), "w"))
        s2 = stamp(t); chk("treestamp.json read: builder root declared", builder_roots(t) == [os.path.realpath(sp)], str(builder_roots(t)))
        chk("treestamp.json moves const", s2["const"] != c0); chk("ver= printed over verify_globs", s2["ver"] != "none" and "ver=" + s2["ver"] in s2["line"], s2["line"])
        open(os.path.join(vd, "v.py"), "a").write("x = 2\n"); chk("verify edit moves ver", stamp(t)["ver"] != s2["ver"])
        hw = os.path.join(t, "hw", "sim"); os.makedirs(hw); open(os.path.join(hw, "a.cir"), "w").write("R1 a b 1k\n")
        n0 = stamp(t)["net"]
        json.dump({"builder_roots": ["hw/sim"], "net_globs": ["hw/sim/**/*"]}, open(os.path.join(t, CONFIG), "w"))
        s3 = stamp(t); chk("another layout's net_globs and builder root honored", s3["net"] != n0 and builder_roots(t) == [os.path.realpath(hw)], s3["line"])
    finally:
        sys.path[:] = [p for p in sys.path if not p.startswith(t)]; sys.modules.pop("tsblk", None); shutil.rmtree(t, ignore_errors=True)
    print(f"treestamp selftest: {'all ok' if not fails else str(fails) + ' FAIL'}")
    return fails


if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"]: sys.exit(1 if selftest() else 0)
    print(stamp(sys.argv[1] if len(sys.argv) > 1 else None)["line"])
