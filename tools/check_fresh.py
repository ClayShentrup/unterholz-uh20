#!/usr/bin/env python3
"""check_fresh.py BINARY [BINARY ...]: fail loudly when a built engine binary was not built from the engine sources checked out now.

A binary measured after a failed or skipped rebuild still runs and gives plausible numbers for the old engine; no suite check can
tell (2026-12-02: a cmake call with one bad target name built nothing, and a run measured the previous Drive law). Since 2026-12-03 the
check is by content, as amp-sanity's (mtimes can be touched or lie after a checkout): every binary carries a build
stamp, <binary>.stamp, written right after the build by `amp_sanity.py --stamp BINARY ... --spec tests/sanity/uh20.json` (tools/build.sh
does it), holding a SHA-256 over the spec's engine_sources; this recomputes that digest from the checkout (the same algorithm as
amp_sanity.source_digest, with no numpy) and compares. Every measurement script calls assert_fresh() on the binaries it uses before it
renders anything. Exit status 1 (and one line per problem) when a binary is missing, has no stamp, or was built from other sources.
  check_fresh.py --selftest   proves the guard: a matching stamp passes; an edited source (its mtime set older), a missing stamp and
                              a missing binary each FAIL"""
import glob, hashlib, json, os, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = os.path.join(R, "tests", "sanity", "uh20.json")


def source_digest(globs, root=R):
    """amp_sanity.source_digest: every file the globs match from the repo root, sorted by path, each hashed as its path and its bytes"""
    cwd = os.getcwd(); os.chdir(root)
    try:
        files = sorted({f for g in globs for f in glob.glob(g, recursive=True) if os.path.isfile(f)})
        if not files: return None, 0
        h = hashlib.sha256()
        for f in files: h.update(f.encode() + b"\0"); h.update(open(f, "rb").read()); h.update(b"\0")
        return h.hexdigest(), len(files)
    finally: os.chdir(cwd)


def stale(binaries, spec=SPEC, root=R):
    globs = json.load(open(spec)).get("engine_sources")
    if not globs: return [f"{spec}: no engine_sources"]
    dg, n = source_digest(globs, root)
    if dg is None: return [f"engine_sources {globs} match no file under {root}"]
    out = []
    for b in binaries:
        if not os.path.isfile(b): out.append(f"{b}: missing (build it first: tools/build.sh)"); continue
        try: st = json.load(open(b + ".stamp"))
        except FileNotFoundError: out.append(f"{b}: no build stamp (tools/build.sh stamps what it builds)"); continue
        except Exception as e: out.append(f"{b}: unreadable stamp ({e})"); continue
        if st.get("sources_sha256") != dg:
            out.append(f"{b}: built from other sources (stamp {str(st.get('sources_sha256'))[:12]}..., the checkout's {dg[:12]}... over {n} files): rebuild it with tools/build.sh")
    return out


def assert_fresh(*binaries):
    bad = stale(binaries)
    if bad:
        for b in bad: print("STALE BINARY " + b, file=sys.stderr)
        raise SystemExit(1)
    # (2026-12-16) the tree stamp: the figures that follow are on this tree's netlist, constants and engine (hardware/spice/treestamp.py)
    sys.path.insert(0, os.path.join(R, "hardware", "spice"))
    try:
        import treestamp; treestamp.emit()
    except ImportError:
        print("STAMP unavailable (no hardware/spice/treestamp.py)   STUDY RESULT", flush=True)
    finally:
        sys.path.pop(0)


def selftest():
    import tempfile
    d = tempfile.mkdtemp(prefix="fresh_"); os.makedirs(os.path.join(d, "src")); os.makedirs(os.path.join(d, "tests", "sanity"))
    sp = os.path.join(d, "tests", "sanity", "uh20.json"); json.dump({"engine_sources": ["src/*.h"]}, open(sp, "w"))
    src = os.path.join(d, "src", "engine.h"); open(src, "w").write("gain = 1;")
    cli = os.path.join(d, "cli"); open(cli, "w").write("binary")
    dg, n = source_digest(["src/*.h"], d); json.dump({"sources_sha256": dg, "files": n}, open(cli + ".stamp", "w"))
    fails = 0
    def chk(name, ok):
        nonlocal fails; fails += not ok; print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    chk("a matching stamp passes", stale([cli], sp, d) == [])
    open(src, "w").write("gain = 2;"); os.utime(src, (1000, 1000))   # edited after the build, its mtime made older than the binary's
    r = stale([cli], sp, d); chk("an edited source with an older mtime FAILs (built from other sources)", len(r) == 1 and "other sources" in r[0])
    open(src, "w").write("gain = 1;"); chk("restored, it passes again", stale([cli], sp, d) == [])
    os.remove(cli + ".stamp"); r = stale([cli], sp, d); chk("no stamp FAILs", len(r) == 1 and "no build stamp" in r[0])
    r = stale([os.path.join(d, "gone")], sp, d); chk("a missing binary FAILs", len(r) == 1 and "missing" in r[0])
    print(f"check_fresh selftest: {fails} failed"); return fails


if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    if sys.argv[1] == "--selftest": sys.exit(1 if selftest() else 0)
    bad = stale(sys.argv[1:])
    for b in bad: print("STALE BINARY " + b, file=sys.stderr)
    sys.exit(1 if bad else 0)
