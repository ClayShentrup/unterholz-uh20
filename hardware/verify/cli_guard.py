"""cli_guard.py: wraps a loaded amp_sanity module's subprocess.run so that every uh20_cli render's stderr must carry "uh20_cli applied:
..." with every knob argument and move that was passed (values to the echo's 9 significant digits, move times to one sample), and,
when MUTE_KM is set, a UH20_TUNE build's "UH20_TUNE applied: MUTE_KM=..." matching it. Each applied line goes to LOG; a mismatch
raises. Used by level_first_quarter.py.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, subprocess, threading
NOT_ECHOED = {"clip_cap", "clip_sym", "clip_strings", "led_sym"}
def close(a, b): return abs(a - b) <= 1e-8 * max(1.0, abs(b))   # the CLI echoes %.9g: 5e-9 relative at most
def install(m, log):
    real = subprocess.run; st = dict(n=0); lock = threading.Lock(); open(log, "w").close()
    def run(cmd, *a, **k):
        pr = real(cmd, *a, **k)
        if isinstance(cmd, list) and len(cmd) > 3 and os.path.basename(cmd[0]).startswith("uh20_cli") and k.get("capture_output"):
            err = pr.stderr.decode() if isinstance(pr.stderr, bytes) else pr.stderr
            ln = [l for l in err.splitlines() if l.startswith("uh20_cli applied:")]
            if len(ln) != 1: raise RuntimeError(f"cli_guard: no applied line from {cmd[0]}: {err[:300]}")
            sr = float(cmd[3]) if re.fullmatch(r"[0-9.]+", cmd[3]) else None
            got = {}
            for t in ln[0].split(":", 1)[1].split():
                n, v = t.rsplit("=", 1); got[n] = float(v)
            for t in cmd[4 if sr else 3:]:
                n, v = t.rsplit("=", 1); v = float(v)
                if n.split("@")[0] in NOT_ECHOED: continue
                if "@" in n:
                    kn, ts = n.split("@"); ts = float(ts)
                    if not [g for g in got if g.startswith(kn + "@") and abs(float(g.split("@")[1]) - ts) <= 1.0 / (sr or 44100) + 1e-9 and close(got[g], v)]:
                        raise RuntimeError(f"cli_guard: move {t} not applied ({ln[0][:300]})")
                elif n not in got or not close(got[n], v): raise RuntimeError(f"cli_guard: {t} not applied as asked ({ln[0][:300]})")
            want = os.environ.get("MUTE_KM")
            if want is not None:
                tl = [l for l in err.splitlines() if l.startswith("UH20_TUNE applied: MUTE_KM=")]
                if len(tl) != 1 or not close(float(tl[0].split("=")[1]), float(want)): raise RuntimeError(f"cli_guard: MUTE_KM={want} not applied: {err[:300]}")
            with lock:
                st["n"] += 1
                with open(log, "a") as f: f.write(f"{st['n']} {os.path.basename(cmd[0])} MUTE_KM={want} {ln[0]}\n")
        return pr
    m.subprocess.run = run
    return st
