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
"""Count check for the Sumer profile: every letter and digit on every page must be accounted for.
Run through:  python -m pdf2epub check sumer BOOK.pdf BOOK.epub"""
import sys, os, re, zipfile, html, tempfile, datetime
_pdf, _epub = sys.argv[1], sys.argv[2]
_here = os.path.dirname(os.path.abspath(__file__))
# reuse the profile's own page reader (everything before it starts assembling the book)
sys.argv = [sys.argv[0], _pdf, os.path.join(tempfile.mkdtemp(), "x.epub"), tempfile.mkdtemp()]
exec(open(os.path.join(_here, "sumer.py"), encoding="utf-8").read().split("# corpus statistics")[0])

z = zipfile.ZipFile(_epub)
allb = ""
for n in sorted(x for x in z.namelist() if re.search(r"text/s\d+\.xhtml$", x)):
    body = z.read(n).decode().split("<body>")[1]
    body = re.sub(r"<thead>.*?</thead>", "", body, flags=re.S)                       # column headings added by the converter
    body = re.sub(r'<section class="notes".*?</section>', "", body, flags=re.S)       # footnotes are counted with their page below
    allb += body
parts = re.split(r'<span epub:type="pagebreak"[^>]*id="page-([^"]+)"[^>]*></span>', allb)
ep = {}
for k in range(1, len(parts), 2):
    t = html.unescape(re.sub(r"<[^>]+>", "", parts[k + 1]))
    ep[parts[k]] = ep.get(parts[k], 0) + sum(c.isalnum() for c in t)
diffs = {}; tp = te = 0
for i, (lines, other) in enumerate(PAGES):
    if i in SKIP_PAGES: continue
    n = 0
    for ln in lines:
        if ln.y0 < 45: continue                                     # running head
        t = rtext(runs_from_chars(ln.chars, ln.size, ln.base))
        if ln.y0 > 540 and re.fullmatch(r"\d+|[ivxlc]+", t.strip()): continue     # folio at the foot of an opening page
        if ln.size <= 8.2 and i >= 13: continue                     # footnotes
        n += sum(c.isalnum() for c in t)
    e = ep.get(page_label(i), 0); tp += n; te += e
    if e != n: diffs[i] = e - n
# a caption that moved to the next page shows up as two neighbouring pages whose differences cancel
idx = sorted(diffs); unexplained = {}
for k, i in enumerate(idx):
    prev = idx[k - 1] if k else None; nxt = idx[k + 1] if k + 1 < len(idx) else None
    if (nxt is not None and diffs[i] + diffs[nxt] == 0) or (prev is not None and diffs[i] + diffs[prev] == 0): continue
    unexplained[i] = diffs[i]
# differences this edition is known to have, and why
EXPECTED = {10: 64, 11: 64, 12: 28,     # list of illustrations: the word "page" added before each page reference
            14: 136, 15: -64, 16: -72,  # the two maps: captions travel with the pictures
            17: -32, 36: -80}           # two tables: their headings are counted as column headers
stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
ok = unexplained == EXPECTED
print(f"{stamp} counts (sumer): letters+digits PDF {tp}, EPUB {te}; pages that differ beyond moved captions: {len(unexplained)} "
      + ("(the 8 known ones: list of illustrations, maps, table headings)" if ok else "UNEXPECTED: " + str({page_label(i): d for i, d in unexplained.items() if EXPECTED.get(i) != d})))
sys.exit(0 if ok else 1)
