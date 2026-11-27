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
"""Independent cross-check of an EPUB against its PDF, using pdfminer (a different engine from the converter's).

Invariant: every fragment of a printed line (letters only, in the PDF's own drawing order) must occur,
letters in the same order, somewhere in the EPUB. Spaces, punctuation, digits, case and accents are ignored,
so this catches scrambled, dropped or altered letters without depending on how words were re-flowed.

Run through the command line:  python -m pdf2epub check PROFILE BOOK.pdf BOOK.epub
"""
import sys, re, zipfile, html, unicodedata, datetime, collections
try:                                                       # only the hand-made profiles need this library
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LTChar, LTContainer
    HAVE_PDFMINER = True
except ImportError:
    HAVE_PDFMINER = False
    LTChar = LTContainer = ()

PROFILES = {
    # head/foot: running heads and folios the converters drop, as distance of the glyph's foot from the page top
    "sumer": dict(skip={0, 1, 2, 7, 8, 9}, head=47.0, foot=1e9, font_ok=lambda f: "Gar" in f, pua=True),
    "enheduana": dict(skip={0, 1, 2, 3, 5, 6}, head=58.0, foot=540.0, font_ok=lambda f: "Times" not in f and "Helvetica" not in f, pua=False),
}

def fold(text, pua=False):
    out = []
    for ch in text:
        o = ord(ch)
        if pua and 0xF761 <= o <= 0xF77A: out.append(chr(o - 0xF761 + 97)); continue
        for c in unicodedata.normalize("NFKD", ch):
            c = c.lower()
            if "a" <= c <= "z": out.append(c)
    return "".join(out)

def chars_of(obj):
    if isinstance(obj, LTChar): yield obj
    elif isinstance(obj, LTContainer):
        for o in obj: yield from chars_of(o)

def pdf_fragments(path, prof):
    """Yield (page index, folded letters) for each run of characters on one baseline with no column-sized gap."""
    if not HAVE_PDFMINER: raise SystemExit("The cross-check needs the extra packages: pip install -r requirements-profiles.txt")
    rm = PDFResourceManager(); dev = PDFPageAggregator(rm, laparams=None); interp = PDFPageInterpreter(rm, dev)
    with open(path, "rb") as fh:
        for idx, page in enumerate(PDFPage.get_pages(fh)):
            if idx in prof["skip"]: continue
            interp.process_page(page); lt = dev.get_result()
            H = lt.height; rotated = bool(page.rotate)
            # pdfminer measures from the media box; the visible page (and the converter) use the crop box
            crop_top = (page.mediabox[3] - page.cropbox[3]) if page.cropbox else 0.0
            cur = []; prev = None
            def flush():
                if cur:
                    s = fold("".join(cur), prof["pua"])
                    if s: yield (idx, s)
            for ch in chars_of(lt):
                t = ch.get_text()
                if not prof["font_ok"](ch.fontname): continue
                foot = H - ch.y0 - crop_top
                if not rotated and (foot < prof["head"] or foot > prof["foot"]): continue
                # the same letter printed twice on one spot (overprinting) is one letter
                if prev is not None and t == prev.get_text() and abs(ch.x0 - prev.x0) < 1.5 and abs(ch.y0 - prev.y0) < 1.5: continue
                # a new fragment starts on a new baseline, after a column-sized gap, or on a jump back to the left
                new = prev is not None and (abs(ch.y0 - prev.y0) > max(ch.size, prev.size) * 0.45 or ch.x0 - prev.x1 > max(ch.size, prev.size) * 0.6 or ch.x0 < prev.x0 - max(ch.size, prev.size) * 1.5)
                if new:
                    yield from flush(); cur = []
                cur.append(t)
                if t.strip(): prev = ch
            yield from flush()

def epub_stream(path):
    z = zipfile.ZipFile(path); parts = []
    for n in sorted(x for x in z.namelist() if re.search(r"text/.*\.xhtml$", x)):
        body = z.read(n).decode().split("<body", 1)[1]
        parts.append(html.unescape(re.sub(r"<[^>]+>", " ", body)))
    return "\x00".join(parts)

def main(pdf, epub, profile, report=None):
    prof = PROFILES[profile]
    ep = fold(epub_stream(epub))
    total = miss = letters = miss_letters = 0
    bad = []
    for idx, frag in pdf_fragments(pdf, prof):
        if len(frag) < 5: continue
        total += 1; letters += len(frag)
        if frag not in ep:
            miss += 1; miss_letters += len(frag); bad.append((idx, frag))
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{stamp} cross-check ({profile}): {total} line fragments, {letters} letters; fragments not found in the EPUB: {miss} ({miss_letters} letters)")
    by_page = collections.Counter(i for i, _ in bad)
    if bad: print("   pages with most misses:", by_page.most_common(8))
    if report:
        with open(report, "w") as fh:
            fh.write(f"{stamp} cross-check {profile}: {total} fragments, {miss} not found\n")
            for i, f in bad: fh.write(f"idx {i}\t{f}\n")
    return miss, bad

if __name__ == "__main__":
    m, bad = main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
