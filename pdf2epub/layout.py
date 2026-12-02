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
"""Things on a page that are not running text: pictures with their captions, and tables.

Both are found before the text is turned into paragraphs. Their lines are taken out of the page and handed back as
objects with a position, so the paragraph rules never see them. When a table cannot be told from text that merely
lines up, nothing is taken out: the text stays in reading order and the page is reported.
"""
import re, csv, os, statistics, collections

CAPTION = re.compile(r"^(fig(?:ure|s?\.)?|plate|illustration|map|chart|diagram|table)\s*\.?\s*(\d{1,3}|[ivxlc]{1,6})\b", re.I)
NUMERIC = re.compile(r"^[\s(\[]*[-+−–]?[$£€]?\d[\d,.:/\s]*[%°]?[)\]]*\*?$|^[-–—]$")

def text(l): return " ".join(w["t"] for w in l["words"])
def bottom(l): return l["yb"] + 0.3 * l["h"]

# ---------- pictures ----------
def picture_counts(doc):
    """How many pages each stored picture is used on. The same picture on many pages is an ornament or a logo, not a figure."""
    use = collections.Counter()
    for p in doc:
        try:
            for x in {d.get("xref", 0) for d in p.get_image_info(xrefs=True)}: use[x] += 1
        except Exception: pass
    return use

def find_pictures(page, lines, use, has_text=True):
    """Rectangles of the real pictures on a page, in page units. Small marks, repeated ornaments and a scan lying behind the text are left out."""
    W, Hh = page.rect.width, page.rect.height; rects = []
    try: infos = page.get_image_info(xrefs=True)
    except Exception: return []
    for d in infos:
        x0, y0, x1, y1 = d["bbox"]; x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(Hh, y1)
        if x1 - x0 < 5 or y1 - y0 < 5: continue
        if d.get("xref", 0) and use.get(d["xref"], 0) >= 4: continue
        rects.append([x0, y0, x1, y1])
    merged = True                                              # a picture is often stored as strips or tiles that touch
    while merged:
        merged = False
        for a in range(len(rects)):
            for b in range(a + 1, len(rects)):
                A, B = rects[a], rects[b]
                if A[0] <= B[2] + 2 and B[0] <= A[2] + 2 and A[1] <= B[3] + 2 and B[1] <= A[3] + 2:
                    rects[a] = [min(A[0], B[0]), min(A[1], B[1]), max(A[2], B[2]), max(A[3], B[3])]; del rects[b]; merged = True; break
            if merged: break
    out = []
    for r in rects:
        if r[2] - r[0] < 36 or r[3] - r[1] < 36: continue
        if (r[2] - r[0]) * (r[3] - r[1]) > 0.8 * W * Hh and has_text and len(lines) >= 5: continue      # the page itself as a picture, with its text on top
        out.append(dict(x0=r[0], y0=r[1], x1=r[2], y1=r[3]))
    return sorted(out, key=lambda r: (r["y0"], r["x0"]))

def find_pictures_scan(png, lines):
    """Pictures on a scanned page, as rectangles in the page picture's own pixels.

    The reading has put a box round every word. Blank those boxes out, and what ink is left in a solid patch is a picture:
    a photograph, a drawing, a map. Patches at the very edge of the page are shadow from the scanner and are left out.
    """
    from PIL import Image
    import numpy as np
    with Image.open(png) as im: g = im.convert("L"); W, Hh = g.size
    k = max(1, W // 400); small = np.asarray(g.resize((W // k, Hh // k)))
    ink = small < min(150, 0.7 * float(np.median(small)))
    for l in lines:
        for w in l["words"]:
            ink[max(0, w["y"] // k - 1):(w["y"] + w["h"]) // k + 2, max(0, w["x"] // k - 1):(w["x"] + w["w"]) // k + 2] = False
    c = max(4, ink.shape[1] // 40); gh, gw = ink.shape[0] // c, ink.shape[1] // c
    if gh < 6 or gw < 6: return []
    dens = ink[:gh * c, :gw * c].reshape(gh, c, gw, c).mean(axis=(1, 3)); on = dens > 0.06
    on[0, :] = on[-1, :] = False; on[:, 0] = on[:, -1] = False
    seen = np.zeros_like(on); out = []
    for y in range(gh):
        for x in range(gw):
            if not on[y, x] or seen[y, x]: continue
            stack = [(y, x)]; seen[y, x] = True; cells = []
            while stack:
                a, b = stack.pop(); cells.append((a, b))
                for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    p, q = a + da, b + db
                    if 0 <= p < gh and 0 <= q < gw and on[p, q] and not seen[p, q]: seen[p, q] = True; stack.append((p, q))
            y0 = min(a for a, b in cells); y1 = max(a for a, b in cells) + 1; x0 = min(b for a, b in cells); x1 = max(b for a, b in cells) + 1
            if x1 - x0 >= 6 and y1 - y0 >= 3 and len(cells) >= 0.35 * (x1 - x0) * (y1 - y0) and (x1 - x0) * (y1 - y0) >= 24:
                out.append(dict(x0=x0 * c * k, y0=y0 * c * k, x1=min(W, x1 * c * k), y1=min(Hh, y1 * c * k)))
    return sorted(out, key=lambda r: (r["y0"], r["x0"]))

def figure_regions_scan(png, lines, bh):
    """Whole figures on a scanned page, one for each caption label that stands on a line of its own ("FIGURE 1.4").

    A drawing made of thin lines has too little ink to be found as a patch, and the words read inside it (state names, labels)
    cut it into pieces. So start from the caption instead: the figure is the ink straight above it, up to the nearest line of
    body text (a line of two words or more that starts at the text margin), with no blank gap inside it taller than a line.
    Returns rectangles in the page picture's pixels, each with "cap", the index of its caption line."""
    from PIL import Image
    import numpy as np
    if not lines: return []
    with Image.open(png) as im: g = np.asarray(im.convert("L"))
    Hh, W = g.shape; ink = g < min(150, 0.7 * float(np.median(g)))
    edge = int(0.04 * W); ink[:, :edge] = False; ink[:, W - edge:] = False      # shadow from the scanner at the edges
    rows = ink.any(axis=1)
    L = statistics.median_low([l["x0"] for l in lines])        # the text margin
    out = []
    for k, l in enumerate(lines):
        m = CAPTION.match(text(l))
        if not m or m.group(1).lower() == "table" or len(l["words"]) > 3: continue
        top = int(l["y"])
        lim = max([o["y"] + o["h"] for o in lines if o["y"] + o["h"] <= top - 2 and o["x0"] <= L + 2.5 * bh and len(o["words"]) >= 2], default=0)
        y = top - 3; gap = 0; first = None; y_top = None
        while y > lim:
            if rows[y]:
                if first is None:
                    if top - y > 4 * bh: break                 # nothing drawn close above the caption
                    first = y
                y_top = y; gap = 0
            elif first is not None:
                gap += 1
                if gap > 1.2 * bh: break
            y -= 1
        if first is None: continue
        cols = np.where(ink[y_top:first + 1].any(axis=0))[0]
        if len(cols) == 0 or cols[-1] + 1 - cols[0] < 3 * bh or first + 1 - y_top < 2 * bh: continue
        pad = int(0.6 * bh)
        out.append(dict(x0=max(0, int(cols[0]) - pad), y0=max(int(lim), int(y_top) - pad), x1=min(W, int(cols[-1]) + 1 + pad), y1=min(int(first) + 1 + pad, top - 1), cap=k))
    return out

def label_caption_lines(lines, k, bh):
    """A caption label on a line of its own and the lines set close under it at the same margin: what the figure shows.
    The lines of a scan differ a little in height, so this goes by line spacing and margin, not by type size. Line height on a scan is the
    height of the letters, so ordinary line spacing is about 1.6 of it; a gap of a blank line ends the caption."""
    idx = [k]
    while idx[-1] + 1 < len(lines) and len(idx) < 5:
        a, b = lines[idx[-1]], lines[idx[-1] + 1]
        if not 0 < b["yb"] - a["yb"] <= 2.5 * bh or abs(b["x0"] - lines[k]["x0"]) > 0.5 * bh or CAPTION.match(text(b)): break
        idx.append(idx[-1] + 1)
    return idx

def crop(png, r, max_px=1600):
    """That part of a scanned page, as JPEG bytes."""
    from PIL import Image
    import io
    with Image.open(png) as im:
        part = im.convert("L").crop((int(r["x0"]), int(r["y0"]), int(r["x1"]), int(r["y1"])))
        if part.width > max_px: part = part.resize((max_px, max(1, part.height * max_px // part.width)))
        b = io.BytesIO(); part.save(b, "JPEG", quality=85); return b.getvalue(), part.width, part.height

def caption_lines(lines, k, bh):
    """Indexes of the lines that make up the caption starting at line k: the lines that follow closely in the same type."""
    idx = [k]
    while idx[-1] + 1 < len(lines) and len(idx) < 10:
        a, b = lines[idx[-1]], lines[idx[-1] + 1]
        if abs(a["h"] - b["h"]) > 0.6 or b["yb"] - a["yb"] > 1.55 * a["h"] or b["yb"] <= a["yb"] or CAPTION.match(text(b)): break
        if b["x1"] < a["x0"] or b["x0"] > a["x1"]: break
        idx.append(idx[-1] + 1)
    return idx

def match_captions(lines, pics, bh):
    """Pair each caption line ("Figure 3", "Fig. 3", "Plate 2") with the nearest picture that has no text between them.

    Returns ({picture number: [line indexes]}, [line indexes of captions with no picture]). Table captions are not looked at here."""
    got = {}; orphans = []; taken = set()
    for k, l in enumerate(lines):
        m = CAPTION.match(text(l))
        if not m or m.group(1).lower() == "table" or k in taken: continue
        best = None
        for n, p in enumerate(pics):
            if n in got: continue
            below = l["y"] - p["y1"]; above = p["y0"] - bottom(l)
            overlap = min(l["x1"], p["x1"]) - max(l["x0"], p["x0"])
            deep = 0.25 * (p["y1"] - p["y0"])                 # a stored picture often has blank edges, and the caption is set into them
            if overlap > 0 and -deep <= below < 5 * bh: d = abs(below); between = [j for j, o in enumerate(lines) if j != k and p["y1"] - 1 < o["y"] < l["y"] - 1 and min(o["x1"], p["x1"]) > max(o["x0"], p["x0"])]
            elif overlap > 0 and -deep <= above < 5 * bh:
                d = abs(above); cap_end = lines[caption_lines(lines, k, bh)[-1]]
                between = [j for j, o in enumerate(lines) if o["y"] > bottom(cap_end) and bottom(o) < p["y0"] and min(o["x1"], p["x1"]) > max(o["x0"], p["x0"])]
            elif overlap <= 0 and p["y0"] - bh <= l["y"] <= p["y1"]: d = 3 * bh + (l["x0"] - p["x1"] if l["x0"] >= p["x1"] else p["x0"] - l["x1"]); between = [] if d < 6 * bh else [0]     # set beside the picture
            else: continue
            if between: continue
            if best is None or d < best[0]: best = (d, n)
        idx = caption_lines(lines, k, bh)
        if best is not None: got[best[1]] = idx; taken.update(idx)
        else:
            alone = (k == 0 or l["y"] - bottom(lines[k - 1]) > 0.5 * bh or lines[k - 1]["yb"] > l["yb"]) and len(text(l).split()) <= 30
            if alone and len(idx) <= 6 and abs(l["h"] - bh) > 0.4: orphans.append(k)       # in the caption's own type, standing apart from the text
    return got, orphans

def render(page, r, max_px=1600):
    """A picture of that part of the page, as JPEG bytes. Drawing the page, not copying the stored image, keeps masks, colours and overlaid labels right."""
    import pymupdf
    dpi = int(max(72, min(200, max_px / max(1e-6, (r["x1"] - r["x0"]) / 72))))
    pm = page.get_pixmap(clip=pymupdf.Rect(r["x0"], r["y0"], r["x1"], r["y1"]), dpi=dpi, alpha=False)
    if pm.n not in (1, 3): pm = pymupdf.Pixmap(pymupdf.csRGB, pm)
    return pm.tobytes("jpeg", jpg_quality=88), pm.width, pm.height

def read_descriptions(path):
    """pictures.csv -> {file name: description}. A person writes the descriptions; the tool never invents them."""
    if not path or not os.path.exists(path): return {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return {r["file"].strip(): (r.get("description") or "").strip() for r in csv.DictReader(fh) if r.get("file")}

def write_descriptions(path, rows):
    """rows: [(file, pdf page, printed page, caption, description)]"""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["file", "pdf_page", "printed_page", "caption", "description"]); w.writerows(rows)

# ---------- tables ----------
def cells_of(l, gap):
    """Split one line into cells at wide gaps. A number set far to the right that was taken for a line number belongs to the row."""
    ws = l["words"] + ([l["_lnw"]] if l.get("_lnw") is not None and l.get("lineno") else [])
    cells = [[ws[0]]]
    for a, b in zip(ws, ws[1:]):
        if b["x"] - (a["x"] + a["w"]) > gap: cells.append([b])
        else: cells[-1].append(b)
    if not any(ch.isalnum() for w in ws for ch in w["t"]): return [ws]      # a row of dots or dashes is a rule or a gap in the text, not cells
    if any(all(ch in "\u00b7.\u2026\u2025" for w in c for ch in w["t"]) for c in cells): return [ws]      # a lone dot set apart marks a gap in the text; it is not a cell
    return cells

def rules(page):
    """Horizontal ruled lines on the page: (y, x0, x1)."""
    out = []
    if page is None: return out                                # a scanned page: nothing is drawn, the rules are part of the picture
    try: drawings = page.get_drawings()
    except Exception: return out
    for d in drawings:
        r = d["rect"]
        if r.x1 - r.x0 >= 30 and r.y1 - r.y0 <= 1.5 and d.get("type") in ("s", "f", "fs"): out.append((r.y0, r.x0, r.x1))
    return out

def _bands(rows, n):
    """Left and right edge of each column, from the cells that are filled."""
    bands = []
    for j in range(n):
        full = [r[j] for r in rows if len(r) == n and r[j]]    # a row of one cell runs across the whole table and says nothing about the columns
        bands.append((min(c[0]["x"] for c in full), max(c[-1]["x"] + c[-1]["w"] for c in full)))
    return bands

def by_bands(l, bands, n, bh, rows=None):
    """The words of a line dealt into the table's columns by where they stand. None when a word lies across two columns or outside
    the table, or (when the rows so far are given) when a cell does not start where a left-aligned column starts."""
    ws = l["words"] + ([l["_lnw"]] if l.get("_lnw") is not None and l.get("lineno") else []); row = [[] for _ in range(n)]
    if not any(ch.isalnum() for w in ws for ch in w["t"]): return None
    for w in ws:
        m = max((k for k in range(n) if bands[k][0] - 0.5 * bh <= w["x"]), default=None)
        if m is None or (m + 1 < n and w["x"] + w["w"] > bands[m + 1][0] + 0.3 * bh) or (m == n - 1 and w["x"] + w["w"] > bands[m][1] + 3 * bh): return None
        row[m].append(w)
    for m in range(n if rows else 0):
        ls = [r[m][0]["x"] for r in rows if len(r) == n and r[m]]
        if row[m] and len(ls) >= 2 and max(ls) - min(ls) < 0.8 * bh and abs(row[m][0]["x"] - statistics.median(ls)) > 0.8 * bh: return None
    return row

def find_tables(page, lines, bh, skip=False):
    """Find tables on one page of a text PDF.

    A table here is three or more rows in a run whose cells sit in the same columns, with clear space between the columns.
    A row may leave cells empty, and a cell may run on to a second line. It is only made into a table when there is more
    evidence than alignment: three or more columns together with ruled lines, a column of numbers or a header row in
    different type; or two columns between ruled lines.
    Anything else that looks set out in columns is left as text and returned as unsure.
    Returns (tables, unsure): tables are dicts with rows of cells of words, the line indexes they use, and y; unsure is a list of runs, each a list of line indexes.
    """
    if skip or len(lines) < 3: return [], []
    gap = 1.2 * bh; cells = [cells_of(l, gap) for l in lines]
    tables = []; unsure = []; k = 0; ruled = None
    while k < len(lines):
        n = len(cells[k])
        if n < 2: k += 1; continue
        j = k; rows = [cells[k]]; used = [[k]]
        while j + 1 < len(lines):
            c = cells[j + 1]; l0, l1 = lines[j], lines[j + 1]
            if l1["yb"] <= l0["yb"] or l1["yb"] - l0["yb"] > 3.2 * max(l0["h"], l1["h"]): break
            if len(c) == n:
                b = _bands(rows + [c], n)
                if all(b[m][1] + 0.3 * bh < b[m + 1][0] for m in range(n - 1)): rows.append(c); used.append([j + 1]); j += 1; continue
                break
            if len(rows) >= 3 or (len(c) < n and len(rows) >= 2):      # the gaps do not show the columns here: place each word by the columns already known
                row = by_bands(lines[j + 1], _bands(rows, n), n, bh, rows); filled = [m for m in range(n) if row and row[m]]
                if row and len(filled) >= 2 and filled[0] == 0:           # a row with a cell left empty, or with two cells set close together
                    rows.append(row); used.append([j + 1]); j += 1; continue
                if row and len(filled) >= 2 and all(NUMERIC.match(" ".join(w["t"] for w in row[m])) for m in filled):      # numbers under the row above, with no first cell: a row of its own, not the end of a long cell
                    rows.append(row); used.append([j + 1]); j += 1; continue
                more = j + 2 < len(lines) and len(cells[j + 2]) >= 2
                if row and filled and filled[0] > 0 and more and l1["yb"] - l0["yb"] < 1.6 * max(l0["h"], l1["h"]):      # the rest of a cell that ran on to a second line
                    rows[-1] = [list(x) for x in rows[-1]]
                    for m in filled: rows[-1][m] = rows[-1][m] + row[m]
                    used[-1].append(j + 1); j += 1; continue
            break
        if len(rows) < 3: k += 1; continue
        b = _bands(rows, n); flat = lambda cell: " ".join(w["t"] for w in cell)
        aligned = 0
        for m in range(n):
            full = [r[m] for r in rows if r[m]]
            ls = [c[0]["x"] for c in full]; rs = [c[-1]["x"] + c[-1]["w"] for c in full]; cs = [(a_ + z_) / 2 for a_, z_ in zip(ls, rs)]
            if len(full) >= 2 and min(max(v) - min(v) if len(v) < 5 else statistics.quantiles(v, n=10)[-1] - statistics.quantiles(v, n=10)[0] for v in (ls, rs, cs)) < 0.8 * bh: aligned += 1
        numeric = []
        for m in range(n):
            full = [r[m] for r in rows[1:] if r[m]]
            numeric.append(len(full) >= 2 and sum(1 for c in full if NUMERIC.match(flat(c))) >= 0.6 * len(full))
        page_refs = n == 2 and sum(1 for r in rows if re.fullmatch(r"[\d,\s–-]{1,12}|[ivxlc]{1,7}", flat(r[-1]).lower())) >= 0.8 * len(rows)
        letters = lambda row: re.sub(r"[^A-Za-z]", "", "".join(flat(c) for c in row))
        head_style = (all(w.get("bold") for c in rows[0] for w in c) and not all(w.get("bold") for c in rows[1] for w in c)) or \
                     (all(w.get("italic") for c in rows[0] for w in c) and not any(w.get("italic") for c in rows[1] for w in c)) or \
                     (len(letters(rows[0])) >= 4 and letters(rows[0]).isupper() and not letters(rows[1]).isupper()) or \
                     (len(letters(rows[0])) >= 4 and all(w.get("sc") for c in rows[0] for w in c) and not all(w.get("sc") for c in rows[1] for w in c))
        y_top = min(lines[u]["y"] for u in used[0]); y_bot = max(bottom(lines[u]) for u in used[-1]); x_l, x_r = b[0][0], b[-1][1]
        if ruled is None: ruled = rules(page)
        span = lambda ru: min(ru[2], x_r) - max(ru[1], x_l) > 0.6 * (x_r - x_l)
        r_above = any(span(ru) and y_top - 2.5 * bh < ru[0] <= y_top + 0.3 * bh for ru in ruled); r_below = any(span(ru) and y_bot - 0.6 * bh <= ru[0] < y_bot + 2.5 * bh for ru in ruled)
        y_h = max(bottom(lines[u]) for u in used[0]); r_head = any(span(ru) and y_h - 0.6 * bh <= ru[0] <= min(lines[u]["y"] for u in used[1]) + 0.3 * bh for ru in ruled)
        boxed = r_above and r_below
        share = sum(len(u) for u in used) / len(lines)
        by_numbers = any(numeric) and not all(numeric) and len(rows) >= 4 and (share < 0.7 or len(rows) >= 8)      # weakest evidence: needs more rows, and many more to fill a page
        sure = aligned == n and ((n >= 3 and (boxed or r_head or head_style or by_numbers)) or (n == 2 and boxed and not page_refs))
        if sure:
            header = bool(r_head or head_style or (any(numeric) and len(rows) >= 4 and not any(NUMERIC.match(flat(c)) for c in rows[0])))
            first, last = used[0][0], used[-1][-1]             # rows right beside it that did not fit its columns: the table may be cut short
            partial = (first > 0 and len(cells[first - 1]) >= 2 and 0 < lines[first]["yb"] - lines[first - 1]["yb"] < 3.2 * bh) or (last + 1 < len(lines) and len(cells[last + 1]) >= 2 and 0 < lines[last + 1]["yb"] - lines[last]["yb"] < 3.2 * bh)
            tables.append(dict(rows=rows, used=[u for us in used for u in us], y=y_top, header=header, cols=n, partial=partial, weak=not (boxed or r_head or head_style)))
        elif aligned == n and not page_refs and (n >= 3 or (len(rows) >= 4 and statistics.median(len(c) for r in rows for c in r if c) <= 4)): unsure.append(dict(rows=rows, used=[u for us in used for u in us], cols=n))
        k = j + 1
    # a table known only by its numbers, on a page where other rows with as many columns could not be settled, is not settled either
    for t in [t for t in tables if t["weak"] and any(u["cols"] == t["cols"] for u in unsure)]:
        tables.remove(t); unsure.append(dict(rows=t["rows"], used=t["used"], cols=t["cols"]))
    # one long table often comes out in pieces: a sub-heading across it, or a row that did not fit, ends a run. Join a table to the
    # piece that follows it when that piece has the same columns in the same places and at most three lines lie between them.
    joined = True
    while joined:
        joined = False
        pieces = sorted([("t", t) for t in tables] + [("u", u) for u in unsure], key=lambda q: min(q[1]["used"]))
        for (ka, A), (kb, B) in zip(pieces, pieces[1:]):
            n = A["cols"]
            if ka != "t" or B["cols"] != n or (kb == "u" and A["weak"]): continue
            last, first = max(A["used"]), min(B["used"]); between = list(range(last + 1, first)); seq = [last] + between + [first]
            if len(between) > 3 or any(not (0 < lines[q]["yb"] - lines[p_]["yb"] <= 3.2 * max(bh, lines[p_]["h"])) for p_, q in zip(seq, seq[1:])): continue
            bA, bB = _bands(A["rows"], n), _bands(B["rows"], n); both = _bands(A["rows"] + B["rows"], n)
            if any(min(bA[m][1], bB[m][1]) <= max(bA[m][0], bB[m][0]) and abs(bA[m][0] - bB[m][0]) > 1.5 * bh for m in range(n)): continue      # a column that moved
            if not all(both[m][1] + 0.3 * bh < both[m + 1][0] for m in range(n - 1)): continue
            mid = []
            for q in between:                                  # a line between the pieces: a row, if its words stand in the columns; else one cell across the table
                row = by_bands(lines[q], both, n, bh, A["rows"] + B["rows"])
                mid.append(row if row and sum(1 for c in row if c) >= 2 and row[0] else [[w for c in cells[q] for w in c]])
            A["rows"] = A["rows"] + mid + B["rows"]
            A["used"] = A["used"] + between + B["used"]
            (tables if kb == "t" else unsure).remove(B); joined = True; break
    taken = {u for t in tables for u in t["used"]}
    for t in tables:                                           # rows straight after the table that stand in its columns belong to it too
        n = t["cols"]; q = max(t["used"]) + 1
        while q < len(lines) and q not in taken and 0 < lines[q]["yb"] - lines[q - 1]["yb"] <= 3.2 * max(bh, lines[q - 1]["h"]) and len(cells[q]) >= 2:
            row = by_bands(lines[q], _bands(t["rows"], n), n, bh, t["rows"])
            if not (row and row[0] and sum(1 for c in row if c) >= 2): break
            t["rows"] = t["rows"] + [row]; t["used"] = t["used"] + [q]; taken.add(q); q += 1
    for u in [u for u in unsure if any(x in taken for x in u["used"])]: unsure.remove(u)
    # a table drawn between ruled lines of one width: every line of text between the top rule and the bottom rule is part of it
    boxes = collections.defaultdict(list)
    for y, x0, x1 in (ruled or []): boxes[(round(x0 / 3), round(x1 / 3))].append(y)
    for ys in boxes.values():
        top, foot = min(ys), max(ys); inside = [q for q, l in enumerate(lines) if l["y"] >= top - 1 and l["yb"] <= foot + 1]
        own = [t for t in tables if set(t["used"]) <= set(inside)]
        if len(ys) < 2 or len(inside) < 3 or len(own) != 1 or len(inside) == len(own[0]["used"]): continue
        t = own[0]; n = t["cols"]; b = _bands(t["rows"], n); first = min(t["used"])
        def loose(q):                                          # each piece of the line goes to the column that starts where it starts
            row = [[] for _ in range(n)]; last = -1
            for piece in cells[q]:
                m = min(range(n), key=lambda k: abs(b[k][0] - piece[0]["x"]))
                if abs(b[m][0] - piece[0]["x"]) > bh or m <= last: return [[w for c in cells[q] for w in c]]      # no: one cell across the table
                row[m] = piece; last = m
            return row
        under = [y for y in sorted(ys) if y > top + 1 and any(lines[q]["yb"] <= y + 1 for q in inside) and y <= lines[first]["y"] + 1]
        head = [q for q in inside if under and lines[q]["yb"] <= under[-1] + 1 and q < first]      # the lines above the rule that closes the heading
        rows = []
        if head:
            hr = [[] for _ in range(n)]
            for q in head:
                r = loose(q)
                if len(r) != n: hr = None; break
                hr = [a_ + c for a_, c in zip(hr, r)]
            if hr: rows.append(hr)
            else: head = []
        for q in inside:
            if q in head: continue
            r = by_bands(lines[q], b, n, bh, t["rows"])
            rows.append(r if r and any(r) else loose(q))
        t.update(rows=rows, used=list(inside), y=min(lines[q]["y"] for q in inside), header=bool(head) or t["header"], weak=False)
        for o in [o for o in tables if o is not t and set(o["used"]) & set(inside)]: tables.remove(o)
        for u in [u for u in unsure if set(u["used"]) & set(inside)]: unsure.remove(u)
    for t in tables:                                           # rows right beside a table that did not fit its columns: it may still be cut short
        first, last = min(t["used"]), max(t["used"])
        t["partial"] = (first > 0 and len(cells[first - 1]) >= 2 and 0 < lines[first]["yb"] - lines[first - 1]["yb"] < 3.2 * bh) or (last + 1 < len(lines) and len(cells[last + 1]) >= 2 and 0 < lines[last + 1]["yb"] - lines[last]["yb"] < 3.2 * bh)
    unsure = [u["used"] for u in unsure]
    # a caption line "Table 3 ..." directly above or below belongs to the table
    for t in tables:
        t["caption"] = []
        first, last = min(t["used"]), max(t["used"])
        for start in (first - 1, last + 1):
            if 0 <= start < len(lines) and start not in t["used"] and CAPTION.match(text(lines[start])) and CAPTION.match(text(lines[start])).group(1).lower() == "table":
                idx = [start] if start < first else [i for i in caption_lines(lines, start, bh) if i not in t["used"]]
                t["caption"] = idx; break
            if start == first - 1 and start >= 1 and CAPTION.match(text(lines[start - 1])) and CAPTION.match(text(lines[start - 1])).group(1).lower() == "table" and caption_lines(lines, start - 1, bh)[-1] == start:
                t["caption"] = [start - 1, start]; break
    return tables, unsure
