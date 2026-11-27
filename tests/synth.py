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
"""Makes small test PDFs out of made-up sentences, with a known structure, so the converter can be tested
against a right answer without any real book. Run directly to write the PDFs into a folder:

    python tests/synth.py OUTPUT_FOLDER
"""
import os, random, sys
import pymupdf

WORDS = ("river garden window letter morning silver quiet market corner paper winter summer bridge candle harbour "
         "meadow orchard village lantern mountain valley thunder feather pocket ribbon basket kettle ladder mirror "
         "pillow saddle timber velvet walnut yellow zephyr anchor barley copper daisy ember fiddle gravel hollow "
         "island jacket kitten lemon marble needle oyster pebble quiver rabbit shadow tunnel umbrella violet wagon").split()
SMALL = "the a of and in on to with by for from under over near".split()
W, H = 432, 648; LEFT, RIGHT, TOP, BOTTOM = 54, 378, 72, 590
BODY, LEAD = 10, 14

class Book:
    def __init__(s, seed=7):
        s.rng = random.Random(seed); s.doc = pymupdf.open(); s.page = None; s.y = 0; s.n = 0; s.truth = dict(chapters=[], pages=[], verse_lines=0, footnotes=0, endnotes=0, markers=[])
        s.head = ""; s.first_arabic = None
    # ---- words
    def sentence(s, n=None):
        n = n or s.rng.randint(7, 14); ws = []
        for k in range(n): ws.append(s.rng.choice(SMALL) if k % 3 == 1 else s.rng.choice(WORDS))
        return (" ".join(ws)).capitalize() + "."
    def paragraph(s, sentences=5): return " ".join(s.sentence() for _ in range(sentences))
    # ---- pages
    def flush_notes(s):
        """Draw the finished page's footnotes at its foot, lowest number first."""
        if s.page is None or not getattr(s, "pending", None): return
        fy = s.foot_y + 12
        for note_lines in s.pending:
            for nl in note_lines: s.justified(nl, LEFT, RIGHT, fy, size=8, last=True); fy += 11
        s.pending = []
    def new_page(s, opening=False, label=None):
        s.flush_notes(); s.pending = []
        s.page = s.doc.new_page(width=W, height=H); s.n += 1; s.y = TOP
        s.label = label if label is not None else str(s.n - s.offset) if getattr(s, "offset", None) is not None else None
        s.truth["pages"].append(s.label); s.foot_y = BOTTOM
        if s.label:
            if opening: s.text(W / 2 - 4, H - 40, s.label, 8)                 # page number at the foot of an opening page
            else:
                even = s.n % 2 == 0
                s.text(LEFT if even else RIGHT - s.width(s.label, 8), 46, s.label, 8)
                s.text(W / 2 - s.width(s.head, 8) / 2, 46, s.head, 8)        # running head, centred
    def width(s, t, size, font="tiro"): return pymupdf.get_text_length(t, fontname=font, fontsize=size)
    def text(s, x, y, t, size, font="tiro"): s.page.insert_text((x, y), t, fontname=font, fontsize=size)
    def need(s, lines=1):
        if s.y + lines * LEAD > s.foot_y: s.new_page()
    def title(s, t, size=18):
        s.new_page(opening=True); s.y = 110
        s.text(W / 2 - s.width(t, size) / 2, s.y, t, size); s.y += 44; s.truth["chapters"].append(t); s.head = t
        s.truth.setdefault("starts", {})[t] = s.label
    # ---- blocks
    def justified(s, words, x0, x1, y, size=BODY, last=False, font="tiro"):
        if last or len(words) == 1:
            x = x0
            for w in words: s.text(x, y, w, size, font); x += s.width(w + " ", size, font)
            return
        total = sum(s.width(w, size, font) for w in words); gap = (x1 - x0 - total) / (len(words) - 1); x = x0
        for w in words: s.text(x, y, w, size, font); x += s.width(w, size, font) + gap
    def wrap(s, text, width, size=BODY, indent=0):
        lines = []; cur = []; room = width - indent
        for w in text.split():
            if cur and s.width(" ".join(cur + [w]), size) > room: lines.append(cur); cur = []; room = width
            cur.append(w)
        if cur: lines.append(cur)
        return lines
    def para(s, text=None, x0=LEFT, x1=RIGHT, marker=None, footnote=None):
        text = text or s.paragraph()
        if marker: text = marker + " " + text; s.truth["markers"].append(marker)
        lines = s.wrap(text, x1 - x0, indent=14)
        for k, ws in enumerate(lines):
            s.need()
            xa = x0 + (14 if k == 0 else 0)
            s.justified(ws, xa, x1, s.y, last=(k == len(lines) - 1))
            if footnote and k == 0:                                           # a raised number after the first line
                n, note = footnote; s.text(x1 + 1, s.y - 4, str(n), 6)
                note_lines = s.wrap(f"{n}. {note}", RIGHT - LEFT, size=8)
                s.foot_y -= 11 * len(note_lines) + (10 if s.foot_y == BOTTOM else 0)
                s.pending.append(note_lines); s.truth["footnotes"] += 1
            s.y += LEAD
    def verse(s, stanzas=3, lines=4):
        for st in range(stanzas):
            s.need(lines + 1)
            for _ in range(lines):
                s.text(LEFT, s.y, s.sentence(s.rng.randint(4, 6)), BODY); s.y += LEAD; s.truth["verse_lines"] += 1
            s.y += LEAD
    def two_columns(s, paragraphs=4, tag="col"):
        """A page whose text runs down a left column and then down a right column."""
        s.new_page(); gutter = 18; mid = (LEFT + RIGHT) / 2; cols = [(LEFT, mid - gutter / 2), (mid + gutter / 2, RIGHT)]
        c = 0; y = s.y
        for p in range(paragraphs):
            marker = f"{tag}{p + 1:02d}"; s.truth["markers"].append(marker)
            lines = s.wrap(marker + " " + s.paragraph(4), cols[c][1] - cols[c][0], indent=10)
            for k, ws in enumerate(lines):
                if y + LEAD > BOTTOM: c += 1; y = s.y
                if c > 1: return
                s.justified(ws, cols[c][0] + (10 if k == 0 else 0), cols[c][1], y, last=(k == len(lines) - 1)); y += LEAD
    def contents(s, entries):
        s.title("Contents"); s.truth["chapters"].pop()
        for t, pg in entries:
            s.text(LEFT, s.y, t, BODY); s.text(RIGHT - s.width(str(pg), BODY), s.y, str(pg), BODY); s.y += LEAD + 4
    def endnotes(s, notes):
        s.title("Notes")
        for n, t in notes:
            lines = s.wrap(f"{n}. {t}", RIGHT - LEFT - 14, size=8)
            for k, ws in enumerate(lines):
                s.need(); s.justified(ws, LEFT + (0 if k == 0 else 14), RIGHT, s.y, size=8, last=(k == len(lines) - 1)); s.y += 11
            s.truth["endnotes"] += 1
    def save(s, path): s.flush_notes(); s.doc.save(path); return s.truth

def simple_book(path, starts=None):
    """Contents, three chapters of prose with running heads and page numbers, one verse passage."""
    if starts is None:                                         # lay the book out once to learn where the chapters start
        import tempfile
        starts = simple_book(os.path.join(tempfile.mkdtemp(), "draft.pdf"), starts={})["starts"]
    b = Book(1); b.offset = None
    b.new_page(opening=True, label=None); b.text(120, 300, "A MADE-UP BOOK", 24)          # title page, no number
    b.text(170, 360, "Nora Example", 15); b.text(150, 560, "Imaginary Press", 9)
    b.offset = 1
    b.contents([(t, starts.get(t, "0")) for t in ("Chapter One", "Chapter Two", "Chapter Three")])
    for c, name in enumerate(["Chapter One", "Chapter Two", "Chapter Three"]):
        b.title(name)
        for p in range(9): b.para(marker=f"m{c + 1}{p + 1:02d}")
        if c == 1: b.verse()
        for p in range(4): b.para(marker=f"m{c + 1}{p + 20:02d}")
    return b.save(path)

def notes_book(path):
    """Footnotes in one chapter, endnotes for another, and a two-column page."""
    b = Book(2); b.offset = 0
    b.title("First Part")
    for p in range(8): b.para(marker=f"f{p + 1:02d}", footnote=(p + 1, b.sentence(8)) if p % 2 == 0 else None)
    b.title("Second Part"); notes = []
    for p in range(10):
        text = f"e{p + 1:02d} " + b.paragraph(4); b.truth["markers"].append(f"e{p + 1:02d}")
        lines = b.wrap(text, RIGHT - LEFT, indent=14)
        for k, ws in enumerate(lines):
            b.need(); b.justified(ws, LEFT + (14 if k == 0 else 0), RIGHT, b.y, last=(k == len(lines) - 1))
            if k == 0: b.text(RIGHT + 1, b.y - 4, str(p + 1), 6); notes.append((p + 1, b.sentence(9)))
            b.y += LEAD
    b.head = "Second Part"; b.two_columns(6)
    b.endnotes(notes)
    return b.save(path)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for name, fn in (("simple.pdf", simple_book), ("notes.pdf", notes_book)): print(name, fn(os.path.join(out, name)))
