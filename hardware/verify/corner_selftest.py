"""(2026-12-17, the named-corner design) corner_selftest.py: builds power_thump.py decks without running them and checks their stamps:
  1 a deck at a named corner stamps corner= with overrides=none (the builder built it there: rhythm.netlist / supply.corner)
  2 the same corner from an env var only (UH20_LM3886_IQ=max) stays a STUDY RESULT (an override)
  3 an edit after the builder (one resistor's value changed in the finished deck) is still caught
  4 an unknown corner name is refused
  5 every circuit variant and event of power.deck builds (its edit found what it edits) with overrides=none (since 2026-12-17 they are the
    builder's own arguments; until then they were edits after it)
Each build runs power_thump.py in a child process with ngrun.run replaced by printing the stamp ngrun would give the deck."""
import os, sys, subprocess, tempfile
H = os.path.dirname(os.path.abspath(__file__)); PT = os.path.join(H, "power_thump.py")
SHIM = ("import sys, os\nEDIT = (lambda s: s.replace('\\nRPL p1t 0 22k\\n', '\\nRPL p1t 0 23k\\n')) if os.environ.get('CST_EDIT') else (lambda s: s)\nf = sys.argv[1]; src = open(f).read(); assert src.count('\\nr = ngrun.run(cir)\\n') == 1\n"
        "src = src.replace('\\nr = ngrun.run(cir)\\n', '\\nprint(\"STAMPTEST \" + ngrun._stamp(EDIT(open(cir).read()))[\"line\"]); sys.exit(0)\\n')\n"
        "sys.argv = [f] + sys.argv[2:]\nexec(compile(src, f, 'exec'), {'__file__': f, '__name__': '__main__', 'EDIT': EDIT})\n")
def stamp(args, env=None):
    with tempfile.TemporaryDirectory() as td:
        e = dict(os.environ, TMPDIR=td, **(env or {})); e.pop("UH20_LM3886_IQ", None) if not env or "UH20_LM3886_IQ" not in env else None
        r = subprocess.run([sys.executable, "-c", SHIM, PT, "cst"] + args, capture_output=True, text=True, env=e)
        return next((l[10:] for l in r.stdout.splitlines() if l.startswith("STAMPTEST ")), None), r
ok = True
def chk(name, cond, got):
    global ok; ok &= bool(cond); print(f"corner selftest: {'ok  ' if cond else 'FAIL'} {name}  [{got}]")
# the stamp's form: with treestamp's STIM (ngrun e30a02c0 / treestamp c6717fd6 on) kinds join with ";" and a stated stimulus prints as
# stim=; before them, kinds join with "," and stim= is absent. The test expects exactly the form the installed pair gives.
sys.path.insert(0, os.path.join(H, "..", "spice")); import treestamp as _ts
NEW = hasattr(_ts, "STIM")
s, _ = stamp(["corner=res-20,mains108,load-min", "lm3886q=max", "fault=6.5:28", "toff=20", "tend=7.1"])
OUT = "CBR+CDEEP+CFBT+CMES+LCES+LSPK+RBR+RDEEP+RESP"   # Bright and Shift off; load-min is a resistor
want = (f" corner=dropout:2;leaves_out:{OUT};lm3886q:max;restload:v10;supply:res-20,mains108,load-min stim=fault:6.5:28;mains:off:20 overrides=none" if NEW
        else f" corner=dropout:2,leaves_out:{OUT},lm3886q:max,restload:v10,supply:res-20,mains108,load-min overrides=none")
chk(f"a named corner and a stated stimulus: exactly '{want.strip()}'", s and s.endswith(want), s)
s, _ = stamp(["toff=7", "tend=8"], env={"UH20_LM3886_IQ": "max"})
chk("the same corner by env only: a STUDY RESULT", s and "STUDY RESULT" in s and "UH20_LM3886_IQ" in s, s)
s, _ = stamp(["corner=res-20", "toff=7", "tend=8"], env={"CST_EDIT": "1"})
chk("an edit after the builder: still an override", s and "STUDY RESULT" in s and "RPL" in s, s)
s, r = stamp(["corner=res-30", "toff=7", "tend=8"])
chk("an unknown corner name: refused", s is None and "no named corner" in (r.stdout + r.stderr), (r.stdout + r.stderr).strip()[-120:])
for sw in (["order=p"], ["order=n"], ["und=1"], ["vos=0.01"], ["nospk=1"], ["plug=3:in"], ["vto=0.8"], ["bf=max"], ["chord=1:3:5"], ["muteoff=5"],
           ["refmute=5"], ["corner=p1-low,cgx+10"], ["corner=p1-high,cgx-10"], ["rest_v=1"], ["dropout=3"], ["before=1"]):
    s, r = stamp(sw + ["toff=7", "tend=8"])
    chk(f"{sw[0]}: builds, overrides=none", s is not None and s.endswith("overrides=none"), s if s is not None else (r.stdout + r.stderr).strip()[-160:])
# (2026-12-25) an option must reach the deck: rest_v= and dropout= were dropped on the way and nothing said so. Each must change the netlist itself (comments aside) and be stated in the stamp.
def deck_of(args):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "d.cir"); shim = SHIM.replace('print("STAMPTEST', 'open(os.environ["CST_DECK"], "w").write(open(cir).read()); print("STAMPTEST'); assert shim != SHIM
        q = subprocess.run([sys.executable, "-c", shim, PT, "cst"] + args, capture_output=True, text=True, env=dict(os.environ, TMPDIR=td, CST_DECK=p))
        return "\n".join(l.replace(td, "") for l in open(p).read().splitlines() if not l.startswith("*")) if os.path.exists(p) else None, q.stdout
base, _ = deck_of(["toff=7", "tend=8"])
chk("the same options twice: the same netlist", base and deck_of(["toff=7", "tend=8"])[0] == base, "")
for a, tag in (("rest_v=1", "restload:v1;"), ("rest_v=1", "dropout:2"), ("dropout=3", "dropout:3"), ("dropout=3", "restload:v10"), ("lm3886q=max", "lm3886q:max"), ("corner=mains108", "mains108"), ("order=p", ""), ("und=1", ""), ("vos=0.01", ""),
               ("nospk=1", ""), ("plug=3:in", "plug"), ("vto=0.8", ""), ("bf=max", ""), ("chord=1:3:5", "chord"), ("muteoff=5", "muteoff"), ("sig=0.1:1000:3", "sig"), ("fault=5:28", "fault"), ("ledopen=1", "")):
    d, o = deck_of([a, "toff=7", "tend=8"]); st = next((l for l in o.splitlines() if "STAMPTEST" in l), "").replace(" stim", "; stim").replace(" overrides", "; overrides")
    chk(f"{a}: changes the netlist" + (f", and the stamp says {tag}" if tag else ""), d and base and d != base and tag in st, "the netlist is the same" if d == base else st[-120:])
# (2026-12-25) no corner and no knob may take a part out of the deck, but for power.MAY_LEAVE's list, and the stamp names each one it does: load-min had dropped Sag's sense resistor,
# and Sag at 0 its whole block
import power, rhythm, supply
KN = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0)
def left(kn):
    with tempfile.TemporaryDirectory() as td:
        try: n = power.deck(dict(KN, **{k: v for k, v in kn.items() if k not in ("prot", "vz")}), os.path.join(td, "x"), toff=7.0, rest_v=1.0, **{k: v for k, v in kn.items() if k in ("prot", "vz")}); return next(l for l in n.splitlines() if l.startswith("* corner leaves_out="))[20:].split("+"), power.parts_in(n)
        except SystemExit as e: return None, str(e)
bad, seen = [], 0
for kn in ([{k: v} for k in ("volume", "treble", "middle", "bass", "presence", "jubilee", "master", "drive", "sag") for v in (0, 0.02, 1, 5, 9, 10)] + [dict(bright=1), dict(shift=1)]
           + [dict(prot=p, vz=v, sag=s) for p in ("cold", "hot") for v in ("lo", "hi") for s in (0, 10)]
           + [dict(corner=c) for c in supply.TOL_CORNERS] + [dict(corner=c, sag=10) for c in supply.TOL_CORNERS if c.startswith(("load", "spk"))]):
    g, d = left(kn); seen += 1
    if g is None or not {"RSNS", "BRGP", "XSNA", "XLTT", "QLX", "XSAS"} <= d: bad.append((kn, d if g is None else "Sag's parts"))
chk(f"{seen} knob settings and named corners: none takes out a part that isn't on the list", not bad, str(bad)[:300])
class planted:
    def __init__(self, m, name, f): self.m, self.name, self.f = m, name, f
    def __enter__(self): self.old = getattr(self.m, self.name); setattr(self.m, self.name, self.f(self.old))
    def __exit__(self, *a): setattr(self.m, self.name, self.old)
with planted(supply, "speaker", lambda f: lambda *a, **k: f(*a, **k).replace("RSNS spr 0 0.1\n", "") if supply.LOAD == 6.4 else f(*a, **k)): g, d = left(dict(corner="load-min"))
chk("planted: load-min without the sense resistor is refused", g is None and "RSNS" in d, str(d)[:120])
import blocks
for q in "123DLAB":
    g, d = left({f"jb{q}": 1.5e-3, "drive": 5}); chk(f"J201 {q} with its own part (jb{q}=): builds", g is not None, "" if g else str(d)[:120])
with planted(blocks, "sag_blocks", lambda f: lambda frac, **k: "" if frac < 1e-3 else f(frac, **k)): g, d = left(dict(sag=0))
chk("planted: Sag's block missing at 0 is refused", g is None, str(d)[:120])
print("corner selftest:", "all ok" if ok else "FAILED"); sys.exit(0 if ok else 1)
