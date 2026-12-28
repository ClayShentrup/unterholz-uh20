#!/usr/bin/env python3
"""sync_knobs.py: copy the README's "The knobs" rows (what it does, what it is in the circuit) into docs/index.html's knob list, so
the two never disagree. Run after editing the README table."""
import html, os, re
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
readme = open(os.path.join(R, "README.md")).read(); page = open(os.path.join(R, "docs/index.html")).read()
for row in re.findall(r"^\| \*\*(.+?)\*\* .*$", readme, re.M):
    line = next(l for l in readme.splitlines() if l.startswith(f"| **{row}**"))
    cells = [c.strip() for c in line.strip("|").split(" | ")]
    if len(cells) < 3: continue
    what, circ = cells[1], cells[2].rstrip(" |")
    md = lambda t: re.sub(r"`([^`]*)`", r"<code>\1</code>", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", html.escape(t, quote=False)))
    i = page.find(f"<dt><b>{row}</b>")
    if i < 0: continue
    a = page.index("<dd>", i) + 4; b = page.index("</dd>", a)
    page = page[:a] + md(what) + ' <span class="mut">' + md(circ) + "</span>" + page[b:]
open(os.path.join(R, "docs/index.html"), "w").write(page)
