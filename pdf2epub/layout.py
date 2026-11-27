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
        full = [r[j] for r in rows if r[j]]
        bands.append((min(c[0]["x"] for c in full), max(c[-1]["x"] + c[-1]["w"] for c in full)))
    return bands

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
            if len(c) < n and len(rows) >= 2:                  # fewer pieces than columns: a row with empty cells, or the rest of a cell that ran on
                b = _bands(rows, n); where = []
                for piece in c:
                    px0, px1 = piece[0]["x"], piece[-1]["x"] + piece[-1]["w"]
                    hit = [m for m in range(n) if px0 >= b[m][0] - 0.5 * bh and px1 <= (b[m + 1][0] - 0.3 * bh if m + 1 < n else b[m][1] + 2 * bh)]
                    where.append(hit[0] if hit else None)
                if None not in where and all(x < y for x, y in zip(where, where[1:])):
                    more = j + 2 < len(lines) and len(cells[j + 2]) >= 2
                    if 0 not in where and more and l1["yb"] - l0["yb"] < 1.6 * max(l0["h"], l1["h"]):
                        rows[-1] = [list(x) for x in rows[-1]]
                        for piece, m in zip(c, where): rows[-1][m] = rows[-1][m] + piece
                        used[-1].append(j + 1); j += 1; continue
                    if 0 in where and len(c) >= 2:
                        row = [[] for _ in range(n)]
                        for piece, m in zip(c, where): row[m] = piece
                        rows.append(row); used.append([j + 1]); j += 1; continue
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
                     (len(letters(rows[0])) >= 4 and letters(rows[0]).isupper() and not letters(rows[1]).isupper())
        y_top = min(lines[u]["y"] for u in used[0]); y_bot = max(bottom(lines[u]) for u in used[-1]); x_l, x_r = b[0][0], b[-1][1]
        if ruled is None: ruled = rules(page)
        span = lambda ru: min(ru[2], x_r) - max(ru[1], x_l) > 0.6 * (x_r - x_l)
        r_above = any(span(ru) and y_top - 2.5 * bh < ru[0] <= y_top + 0.3 * bh for ru in ruled); r_below = any(span(ru) and y_bot - 0.6 * bh <= ru[0] < y_bot + 2.5 * bh for ru in ruled)
        y_h = max(bottom(lines[u]) for u in used[0]); r_head = any(span(ru) and y_h - 0.6 * bh <= ru[0] <= min(lines[u]["y"] for u in used[1]) + 0.3 * bh for ru in ruled)
        boxed = r_above and r_below
        share = sum(len(u) for u in used) / len(lines)
        by_numbers = any(numeric) and not all(numeric) and share < 0.7 and len(rows) >= 4      # weakest evidence: needs more rows
        sure = aligned == n and ((n >= 3 and (boxed or r_head or head_style or by_numbers)) or (n == 2 and boxed and not page_refs))
        if sure:
            header = bool(r_head or head_style or (any(numeric) and len(rows) >= 4 and not any(NUMERIC.match(flat(c)) for c in rows[0])))
            first, last = used[0][0], used[-1][-1]             # rows right beside it that did not fit its columns: the table may be cut short
            partial = (first > 0 and len(cells[first - 1]) >= 2 and 0 < lines[first]["yb"] - lines[first - 1]["yb"] < 3.2 * bh) or (last + 1 < len(lines) and len(cells[last + 1]) >= 2 and 0 < lines[last + 1]["yb"] - lines[last]["yb"] < 3.2 * bh)
            tables.append(dict(rows=rows, used=[u for us in used for u in us], y=y_top, header=header, cols=n, partial=partial, weak=not (boxed or r_head or head_style)))
        elif aligned == n and not page_refs and (n >= 3 or (len(rows) >= 4 and statistics.median(len(c) for r in rows for c in r if c) <= 4)): unsure.append([u for us in used for u in us])
        k = j + 1
    # a table known only by its numbers, on a page where other rows with as many columns could not be settled, is not settled either
    for t in [t for t in tables if t["weak"] and any(len(cells[u[0]]) == t["cols"] for u in unsure)]:
        tables.remove(t); unsure.append(t["used"])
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
