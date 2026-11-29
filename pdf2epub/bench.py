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
import re, html, zipfile, difflib, datetime, collections

def words(path):
    z = zipfile.ZipFile(path); opf = z.read("OEBPS/content.opf").decode()
    ids = re.findall(r'<itemref idref="([^"]+)"', opf); href = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', opf)); out = []
    for i in ids:
        if i in ("nav", "cover"): continue
        t = z.read("OEBPS/" + href[i]).decode(); t = t.split("<body", 1)[1]
        t = html.unescape(re.sub(r"<[^>]+>", " ", t))
        out += re.findall(r"[^\W_]+", t.lower())
    return out

BLOCK = r"</?(?:p|h[1-6]|li|div|blockquote|tr|td|th|figcaption|figure|section|dt|dd|ul|ol|table|aside|body|hr|caption|nav|header|footer)\b[^>]*>"

def blocks(path):
    """The book as blocks of words: paragraphs, headings, list items, table cells, verse lines. Raised note numbers are left out, so a note
    mark at the end of a paragraph does not change which words stand at the break. A line break inside a block is not a boundary."""
    z = zipfile.ZipFile(path); opf = z.read("OEBPS/content.opf").decode()
    ids = re.findall(r'<itemref idref="([^"]+)"', opf); href = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', opf)); out = []
    for i in ids:
        if i in ("nav", "cover"): continue
        t = z.read("OEBPS/" + href[i]).decode(); t = "<body" + t.split("<body", 1)[1]
        t = re.sub(r"<sup\b.*?</sup>", " ", t, flags=re.S)
        for piece in re.split(BLOCK, t):
            w = re.findall(r"[^\W_]+", html.unescape(re.sub(r"<[^>]+>", " ", piece)).lower())
            if w: out.append(w)
    return out

def breaks(auto, gold):
    """Paragraph breaks of the automatic EPUB against the trusted one. A break is named by the two words before it and the two after it.
    Same: both books break there. False: the automatic book breaks where the trusted one has the same four words running on inside one block.
    Missed: the other way round. A break whose four words are not in the other book at all is counted as neither: it cannot be judged.
    False is the number to trust. Missed also counts places where the trusted copy only marks the text up in smaller pieces (a term and its
    definition, the cells of a table)."""
    def keys(bl):
        brk = collections.Counter(tuple(a[-2:] + b[:2]) for a, b in zip(bl, bl[1:]) if len(a) >= 2 and len(b) >= 2)
        return brk, {tuple(w[k:k + 4]) for w in bl for k in range(len(w) - 3)}
    ab, ar = keys(blocks(auto)); gb, gr = keys(blocks(gold))
    return dict(breaks_auto=sum(ab.values()), breaks_gold=sum(gb.values()), breaks_same=sum((ab & gb).values()),
                breaks_false=sum(v for k, v in ab.items() if k in gr and k not in gb), breaks_missed=sum(v for k, v in gb.items() if k in ar and k not in ab))

def compare(auto, gold, log=print):
    a, g = words(auto), words(gold)
    sm = difflib.SequenceMatcher(None, a, g, autojunk=False); same = sum(m.size for m in sm.get_matching_blocks())
    res = dict(auto_words=len(a), gold_words=len(g), matched=same, recall=round(same / max(1, len(g)) * 100, 2), precision=round(same / max(1, len(a)) * 100, 2))
    log(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} benchmark: {res['recall']}% of the trusted text is in the automatic EPUB in the same order; {res['precision']}% of the automatic text is in the trusted one")
    res.update(breaks(auto, gold))
    log(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} paragraph breaks: {res['breaks_auto']} in the automatic EPUB, {res['breaks_gold']} in the trusted one, {res['breaks_same']} the same; "
        f"{res['breaks_false']} false (a break where the trusted text runs on), {res['breaks_missed']} missed (no break where the trusted one has one; this also counts finer markup in the trusted copy)")
    return res
