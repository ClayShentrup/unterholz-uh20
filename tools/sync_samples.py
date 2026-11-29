#!/usr/bin/env python3
"""sync_samples.py: rewrite the README's sample table and docs/index.html's sample list from docs/samples/permutations.txt, so the
names, the files and both pages agree. Run after tools/render_samples.py."""
import os, re, urllib.parse
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
names = [l.split("|")[0] for l in open(os.path.join(R, "docs/samples/permutations.txt")) if l.strip()]
q = lambda n: urllib.parse.quote(n + ".opus")
readme = open(os.path.join(R, "README.md")).read()
a = readme.index("| | Settings |"); b = readme.index("\n\n", a)
rows = ["| | Settings |", "|---|---|"] + [f"| {n[:2]} | [{n[3:]}](docs/samples/{q(n)}) |" for n in names]
readme = readme[:a] + "\n".join(rows) + readme[b:]
open(os.path.join(R, "README.md"), "w").write(readme)
page = open(os.path.join(R, "docs/index.html")).read()
a = page.index('<ol class="smp">') + len('<ol class="smp">'); b = page.index("</ol>", a)
items = []
for n in names:
    head, _, rest = n[3:].partition(" - ")
    items.append(f'<li><div class="n">{n[:2]}</div><div class="t"><b>{head}</b> <span>{rest}</span><audio controls preload="none" src="samples/{q(n)}"></audio></div></li>')
page = page[:a] + "\n" + "\n".join(items) + "\n" + page[b:]
open(os.path.join(R, "docs/index.html"), "w").write(page)
print(len(names), "samples")
