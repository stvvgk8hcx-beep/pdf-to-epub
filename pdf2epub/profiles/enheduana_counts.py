# pdf-to-epub: convert text PDFs into accessible, reflowable EPUB 3 books.
# Copyright (C) 2026 Calvin Pawluck
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""Count check for the Enheduana profile: every letter and digit of every page must be accounted for.
Run through:  python -m pdf2epub check enheduana BOOK.pdf BOOK.epub"""
import sys, os, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import *
pymupdf.TOOLS.mupdf_display_errors(False)
d = pymupdf.open(sys.argv[1]); z = zipfile.ZipFile(sys.argv[2])
SKIP = {0, 1, 2, 3, 5, 6}
allb = ""
for n in sorted(x for x in z.namelist() if re.search(r"text/c\d+.*\.xhtml$", x)):
    body = z.read(n).decode().split("<body>")[1]
    body = re.sub(r'<div class="titlepage">.*?</div>', "", body, flags=re.S)
    allb += body
parts = re.split(r'<span epub:type="pagebreak"[^>]*id="page-([^"]+)"[^>]*></span>', allb)
ep = {}
for k in range(1, len(parts), 2):
    ep[parts[k]] = ep.get(parts[k], 0) + sum(c.isalnum() for c in html.unescape(re.sub(r"<[^>]+>", "", parts[k + 1])))
tp = te = 0; bad = []
for i in range(d.page_count):
    if i in SKIP: continue
    lab = d[i].get_label()
    n = 0
    for l in page_lines(d[i]):
        if "Times" in l.font or "Helvetica" in l.font or not (56 < l.base < 538): continue
        if l.size >= 17: continue                      # chapter titles come from the outline
        n += sum(ch.isalnum() for c in l.chars for ch in LIG.get(c.c, c.c))
    e = ep.get(lab, 0); tp += n; te += e
    if n != e: bad.append((i, lab, n, e, e - n))
# differences that are expected: a chapter's title is taken from the PDF outline (the printed one is skipped),
# and a caption that moved to the next page shows up as two neighbouring pages whose differences cancel
titles = {}
for lvl, title, pno in d.get_toc():
    if title in ("Cover", "Half Title", "Title Page", "Copyright Page", "Contents") or (lvl == 2 and len(title) == 1): continue
    titles[pno - 1] = sum(c.isalnum() for c in title)
unexplained = []
for k, b in enumerate(bad):
    i, lab, n, e, diff = b
    if titles.get(i) == diff: continue
    if (k + 1 < len(bad) and diff + bad[k + 1][4] == 0) or (k and diff + bad[k - 1][4] == 0): continue
    unexplained.append(b)
stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
print(f"{stamp} counts (enheduana): letters+digits PDF {tp}, EPUB {te}; pages that differ beyond chapter titles and moved captions: {len(unexplained)}")
for b in unexplained[:40]: print("  idx %d page %s: pdf %d epub %d diff %+d" % b)
sys.exit(0 if not unexplained else 1)
