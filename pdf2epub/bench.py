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
"""Compare a converted EPUB with a trusted one of the same book. Used to measure the automatic path against hand-checked results."""
import re, html, zipfile, difflib, datetime

def words(path):
    z = zipfile.ZipFile(path); opf = z.read("OEBPS/content.opf").decode()
    ids = re.findall(r'<itemref idref="([^"]+)"', opf); href = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', opf)); out = []
    for i in ids:
        if i in ("nav", "cover"): continue
        t = z.read("OEBPS/" + href[i]).decode(); t = t.split("<body", 1)[1]
        t = html.unescape(re.sub(r"<[^>]+>", " ", t))
        out += re.findall(r"[^\W_]+", t.lower())
    return out

def compare(auto, gold, log=print):
    a, g = words(auto), words(gold)
    sm = difflib.SequenceMatcher(None, a, g, autojunk=False); same = sum(m.size for m in sm.get_matching_blocks())
    res = dict(auto_words=len(a), gold_words=len(g), matched=same, recall=round(same / max(1, len(g)) * 100, 2), precision=round(same / max(1, len(a)) * 100, 2))
    log(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} benchmark: {res['recall']}% of the trusted text is in the automatic EPUB in the same order; {res['precision']}% of the automatic text is in the trusted one")
    return res
