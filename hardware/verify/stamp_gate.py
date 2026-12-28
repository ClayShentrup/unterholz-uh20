#!/usr/bin/env python3
"""No old power row may pass for a new one: every run's log in a folder must hold a STAMP line of a clean tree, with overrides=none, all from one commit, and naming the
options asked for. On 2026-12-25 two options (rest_v=, dropout=) turned out never to have reached the netlist, for weeks, and no stamp had said so: since then a deck always
states them (supply.live()), corner_selftest.py checks that each option changes the netlist, and this refuses a row that doesn't name them.
usage: stamp_gate.py FOLDER [commit=HASH] [need=dropout:2,restload:v1] [rows=REGEX]     FOLDER/*.log; every row that rows= names must be there with a stamp
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys


def judge(line, need, commit):
    """what is wrong with a stamp line, as a list"""
    m = re.search(r"STAMP tree=(\S+) (\w+)", line)
    if not m: return ["no stamp"]
    out = [] if m[2] == "clean" else [f"tree {m[2]}"]; have = re.search(r" corner=(\S*)", line); have = have[1].split(";") if have else []
    if " overrides=none" not in line: out.append("overrides")
    if commit and commit not in m[1]: out.append(f"tree {m[1]}")
    return out + [f"{n} not stated" for n in need if n not in have]


def selftest():
    good = "STAMP tree=detached@abc1234 clean net=1 corner=dropout:2;lm3886q:max;restload:v1;supply:mains108 stim=mains:off:7 overrides=none"; need = ["dropout:2", "restload:v1"]
    assert judge(good, need, "abc1234") == [] and judge("", need, "") == ["no stamp"]
    for a, b in ((";restload:v1", ""), ("restload:v1", "restload:v10"), ("dropout:2", "dropout:7"), (" clean ", " dirty "), ("overrides=none", "overrides=1: x"), ("abc1234", "0000000"), ("supply:mains108", "supply:restload:v1x")):
        assert len(judge(good.replace(a, b), need, "abc1234")) == (0 if "mains108" in a else 1), (a, b)


def main():
    folder = sys.argv[1]; A = dict(a.split("=", 1) for a in sys.argv[2:]); need = [n for n in A.pop("need", "dropout:2,restload:v1").split(",") if n]; commit = A.pop("commit", ""); rows = A.pop("rows", r"[A-Z]\w*_")
    if A: raise SystemExit(f"stamp_gate: unknown option {A}")
    selftest(); logs = sorted(f for f in os.listdir(folder) if f.endswith(".log") and re.match(rows, f)); bad = 0; trees = set()
    for f in logs:
        s = next((l for l in open(os.path.join(folder, f), errors="replace") if "STAMP tree=" in l), ""); e = judge(s, need, commit); m = re.search(r"tree=(\S+)", s); trees |= {m[1]} if m else set()
        if e: bad += 1; print(f"  FAIL  {f[:-4]}: {', '.join(e)}")
    if len(trees) > 1: bad += 1; print("  FAIL  more than one tree:", *sorted(trees))
    print(f"stamp_gate: {bad} FAIL of {len(logs)} rows" + (f", tree {trees.pop()}" if len(trees) == 1 else "")); return 1 if bad or not logs else 0


if __name__ == "__main__": sys.exit(main())
