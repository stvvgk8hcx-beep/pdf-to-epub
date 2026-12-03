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
    # ---- lists, tables, pictures
    def bullets(s, n=4, tag="b"):
        """A bulleted list with a hanging indent. Every second item runs on to more lines."""
        for k in range(n):
            marker = f"{tag}{k + 1:02d}"; s.truth["markers"].append(marker)
            lines = s.wrap(marker + " " + (s.paragraph(2) if k % 2 else s.sentence(5)), RIGHT - LEFT - 28)
            for j, ws in enumerate(lines):
                s.need()
                if j == 0: s.text(LEFT + 14, s.y, "\x95", BODY)        # this byte is the bullet in the built-in font
                s.justified(ws, LEFT + 28, RIGHT, s.y, last=True); s.y += LEAD
        s.truth.setdefault("lists", []).append(("ul", n)); s.y += 6
    def numbered(s, n=5, tag="n"):
        for k in range(n):
            marker = f"{tag}{k + 1:02d}"; s.truth["markers"].append(marker)
            lines = s.wrap(marker + " " + (s.sentence(6) if k % 2 else s.paragraph(2)), RIGHT - LEFT - 28)
            for j, ws in enumerate(lines):
                s.need()
                if j == 0: s.text(LEFT + 14, s.y, f"{k + 1}.", BODY)
                s.justified(ws, LEFT + 28, RIGHT, s.y, last=True); s.y += LEAD
        s.truth.setdefault("lists", []).append(("ol", n)); s.y += 6
    def nested(s, tag="q"):
        """A numbered list of three items; the first holds a bulleted list, the second a lettered one. Returns nothing; the truth records the shape."""
        def item(x, mark, text):
            lines = s.wrap(text, RIGHT - x - 14)
            for j, ws in enumerate(lines):
                s.need()
                if j == 0: s.text(x, s.y, mark, BODY)
                s.justified(ws, x + 14, RIGHT, s.y, last=True); s.y += LEAD
        shape = []
        for k in range(3):
            m = f"{tag}{k + 1}"; s.truth["markers"].append(m); item(LEFT + 14, f"{k + 1}.", m + " " + (s.paragraph(2) if k == 0 else s.sentence(6))); kids = []
            if k < 2:
                for c in range(3 if k == 0 else 2):
                    cm = f"{tag}{k + 1}{'xyz'[c]}"; s.truth["markers"].append(cm); kids.append(cm)
                    item(LEFT + 28, "\x95" if k == 0 else f"({'abc'[c]})", cm + " " + (s.paragraph(2) if c == 1 else s.sentence(5)))
            shape.append((m, "ul" if k == 0 else "ol", kids))
        s.truth["nested"] = shape; s.y += 6
    def table(s, rows=5, cols=3, ruled=True, bold_head=True, caption=None, tag="t", empty=None, subhead_after=None, blank_first=(), flow=False):
        """A table: a header row of words, then rows with a word in the first column and numbers in the others."""
        s.need(4 if flow else rows + 4); xs = [LEFT + 10 + k * (RIGHT - LEFT - 20) / cols for k in range(cols)]; right = RIGHT - 10
        if caption: s.text(LEFT + 10, s.y, caption, 9); s.y += LEAD + 2
        if ruled: s.page.draw_line((LEFT + 10, s.y - 10), (right, s.y - 10), width=0.6)
        cells = []; head = [f"{tag}h{k + 1} {s.rng.choice(WORDS)}" for k in range(cols)]
        for k, t in enumerate(head): s.text(xs[k], s.y, t, BODY, "tibo" if bold_head else "tiro")
        s.y += LEAD
        if ruled: s.page.draw_line((LEFT + 10, s.y - 10), (right, s.y - 10), width=0.4)
        for r in range(rows):
            row = [f"{tag}{r + 1}1 {s.rng.choice(WORDS)}"] + [str(s.rng.randint(10, 9999)) for k in range(1, cols)]
            if empty == (r, len(row) - 2): row[-2] = ""                                # a cell left empty, as real tables have
            if r in blank_first: row[0] = ""                                           # a row that carries on under the one above: no first cell
            if flow and s.y + LEAD > s.foot_y: s.new_page()                            # a long table runs on to the next page
            cells.append(row)
            for k, t in enumerate(row):
                if t: s.text(xs[k], s.y, t, BODY)
            s.y += LEAD
            if subhead_after == r:                                                     # a sub-heading set across the table
                t = f"{tag}sub {s.rng.choice(WORDS)} {s.rng.choice(WORDS)}"; cells.append([t]); s.text(LEFT + 60, s.y, t, BODY, "tiit"); s.y += LEAD
        if ruled: s.page.draw_line((LEFT + 10, s.y - 10), (right, s.y - 10), width=0.6)
        s.truth.setdefault("tables", []).append(dict(rows=rows, cols=cols, head=head, cells=cells, caption=caption)); s.y += LEAD
    def columns_of_words(s, rows=6, tag="w"):
        """Words set in two aligned columns with no rules and no header. It may be a table or not: the converter must not guess."""
        s.need(rows + 1)
        for r in range(rows):
            a, b = f"{tag}{r + 1}a", f"{tag}{r + 1}b"; s.truth["markers"] += [a, b]
            s.text(LEFT + 14, s.y, a + " " + s.rng.choice(WORDS), BODY); s.text(LEFT + 170, s.y, b + " " + s.rng.choice(WORDS), BODY); s.y += LEAD
        s.truth.setdefault("unsure_pages", []).append(s.n); s.y += LEAD
    def picture(s, caption=None, w=200, h=110):
        """A picture made here from coloured blocks (no file is read), with a caption under it if one is given."""
        s.need(int(h / LEAD) + 4)
        pm = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h)); pm.clear_with(235)
        for k in range(6): pm.set_rect(pymupdf.IRect(10 + 30 * k, 10 + s.rng.randint(0, 60), 30 + 30 * k, h - 10), (s.rng.randint(0, 200), s.rng.randint(0, 200), s.rng.randint(0, 200)))
        x0 = (W - w) / 2; s.page.insert_image(pymupdf.Rect(x0, s.y, x0 + w, s.y + h), pixmap=pm); s.y += h + 12
        if caption: s.text(W / 2 - s.width(caption, 8.5) / 2, s.y, caption, 8.5); s.y += LEAD
        s.truth.setdefault("pictures", []).append(dict(page=s.n, caption=caption)); s.y += LEAD
    def drawing(s, caption):
        """A figure drawn with lines, which is not a stored picture, and its caption."""
        s.need(9); s.page.draw_rect(pymupdf.Rect(150, s.y, 280, s.y + 70), width=0.8); s.page.draw_line((150, s.y), (280, s.y + 70)); s.y += 82
        s.text(W / 2 - s.width(caption, 8.5) / 2, s.y, caption, 8.5); s.y += 2 * LEAD; s.truth.setdefault("lone_captions", []).append(s.n)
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

def features_book(path, starts=None):
    """Title page, copyright page, dedication, contents, then chapters with lists, tables and pictures."""
    if starts is None:
        import tempfile
        starts = features_book(os.path.join(tempfile.mkdtemp(), "draft.pdf"), starts={})["starts"]
    b = Book(3); b.offset = None
    b.new_page(opening=True, label=None); b.text(96, 280, "THINGS IN ROWS", 24); b.text(170, 340, "Odo Sample", 15); b.text(150, 560, "Imaginary Press", 9)
    b.new_page(opening=True, label=None)
    for k, t in enumerate(["Copyright \u00a9 2026 Odo Sample", "All rights reserved.", "First published by Imaginary Press.", "ISBN 000-0-00-000000-0", "Printed in a made-up place."]): b.text(LEFT, 420 + 12 * k, t, 8)
    b.new_page(opening=True, label=None); b.text(150, 250, "For Mira and Tomas", 11, "tiit")
    b.offset = 3
    names = ["Lists of Things", "Tables of Things", "Pictures of Things"]
    b.contents([(t, starts.get(t, "0")) for t in names])
    b.title(names[0])
    for p in range(3): b.para(marker=f"a{p + 1:02d}")
    b.bullets(4)
    for p in range(2): b.para(marker=f"a{p + 4:02d}")
    b.numbered(5)
    for p in range(3): b.para(marker=f"a{p + 6:02d}")
    b.title(names[1])
    for p in range(2): b.para(marker=f"c{p + 1:02d}")
    b.table(rows=5, cols=3, ruled=True, bold_head=True, caption="Table 1. Counts of made-up things", tag="t")
    for p in range(2): b.para(marker=f"c{p + 3:02d}")
    b.table(rows=4, cols=4, ruled=False, bold_head=True, tag="u", empty=(2, 2))
    for p in range(2): b.para(marker=f"c{p + 5:02d}")
    b.new_page(); b.para(marker="c07"); b.columns_of_words(6); b.para(marker="c08")
    b.title(names[2])
    for p in range(2): b.para(marker=f"d{p + 1:02d}")
    b.picture("Figure 1. Coloured blocks of several heights")
    for p in range(2): b.para(marker=f"d{p + 3:02d}")
    b.picture(None)
    b.para(marker="d05")
    b.picture("Fig. 2 More coloured blocks", w=160, h=80); b.para(marker="d08"); b.truth["markers"].remove("d08"); b.truth["markers"].insert(b.truth["markers"].index("d05") + 1, "d08")
    b.new_page(); b.para(marker="d06"); b.drawing("Figure 3. A box with a line across it"); b.para(marker="d07")
    return b.save(path)

def tables_book(path):
    """Tables that come out in pieces unless they are joined: a sub-heading across the table, a table that runs over two pages, and a ruled table with rows that leave the first cell empty."""
    b = Book(5); b.offset = 0; b.title("Long Tables")
    for p in range(2): b.para(marker=f"g{p + 1:02d}")
    b.table(rows=8, cols=3, ruled=False, bold_head=True, tag="s", subhead_after=3)
    for p in range(2): b.para(marker=f"g{p + 3:02d}")
    b.table(rows=7, cols=4, ruled=True, bold_head=True, tag="r", blank_first=(2, 3, 5))
    for p in range(8): b.para(marker=f"g{p + 5:02d}")
    b.table(rows=46, cols=3, ruled=False, bold_head=True, tag="v", flow=True)
    for p in range(2): b.para(marker=f"g{p + 13:02d}")
    b.title("Lists in Lists")
    for p in range(2): b.para(marker=f"h{p + 1:02d}")
    b.nested()
    for p in range(2): b.para(marker=f"h{p + 3:02d}")
    return b.save(path)

def scanned_book(path):
    """The features book as a scan: every page is one picture, with no text inside the PDF. The right answer is the same."""
    import tempfile
    src = os.path.join(tempfile.mkdtemp(), "source.pdf"); truth = features_book(src)
    a = pymupdf.open(src); out = pymupdf.open()
    for pg in a:
        pm = pg.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
        out.new_page(width=pg.rect.width, height=pg.rect.height).insert_image(pg.rect, pixmap=pm)
    out.save(path); return truth

def figures_book(path):
    """A scanned textbook with figures drawn in thin lines and labelled inside: circles with a name in each, arrows with a letter on them.
    Under each, a caption label on a line of its own ("FIGURE 1.1") and a line that says what the figure is. Also a paragraph that
    starts with "Figure 1.2 shows", a caption label with a box drawn far above it, a caption label under a short dash, a figure close under a
    line of text, and a figure under a word set apart above it."""
    import tempfile
    src = os.path.join(tempfile.mkdtemp(), "source.pdf")
    b = Book(11); b.offset = 0; labels = []; b.truth["figures"] = []
    def diagram(names, close=False):
        b.need(12); y = (b.y - LEAD + 4) if close else b.y + 14; xs = [110 + 95 * k for k in range(len(names))]
        for k, (x, nm) in enumerate(zip(xs, names)):
            b.page.draw_circle((x, y + 22), 20, width=0.7); b.text(x - b.width(nm, 9) / 2, y + 25, nm, 9); labels.append(nm)
            if k: b.page.draw_line((xs[k - 1] + 20, y + 22), (x - 20, y + 22), width=0.7); t = "ab"[k % 2]; b.text((xs[k - 1] + x) / 2 - 2, y + 17, t, 8)
        b.y = y + 44 + 2 * LEAD
    def caption(label, what, after=3):
        b.text(LEFT, b.y, label, 8, "hebo"); b.y += LEAD
        b.text(LEFT, b.y, what, BODY); b.y += after * LEAD
    b.title("Machines Drawn")
    b.para(marker="k01"); b.para(marker="k02")
    diagram(["zork", "plim", "quav"]); caption("FIGURE 1.1", "Three made-up states joined by arrows"); b.truth["figures"].append("FIGURE 1.1")
    b.para(marker="k03")
    b.para(text="Figure 1.2 shows " + b.paragraph(3), marker=None); b.y += LEAD
    diagram(["vemb", "trox"]); caption("FIGURE 1.2", "Two made-up states"); b.truth["figures"].append("FIGURE 1.2")
    b.para(marker="k04"); b.new_page()
    b.para(marker="k05"); b.y += LEAD
    b.page.draw_rect(pymupdf.Rect(150, b.y, 230, b.y + 34), width=0.7); b.y += 34 + 7 * LEAD      # a box drawn far above the next caption
    caption("FIGURE 1.3", "A caption with nothing drawn near it"); b.truth["far_caption"] = "FIGURE 1.3"
    b.para(marker="k06"); b.y += LEAD
    b.page.draw_line((LEFT, b.y), (LEFT + 14, b.y), width=0.7); b.y += LEAD      # only a short dash above it
    caption("FIGURE 1.5", "A caption under a short dash"); b.truth["dash_caption"] = "FIGURE 1.5"
    b.new_page()
    b.text(W / 2 - b.width("Remarks", BODY) / 2, b.y, "Remarks", BODY); b.y += 3 * LEAD      # a word set apart above the figure
    diagram(["gorp", "wilx"]); caption("FIGURE 1.4", "A figure under a word set apart", after=2); b.truth["figures"].append("FIGURE 1.4")
    b.text(LEFT, b.y, "k10 " + b.sentence(6), BODY); b.truth["markers"].append("k10"); b.y += 2 * LEAD      # text at the margin after a blank line
    b.para(text="k09 " + b.sentence(6), marker=None); b.truth["markers"].append("k09")      # one line, with a figure close under it
    diagram(["yolp", "frim"], close=True); caption("FIGURE 1.6", "A figure close under a line of text", after=1); b.truth["figures"].append("FIGURE 1.6")      # the next paragraph follows with no blank line
    b.para(marker="k07"); b.para(marker="k08")
    b.truth["labels"] = labels; b.save(src)
    a = pymupdf.open(src); out = pymupdf.open()
    for pg in a:
        pm = pg.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
        out.new_page(width=pg.rect.width, height=pg.rect.height).insert_image(pg.rect, pixmap=pm)
    out.save(path); return b.truth

def broken_font_book(path):
    """A few pages where some letters come out of the PDF as characters with no meaning, as a broken font gives."""
    b = Book(4); b.offset = 0; b.title("Broken Letters"); n = 0
    for p in range(14):
        text = b.paragraph(4)
        if p % 2 == 0: text = text.replace("e", "\x01", 6); n += 6
        b.para(text=f"x{p + 1:02d} " + text); b.truth["markers"].append(f"x{p + 1:02d}")
    b.truth["broken"] = n
    return b.save(path)

GLYPH_NAMES = "3/iotagrave 65/alpha/epsilonlenisacute/sigmaalt/omegaiota/lenis/Alpha/tau/Zorblax/etaasperiota/omicrongrave"
def glyph_names_book(path):
    """Prose, and on each page a line set in two fonts that name their glyphs as Greek letters and give most of them no character.
    The letters drawn are Latin ones; only the names in the fonts' encodings say Greek. One font has a breathing with no width
    (code 69), the other already maps one of the named codes (66) to a letter of its own, which must be kept."""
    b = Book(6); b.offset = 0; b.title("Named Letters"); lines = 0
    for p in range(8):
        b.para(text=f"y{p + 1:02d} " + b.paragraph(4)); b.truth["markers"].append(f"y{p + 1:02d}")
        if p % 2 == 0:
            b.need(2); b.text(LEFT, b.y, f"g{p + 1:02d}", BODY)
            b.text(LEFT + 40, b.y, "GBAC HAEG AJ\x03I HD EFG", BODY, font="cour"); b.text(LEFT + 220, b.y, "BC", BODY, font="helv")
            b.y += 2 * LEAD; lines += 1
    done = set()
    for page in b.doc:
        for f in page.get_fonts(full=True):
            if f[0] in done or f[3] not in ("Courier", "Helvetica"): continue
            done.add(f[0]); b.doc.xref_set_key(f[0], "Encoding", f"<</Type/Encoding/BaseEncoding/WinAnsiEncoding/Differences[{GLYPH_NAMES}]>>")
            if f[3] == "Courier":
                b.doc.xref_set_key(f[0], "FirstChar", "0"); b.doc.xref_set_key(f[0], "LastChar", "255")
                b.doc.xref_set_key(f[0], "Widths", "[" + " ".join("0" if k == 69 else "600" for k in range(256)) + "]")
            else:
                x = b.doc.get_new_xref(); b.doc.update_object(x, "<<>>")
                b.doc.update_stream(x, b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CMapType 2 def\n1 begincodespacerange\n<00> <ff>\nendcodespacerange\n"
                                       b"1 beginbfchar\n<42> <0051>\nendbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n")
                b.doc.xref_set_key(f[0], "ToUnicode", f"{x} 0 R")
    # tau, epsilon with smooth breathing and acute, alpha, final sigma | the unknown name, alpha with the breathing set after it, tau |
    # alpha, omicron grave, iota grave, eta with rough breathing and iota subscript | the unknown name, omega with iota subscript |
    # capital alpha with the breathing set before it, tau | the code the font maps itself, final sigma
    b.truth["greek"] = ["τἔας", "Hἀτ", "αὸὶᾑ", "Hῳ", "Ἀτ", "Qς"]
    b.truth["greek_lines"] = lines; b.truth["from_names"] = 9 * lines
    return b.save(path)

def margin_book(path):
    """Two pages that both have lines standing left of the commonest left edge. On the first, most lines are a passage set in from the
    margin, and the paragraphs of the text stand at the margin, every line of them: each is one paragraph. On the second, a list of works
    with hanging indents: each entry is its own paragraph, also an entry of one full line that is followed by an entry in lower case."""
    b = Book(8); b.offset = 0; b.title("Outer Margin"); width = RIGHT - LEFT; IN = 20
    low = lambda n: " ".join(b.rng.choice(SMALL) if k % 3 == 1 else b.rng.choice(WORDS) for k in range(n))
    paras = [b.wrap(f"h{p + 1:02d} {low(31)} z{p + 1:02d}.", width) for p in range(4)]
    out = sum(len(x) for x in paras); each = out // 2 + 2
    assert all(len(x) >= 3 for x in paras) and out + 2 * each <= 30, (out, each)
    def body(lines):
        for k, ws in enumerate(lines): b.justified(ws, LEFT, RIGHT, b.y, last=(k == len(lines) - 1)); b.y += LEAD
    def passage():
        lines = b.wrap(" ".join(b.sentence() for _ in range(40)), width - IN)[:each]
        for ws in lines: b.justified(ws, LEFT + IN, RIGHT, b.y); b.y += LEAD
    body(paras[0]); body(paras[1]); passage(); body(paras[2]); passage(); body(paras[3])
    b.truth["margin_paras"] = [(f"h{p + 1:02d}", f"z{p + 1:02d}.") for p in range(4)]; b.truth["margin_lines"] = out
    b.truth["margin_joins"] = sum(len(x) - 1 for x in paras)
    b.title("Works Named"); entries = []
    def one_line(first, tag, stop):
        ws = [first, tag]
        while b.width(" ".join(ws + ["umbrella"]), BODY) < width: ws.append(b.rng.choice(WORDS))
        if stop: ws[-1] += "."
        assert b.width(" ".join(ws), BODY) > width - 5 * BODY           # it is justified, so it ends at the right margin
        b.justified(ws, LEFT, RIGHT, b.y); b.y += LEAD; entries.append(tag)
    def entry(first, tag):
        lines = []; cur = []
        for w in f"{first} {tag} {low(30)}.".split():
            if cur and b.width(" ".join(cur + [w]), BODY) > width - (14 if lines else 0): lines.append(cur); cur = []
            cur.append(w)
        lines.append(cur); assert len(lines) >= 3
        for k, ws in enumerate(lines): b.justified(ws, LEFT + (14 if k else 0), RIGHT, b.y, last=(k == len(lines) - 1)); b.y += LEAD
        entries.append(tag)
    entry("Rabbit", "r01"); entry("Kettle", "r02"); entry("Lantern", "r03")
    one_line("Saddle", "r04", True); entry("van", "r05")              # a full line that ends its entry with a full stop, then an entry in lower case
    one_line("Timber", "r06", False); entry("Walnut", "r07")          # a full line with no full stop, then an entry that opens with a capital
    b.text(LEFT, b.y, "Pebble r08 " + low(3), BODY); b.y += LEAD; entries.append("r08"); entry("de", "r09")      # a short line with no full stop, then an entry in lower case
    b.truth["entries"] = entries
    return b.save(path)

def index_book(path):
    """An index over two pages: most entries fit one line, so the entry lines are the commonest left edge and the turnover lines are the
    few set in. Each entry is its own paragraph, also the one whose turnover opens the second page, and the entry in lower case that
    follows an entry of one full line. Then two pages that must stay as they are: verse whose long lines turn over, with refrain lines
    set in as well; verse with no line set in; verse with refrain lines set far in; and prose paragraphs with no indent above a few long lines that turn over."""
    b = Book(9); b.offset = 0; width = RIGHT - LEFT; IN = 12
    low = lambda n: " ".join(b.rng.choice(SMALL) if k % 3 == 1 else b.rng.choice(WORDS) for k in range(n))
    nums = lambda: ", ".join(str(b.rng.randint(1, 300)) for _ in range(b.rng.randint(1, 3)))
    def wrap(text):                                             # the first line has the whole measure, the lines after it are set in
        lines = []; cur = []
        for w in text.split():
            if cur and b.width(" ".join(cur + [w]), BODY) > width - (IN if lines else 0): lines.append(cur); cur = []
            cur.append(w)
        return lines + [cur]
    def draw(lines):
        for k, ws in enumerate(lines):
            if b.y + LEAD > b.foot_y: b.new_page(label="")
            b.justified(ws, LEFT + (IN if k else 0), RIGHT, b.y, last=(k == len(lines) - 1)); b.y += LEAD
    b.title("Names Listed"); entries = []; ends = {}; first_page = b.n; i = 0
    def entry(first, want, full=False):
        tag = f"x{len(entries) + 1:02d}"; end = f"y{len(entries) + 1:02d}"
        if full:                                                # one line that fills the measure, with no full stop
            ws = [first, tag]
            while b.width(" ".join(ws + ["umbrella", end]), BODY) < width: ws.append(b.rng.choice(WORDS))
            ws.append(end); assert b.width(" ".join(ws), BODY) > width - 5 * BODY
            if b.y + LEAD > b.foot_y: b.new_page(label="")
            b.justified(ws, LEFT, RIGHT, b.y); b.y += LEAD
        else:
            n = 0 if want == 1 else 6
            while True:
                lines = wrap(f"{first} {tag} {low(n)}, {nums()} {end}" if n else f"{first} {tag}, {nums()} {end}")
                if len(lines) >= want: break
                n += 1
            assert len(lines) == want and b.width(" ".join(lines[-1]), BODY) < width - IN - 4 * BODY, (want, lines)
            draw(lines)
        entries.append(tag); ends[tag] = end
    while b.n == first_page or b.y < b.foot_y - 5 * LEAD:
        first = WORDS[(7 * i) % len(WORDS)].capitalize(); left = int((b.foot_y - b.y) // LEAD); i += 1
        if b.n == first_page and left == 1: b.truth["index_straddle"] = f"x{len(entries) + 1:02d}"; entry(first, 2)      # its turnover opens the next page
        elif i == 8: entry(first, 1, full=True); b.truth["index_after_full"] = f"x{len(entries) + 1:02d}"; entry("van", 1)
        elif i % 11 == 5 and left > 3: entry(first, 3)
        elif i % 4 == 1 and left > 2: entry(first, 2)
        else: entry(first, 1)
    assert "index_straddle" in b.truth and b.n == first_page + 1
    b.truth["index_entries"] = entries; b.truth["index_ends"] = ends; b.truth["index_pages"] = 2
    def stanzas(title, kinds, refrain_in):
        b.title(title); count = 0
        for st in range(3):
            for kind in kinds: line(kind, refrain_in); count += 1
            b.y += LEAD
        b.truth.setdefault("verse_pages", {})[title] = count
    def line(kind, refrain_in):
        if kind == "long":
            ws = [b.rng.choice(WORDS).capitalize()]
            while len(wrap(" ".join(ws))) < 2 or len(wrap(" ".join(ws))[-1]) < 2: ws.append(b.rng.choice(SMALL) if len(ws) % 3 == 1 else b.rng.choice(WORDS))
            lines = wrap(" ".join(ws)); assert len(lines) == 2
            b.justified(lines[0], LEFT, RIGHT, b.y); b.y += LEAD; b.text(LEFT + IN, b.y, " ".join(lines[1]), BODY); b.y += LEAD
        else:
            b.text(LEFT + (refrain_in if kind == "refrain" else 0), b.y, b.sentence(b.rng.randint(4, 6)), BODY); b.y += LEAD
    # verse that has the look of entries in one way or another, and must stay verse
    stanzas("Long Lines", ("short", "long", "short", "refrain", "short"), IN)          # long lines turn over; a refrain is set in the same way after a short line
    stanzas("Short Lines", ("short",) * 5, 0)                                          # every line at the margin with a capital, nothing turns over
    stanzas("Deep Lines", ("short", "long", "short", "refrain", "short"), 40)          # long lines turn over; the refrains stand far in
    b.title("Mixed Page"); plain = []                           # paragraphs with no indent and a blank line between them, then four long lines that turn over
    for p in range(3):
        body = low(60).split()
        while True:                                             # the last line must stop well short of the margin
            lines = b.wrap(f"g{p + 1:02d} {' '.join(body)} w{p + 1:02d}.", width)
            if b.width(" ".join(lines[-1]), BODY) < width - 4 * BODY: break
            body.append(b.rng.choice(WORDS))
        assert len(lines) >= 5 and b.width(" ".join(lines[-1]), BODY) < width - 4 * BODY, lines[-1]
        for k, ws in enumerate(lines): b.justified(ws, LEFT, RIGHT, b.y, last=(k == len(lines) - 1)); b.y += LEAD
        b.y += LEAD; plain.append((f"g{p + 1:02d}", f"w{p + 1:02d}."))
    for q in range(4):
        ws = [b.rng.choice(WORDS).capitalize()]
        while len(wrap(" ".join(ws))) < 2 or len(wrap(" ".join(ws))[-1]) < 2: ws.append(b.rng.choice(SMALL) if len(ws) % 3 == 1 else b.rng.choice(WORDS))
        lines = wrap(" ".join(ws)); b.justified(lines[0], LEFT, RIGHT, b.y); b.y += LEAD; b.text(LEFT + IN, b.y, " ".join(lines[1]), BODY); b.y += LEAD
    b.truth["plain_paras"] = plain
    # a few lines of the chapter's text in body type, then a list of works in smaller type with hanging indents: the text is one paragraph
    # and not an entry a line, the list is an entry a paragraph. On the second such page the last line of the text fills the measure,
    # and two more lines of text in body type stand under the list: they are a paragraph of their own, not the end of the last entry
    SM, SLEAD = 9.3, 13; mixed = []; ends2 = {}; prose = []
    def wrap_small(text):
        lines = []; cur = []
        for w in text.split():
            if cur and b.width(" ".join(cur + [w]), SM) > width - (IN if lines else 0): lines.append(cur); cur = []
            cur.append(w)
        return lines + [cur]
    def text_then_list(title, n, short_last, count, tail):
        b.title(title); p = len(prose) + 1
        for k in range(n):
            ws = [f"q{p:02d}"] if k == 0 else [b.rng.choice(WORDS)]            # every line after the first opens in lower case
            if k == n - 1 and short_last:
                ws += [b.rng.choice(SMALL), b.rng.choice(WORDS), f"v{p:02d},"]; b.justified(ws, LEFT, RIGHT, b.y, last=True)
            else:
                tail = [f"v{p:02d},"] if k == n - 1 else []
                while b.width(" ".join(ws + ["umbrella"] + tail), BODY) < width: ws.append(b.rng.choice(SMALL) if len(ws) % 3 == 1 else b.rng.choice(WORDS))
                ws += tail; assert b.width(" ".join(ws), BODY) > width - 5 * BODY
                b.justified(ws, LEFT, RIGHT, b.y)
            b.y += LEAD
        prose.append((f"q{p:02d}", f"v{p:02d},"))
        for e in range(count):
            tag = f"k{len(mixed) + 1:02d}"; end = f"m{len(mixed) + 1:02d}"; first = WORDS[(5 * e + 3 * p) % len(WORDS)].capitalize()
            want = 2 if e % 3 == 1 else 1; extra = 0 if want == 1 else 6
            while True:
                lines = wrap_small(f"{first} {tag} {low(extra)}, {nums()} {end}" if extra else f"{first} {tag}, {nums()} {end}")
                if len(lines) >= want: break
                extra += 1
            assert len(lines) == want and b.width(" ".join(lines[-1]), SM) < width - IN - 4 * BODY, (want, lines)
            for k, ws in enumerate(lines): b.justified(ws, LEFT + (IN if k else 0), RIGHT, b.y, size=SM, last=(k == len(lines) - 1)); b.y += SLEAD
            mixed.append(tag); ends2[tag] = end
        if tail:
            ws = ["j01"]
            while b.width(" ".join(ws + ["umbrella"]), BODY) < width: ws.append(b.rng.choice(SMALL) if len(ws) % 3 == 1 else b.rng.choice(WORDS))
            b.justified(ws, LEFT, RIGHT, b.y); b.y += LEAD
            b.justified([b.rng.choice(WORDS), b.rng.choice(SMALL), b.rng.choice(WORDS), "n01."], LEFT, RIGHT, b.y, last=True); b.y += LEAD
            b.truth["mixed_tail"] = ("j01", "n01.")
    text_then_list("Works Read", 4, True, 14, False); text_then_list("Works Cited", 3, False, 20, True)
    b.truth["mixed_prose"] = prose; b.truth["mixed_entries"] = mixed; b.truth["mixed_ends"] = ends2; b.truth["index_pages"] += 2
    return b.save(path)

def turnover_book(path):
    """Verse set in a measure much narrower than the page, so a long line that turns over stops well short of the right margin. The rest of
    such a line is set in and belongs to the line. Five chapters: lines that turn over; verse where every second line is set in the same
    way after a line that had room for more (they stay lines of their own); lines set in that are not turnovers (after a full stop, with a
    capital, after a blank line); text with verse quoted in smaller type, whose lines turn over too; and centred verse, where a line under the longest line starts further in."""
    b = Book(11); b.offset = 0; VW, IN = 200, 14; n = [0]; tags = {}; apart = []
    low = lambda k: [b.rng.choice(SMALL) if q % 3 == 1 else b.rng.choice(WORDS) for q in range(k)]
    def tag(title): n[0] += 1; tags[title].append(f"t{n[0]:02d}"); return tags[title][-1]
    def filled(last, nxt, size=BODY):                           # a line that ends in the word given and fills the measure: the word that comes next does not fit
        ws = [b.rng.choice(WORDS).capitalize()]
        for _ in range(80):
            w = b.rng.choice(SMALL) if len(ws) % 3 == 1 else b.rng.choice(WORDS)
            if b.width(" ".join(ws + [w, last]), size) <= VW: ws.append(w)
        ws.append(last); assert b.width(" ".join(ws), size) <= VW < b.width(" ".join(ws + [nxt]), size) and len(ws) >= 4, ws
        return " ".join(ws)
    def short(title, x=LEFT, size=BODY, lead=LEAD, cap=True):
        ws = low(b.rng.randint(2, 3)) + [tag(title)]
        if cap: ws[0] = ws[0].capitalize()
        b.text(x, b.y, " ".join(ws), size); b.y += lead; return ws[-1]
    def long(title, size=BODY, lead=LEAD):                      # a line too long for the measure: its last words go on the next line, set in
        rest = low(3); last = b.rng.choice(WORDS)
        b.text(LEFT, b.y, filled(last, rest[0], size), size); b.y += lead; b.text(LEFT + IN, b.y, " ".join(rest + [tag(title)]), size); b.y += lead
    def set_in(title, first, size=BODY, lead=LEAD, x=LEFT + IN):
        b.text(x, b.y, " ".join([first] + low(2) + [tag(title)]), size); b.y += lead; apart.append(tags[title][-1])
    def chapter(title, sentences=3):
        if tags: assert b.y <= b.foot_y, b.y                 # the chapter before fits its page
        b.title(title); tags[title] = []; b.para(b.paragraph(sentences)); b.y += LEAD
    chapter("Narrow Lines")
    for st in range(3):
        for kind in ("short", "long", "short", "long"): long("Narrow Lines") if kind == "long" else short("Narrow Lines")
        if st < 2:                                              # a line set far in under a full line is a line of its own
            w = b.rng.choice(WORDS); b.text(LEFT, b.y, filled(tag("Narrow Lines"), w), BODY); b.y += LEAD; set_in("Narrow Lines", w, x=LEFT + 30)
        b.y += LEAD
    chapter("Second Lines")                                     # couplets: the second line set in, in lower case, after a line that stops early
    for st in range(3):
        for c in range(3): short("Second Lines"); apart.append(short("Second Lines", x=LEFT + IN, cap=False))
        b.y += LEAD
    long("Second Lines")                                        # one line here does turn over. With second lines set in all over the page nothing says so: it is left in two
    chapter("Other Lines")
    for st in range(2):
        short("Other Lines"); w = b.rng.choice(WORDS)
        b.text(LEFT, b.y, filled(tag("Other Lines") + ".", w), BODY); b.y += LEAD; set_in("Other Lines", w)                    # the line ends its sentence
        short("Other Lines")
        b.text(LEFT, b.y, filled(tag("Other Lines"), w), BODY); b.y += LEAD; set_in("Other Lines", w.capitalize())             # the line set in starts with a capital
        short("Other Lines")
        b.text(LEFT, b.y, filled(tag("Other Lines"), w), BODY); b.y += 2 * LEAD; set_in("Other Lines", w)                      # a blank line, then a line set in: the next stanza
        short("Other Lines"); b.y += LEAD
    chapter("Quoted Lines"); SM, SLEAD = 8.5, 12               # text in body type, verse in smaller type under it
    for st in range(3):
        for kind in ("short", "long", "short", "long"): long("Quoted Lines", SM, SLEAD) if kind == "long" else short("Quoted Lines", size=SM, lead=SLEAD)
        w = b.rng.choice(WORDS)
        b.text(LEFT, b.y, filled(tag("Quoted Lines"), w, SM), SM); b.y += LEAD; set_in("Quoted Lines", w)                      # a line in body type set in under a full line in small type
        b.y += LEAD
    chapter("Centred Lines", 8); mid = LEFT + 150               # centred verse: a shorter line under the longest one starts further in, and is no turnover
    def centred(ws): b.text(mid - b.width(" ".join(ws), BODY) / 2, b.y, " ".join(ws), BODY); b.y += LEAD; return mid - b.width(" ".join(ws), BODY) / 2
    for st in range(3):
        xs = [centred([b.rng.choice(WORDS).capitalize()] + low(1) + [tag("Centred Lines")]) for _ in range(2)]
        while True:
            top = [b.rng.choice(WORDS).capitalize()] + low(5); under = low(4)
            if 18 <= b.width(" ".join(top + ["t00"]), BODY) - b.width(" ".join(under + ["t00"]), BODY) <= 30: break
        xa = centred(top + [tag("Centred Lines")]); centred(under + [tag("Centred Lines")]); apart.append(tags["Centred Lines"][-1])
        xs += [centred([b.rng.choice(WORDS).capitalize()] + low(1) + [tag("Centred Lines")])]
        assert all(abs(x - xa) > 4 for x in xs), (xa, xs)           # no other line starts where the long one does
        b.y += LEAD
    b.truth["turn_tags"] = tags; b.truth["turn_apart"] = apart; assert b.y <= b.foot_y, b.y; b.truth["turn_joined"] = 6 + 6
    b.truth["turn_left_in_two"] = {"Narrow Lines": 0, "Second Lines": 1, "Other Lines": 0, "Quoted Lines": 0, "Centred Lines": 0}
    return b.save(path)

def deep_book(path):
    """Text with entries whose first line fills the measure and whose last words stand on the next line, set far in (further than any
    first-line indent). The two lines are one paragraph. The last three chapters: lines set far in that are not the rest of the line above: after a
    full stop, with a capital, after a line that stops short, set in no further than a first-line indent, in smaller type, after a blank
    line, and set in very far."""
    b = Book(12); b.offset = 0; n = [0]; IN, DEEP = 14, 18
    low = lambda k: [b.rng.choice(SMALL) if q % 3 == 1 else b.rng.choice(WORDS) for q in range(k)]
    def tag(): n[0] += 1; return f"d{n[0]:02d}"
    def full(x, first, end=""):                                 # a line from x to the right margin; the tag is its second word
        ws = [first, tag()]
        while b.width(" ".join(ws + ["umbrella"]), BODY) < RIGHT - x: ws.append(b.rng.choice(WORDS))
        ws[-1] += end; b.justified(ws, x, RIGHT, b.y); b.y += LEAD; return ws[1]
    def rest(x, first=None, size=BODY, fill=False):             # the line under it; the tag is its last word
        ws = [first or b.rng.choice(WORDS)] + low(2); t = tag()
        if fill:
            while b.width(" ".join(ws + ["umbrella", t]), size) < RIGHT - x: ws.append(b.rng.choice(WORDS))
            b.justified(ws + [t], x, RIGHT, b.y, size=size)
        else: b.text(x, b.y, " ".join(ws + [t]), size)
        b.y += LEAD; return t
    def text(): b.para(b.paragraph(4))
    def fits(): assert b.n == len(b.truth["chapters"]) and b.y <= b.foot_y, (b.n, b.y)      # each chapter is one page
    joined = []; apart = []
    def entry(first="Lantern", fill=False): joined.append((full(LEFT + IN, first), rest(LEFT + IN + DEEP, fill=fill)))
    def case(a, r): apart.append((a(), r())); text()
    b.title("Deep Lines"); text(); entry(); text(); entry(fill=True); text()                # the second one's last line fills the measure too
    fits(); b.title("More Deep Lines"); text(); entry(); entry("Walnut"); text(); entry(); text()       # two entries with no text between them
    fits(); b.title("Lines Apart"); text()
    case(lambda: full(LEFT + IN, "Kettle", "."), lambda: rest(LEFT + IN + DEEP))                                    # the line above ends its sentence
    case(lambda: full(LEFT + IN, "Saddle"), lambda: rest(LEFT + IN + DEEP, "Timber"))                               # a capital
    def short():
        t = tag(); b.text(LEFT + IN, b.y, " ".join(["Pebble", t] + low(3)), BODY); b.y += LEAD; return t
    case(short, lambda: rest(LEFT + IN + DEEP))                                                                     # the line above had room for more
    fits(); b.title("More Lines Apart"); text()
    case(lambda: full(LEFT, "Rabbit"), lambda: rest(LEFT + 10))                                                     # set in like the first line of a paragraph
    case(lambda: full(LEFT + IN, "Marble"), lambda: rest(LEFT + IN + DEEP, size=8.5))                               # smaller type
    fits(); b.title("Last Lines Apart"); text()
    def after_gap(): b.y += LEAD; return rest(LEFT + IN + DEEP)
    case(lambda: full(LEFT + IN, "Violet"), after_gap)                                                              # a blank line between
    case(lambda: full(LEFT + IN, "Copper"), lambda: rest(LEFT + IN + 45))                                           # set in very far
    fits(); b.truth["deep_joined"] = joined; b.truth["deep_apart"] = apart
    return b.save(path)

def algo_book(path):
    """A book on computing. Procedures set out in numbered steps under a line that names them (M = "On input w:"), a step's further line set in
    deeper, one procedure inside another, and one that goes on to the next page; then text, a numbered list and verse that must stay what they
    are, and an equation over numbered lines and a named procedure with one step, which are not procedures. Then lines that look like headings
    but are not (the last line of a paragraph read as taller, a statement under THEOREM, a line of mathematics) and two real headings."""
    b = Book(13); b.offset = 0; t = b.truth; t["procs"] = []
    def line(x, s_, size=BODY): b.text(x, b.y, s_, size); b.y += LEAD
    def proc(steps, x=LEFT):
        """steps: (depth, text) with depth 0 the naming line; a text that is a list is a step and its further line"""
        items = []
        for d, s_ in steps:
            if isinstance(s_, tuple):
                b.justified(s_[0].split(), x + 40 * d, RIGHT, b.y); b.y += LEAD; line(x + 40 * d + 16, s_[1]); items.append((d, s_[0] + " " + s_[1]))
            else: line(x + (40 * d if d < 2 else 40 + 16 * d), s_); items.append((d, s_))
        t["procs"].append(items)
    b.title("Procedures"); b.para(marker="m01")
    proc([(0, 'M = "On input p01:'), (1, "1. Scan the p02 river once."),
          (1, ("2. If the p03 garden holds a window then copy the letter to the paper and", "go back to the p04 winter.")),
          (1, '3. Otherwise p05, reject."')])
    b.para(marker="m02"); b.numbered(4, tag="n"); b.verse(1, 4); b.para(marker="m03")
    b.title("Nested"); b.para(marker="m04")
    proc([(0, 'S = "On input q01:'), (1, "1. Build the q02 machine T:"), (2, 'T = "On any input q03:'), (3, "1. Run the q04 bridge."), (3, '2. Stop at q05."'),
          (1, "2. Run q06 on T."), (1, '3. If q07 halts, accept."')])
    b.para(marker="m05")
    line(LEFT, "x = y + 1 for every r01 garden:"); line(LEFT + 40, "1. Take the r02 river."); line(LEFT + 40, "2. Take the r03 bridge.")
    b.y += LEAD; line(LEFT, 'N = "On input s01:'); line(LEFT + 40, '1. Accept s02."')
    b.para(marker="m06")
    b.title("Long"); b.para(marker="m07")
    b.para(); b.y = b.foot_y - 2.5 * LEAD
    proc([(0, 'L = "On input u01:'), (1, "1. Read the u02 paper."), (1, "2. Mark the u03 corner.")])
    b.new_page(); proc([(1, "3. Fold the u04 letter."), (1, '4. Then u05, accept."')])
    tail = t["procs"].pop(); t["procs"][-1] += tail                       # the procedure that goes on over the page is one
    b.para(marker="m08")
    b.title("Ends"); b.para(marker="m14")
    proc([(0, 'P = "On input v01:'), (1, "1. Find the v02 key."), (1, '2. Then v03, accept."')])
    line(LEFT + 30, "A line set in v09 under it.")                            # set in further than a step, after the closing quote: not a step
    b.para(marker="m15")
    proc([(0, 'Q = "On input w01:'), (1, "1. Find the w02 key."), (1, "2. Then w03, accept.")])     # the closing quote was not read
    b.para(marker="m16"); b.y = b.foot_y - LEAD
    b.justified(b.paragraph(2).split()[:12], LEFT, RIGHT, b.y); b.new_page(); line(LEFT, "walnut h04 river.", 13); b.y += LEAD     # a last line at the top of a page
    b.para(marker="m17"); b.y = b.foot_y - LEAD; b.text(LEFT, b.y, "Lemon river.", BODY)
    b.new_page(); line(LEFT, "quiet gardens", 13); b.y += LEAD                  # a title at the top of a page, stored in lower case
    b.para(marker="m18")
    b.new_page(); b.y = 200; line(LEFT, "the", 13); line(LEFT, "lantern of", 13); line(LEFT, "silver halls", 13)      # a half-title: short lines only
    b.new_page(); b.para(marker="m19")
    b.title("Lines Like Headings"); b.para(marker="m09")
    ws = b.paragraph(3).split(); b.justified(ws[:12], LEFT, RIGHT, b.y); b.y += LEAD; line(LEFT, "Garden h01 harbour.", 13)     # the last line, read as taller
    b.y += LEAD; line(LEFT, "THEOREM 1.2"); line(LEFT, "Every h02 garden is quiet.", 13); b.y += LEAD
    b.para(marker="m10"); b.y += LEAD
    mid = (LEFT + RIGHT) / 2; s_ = "{ h03 | x = y }"; b.text(mid - b.width(s_, 13) / 2, b.y, s_, 13); b.y += 2 * LEAD
    b.para(marker="m11"); b.y += 1.5 * LEAD
    s_ = "Quiet Harbours"; b.text(mid - b.width(s_, 13) / 2, b.y, s_, 13); b.y += 2 * LEAD
    b.para(marker="m12"); b.y += 1.5 * LEAD; line(LEFT, "Formal Gardens", 13); b.y += LEAD
    b.para(marker="m13")
    t["false_heads"] = ["h01", "h02", "h03", "h04"]; t["real_heads"] = ["Quiet Harbours", "Formal Gardens", "Quiet Gardens", "Silver Halls"]
    return b.save(path)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for name, fn in (("simple.pdf", simple_book), ("notes.pdf", notes_book), ("features.pdf", features_book), ("tables.pdf", tables_book), ("scanned.pdf", scanned_book), ("broken_font.pdf", broken_font_book), ("glyph_names.pdf", glyph_names_book), ("margin.pdf", margin_book), ("index.pdf", index_book), ("turnover.pdf", turnover_book), ("deep.pdf", deep_book), ("figures.pdf", figures_book), ("algo.pdf", algo_book)): print(name, fn(os.path.join(out, name)))
