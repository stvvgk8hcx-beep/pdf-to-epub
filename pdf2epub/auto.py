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
"""Profile-free conversion. Works from a text layer when the PDF has one and from OCR when it does not.

Stages: read words -> settle OCR readings (vote.py) -> drop running heads -> find headings, paragraphs, verse,
footnotes -> write the EPUB -> check that every word that came in went out -> write a review report.
"""
import os, re, sys, csv, json, html, uuid, base64, io, datetime, statistics, collections
import pymupdf
from . import core, ocr, vote, layout, fontmap, glyphnames
from .core import Hyphenator, write_epub, XHEAD, esc

def now(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def find_java():
    """A java that actually runs. A Mac has /usr/bin/java even when no Java is installed, and Homebrew keeps its own out of PATH."""
    import shutil, subprocess, glob
    cands = [shutil.which("java"), "/opt/homebrew/opt/openjdk/bin/java", "/usr/local/opt/openjdk/bin/java"]
    if os.environ.get("ProgramFiles"): cands += glob.glob(os.path.join(os.environ["ProgramFiles"], "Eclipse Adoptium", "*", "bin", "java.exe"))
    for j in cands:
        if j and os.path.exists(j):
            try:
                if subprocess.run([j, "-version"], capture_output=True, timeout=30).returncode == 0: return j
            except Exception: pass
    return None

def epubcheck_jar():
    """Path of epubcheck.jar if a working Java and the jar are both present, else None."""
    jar = os.environ.get("EPUBCHECK_JAR") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "epubcheck", "epubcheck.jar")
    java = find_java() if os.path.exists(jar) else None
    return jar if java and os.path.exists(jar) else None
ROMAN = re.compile(r"^(?=[ivxlcdm]+$)m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$", re.I)

# ---------- sources ----------
def text_layer_lines(page, i, stats=None):
    """Words from the PDF's own text, keeping the file's character order.

    A space is only believed when the letters either side of it are actually apart: some PDFs put a space
    after every ligature (fi, fl, ff, ft) with no gap at all, which would break the word in two.
    The other way round too: a ligature glyph with a word space after it on the page and no space stored
    ends its word.
    """
    out = []; names = stats.get("_glyph_names") if stats is not None else None
    for ln in core.page_lines(page):
        words = []; cur = []; cs = ln.chars
        def flush():
            if cur:
                known = [fontmap.fix(ch.c, ch.font) for ch in cur]          # expert fonts: old-style digits and small capitals have a published table
                own = [ch.c for ch in cur]
                named = sum(1 for ch in cur if ch.c in names.get(ch.font, ())) if names else 0
                if named:                                  # Greek read from the font's own glyph names: a breathing with no width joins its letter
                    own = glyphnames.settle(cur, names); stats["characters_read_from_glyph_names"] += named; stats.setdefault("_named_pages", set()).add(i)
                t = "".join(k[0] if k else core.LIG.get(c, c) for k, c in zip(known, own))
                if any(known) and stats is not None: stats["characters_given_real_letters"] += sum(1 for k in known if k); stats.setdefault("_mapped_pages", set()).add(i)
                bad = sum(1 for ch in t if core.is_unmapped(ch))
                if bad:                                    # glyphs the PDF gives no real character for
                    t = "".join("\ufffd" if core.is_control(ch) else ch for ch in t)
                    if stats is not None: stats["unmapped_characters"] += bad; stats.setdefault("_unmapped_pages", collections.Counter())[i] += bad
                it = sum(1 for ch in cur if re.search(r"Ital|Obl", ch.font)) * 2 > len(cur)
                bold = sum(1 for ch in cur if re.search(r"Bold|Black|Heavy|Semi|Demi", ch.font)) * 2 > len(cur)
                words.append(dict(t=t, x=min(ch.x0 for ch in cur), y=min(ch.y0 for ch in cur), w=max(ch.x1 for ch in cur) - min(ch.x0 for ch in cur),
                                  h=statistics.median(ch.size for ch in cur), c=100.0, italic=it, bold=bold, agreed=True))
                if any(k and k[1] == "sc" for k in known): words[-1]["sc"] = True
                if any(known): words[-1]["mapped"] = True
                cur.clear()
        is_sup = lambda ch: ch.c.isdigit() and ch.size <= 0.72 * ln.size      # a raised note number
        def close():
            was = bool(cur) and is_sup(cur[-1]); flush()
            if was and words: words[-1]["sup"] = True
        for k, c in enumerate(cs):
            if c.c.strip():
                if cur and c.x0 - cur[-1].x1 > 0.9 * cur[-1].size and not is_sup(c): close()      # far apart: separate words (page numbers, columns)
                if cur and cur[-1].c in core.LIG and c.c.isalpha() and abs(c.size - cur[-1].size) < 0.05 * cur[-1].size and c.x0 - cur[-1].x1 >= 0.15 * cur[-1].size:
                    close()                                # a ligature glyph, then a word space on the page with no space stored: two words
                    if stats is not None: stats["spaces_restored_after_a_ligature"] += 1
                if cur and c.c.isalnum() and c.font != cur[-1].font and (fontmap.fix(cur[-1].c, cur[-1].font) or ("", ""))[0].isdigit(): close()   # a number in the figures font, then text in another font: a line number set against the first word
                if cur and is_sup(c) != is_sup(cur[-1]):
                    close()
                    if is_sup(c) and words: words[-1]["glue"] = True          # the number follows this word with no space
                cur.append(c); continue
            prev = cur[-1] if cur else None
            if prev is not None and len(cur) > 1 and prev.c.isalpha() and cur[-2].c.isalpha() and prev.x1 - prev.x0 < 0.01 * prev.size <= cur[-2].x1 - cur[-2].x0:
                prev = cur[-2]                             # a ligature stored as one wide letter and one with no width (ft): the wide one is where the glyph ends
            nxt = next((x for x in cs[k + 1:] if x.c.strip()), None)
            if prev is not None and nxt is not None and nxt.x0 - prev.x1 < 0.08 * prev.size and nxt.x0 >= prev.x0:
                if stats is not None: stats["phantom_spaces_removed"] += 1
                continue                                   # no real gap: not a word break
            close()
        close()
        if stats is not None: stats["note_numbers_found"] += sum(1 for w in words if w.get("sup"))
        if not words: continue
        lineno = None
        if len(words) >= 2 and re.fullmatch(r"\d{1,4}", words[-1]["t"]) and words[-1]["x"] - (words[-2]["x"] + words[-2]["w"]) > 2.5 * words[-2]["h"]:
            lnw = words.pop(); lineno = lnw["t"]           # a line number set out at the right margin
        out.append(dict(words=words, x0=words[0]["x"], x1=words[-1]["x"] + words[-1]["w"], y=ln.y0, yb=ln.base, h=ln.size, page=i, lineno=lineno))
        if lineno: out[-1]["_lnw"] = lnw
    numbered = [l for l in out if l.get("lineno")]
    if len(numbered) > 0.5 * len(out):                     # nearly every line ends in a number: a contents page or a table, not line numbers
        for l in numbered:
            l["words"].append(l.pop("_lnw")); l["lineno"] = None; l["x1"] = l["words"][-1]["x"] + l["words"][-1]["w"]
    elif stats is not None: stats["line_numbers_found"] += len(numbered)
    return sorted(out, key=lambda l: (round(l["yb"]), l["x0"]))

def split_columns(lines, bh, stats=None):
    """Two columns of text side by side come out of a PDF as single lines running across both.

    Find a gutter: an x position that falls inside a wide gap on many lines and that no word lies across.
    Lines beside the gutter are cut there and read as the whole left column, then the whole right column.
    """
    if len(lines) < 8: return lines
    spans = []                                                 # (line index, gap start, gap end)
    for k, l in enumerate(lines):
        ws = l["words"]
        for n, (a, b) in enumerate(zip(ws, ws[1:])):
            g0, g1 = a["x"] + a["w"], b["x"]
            if g1 - g0 > 1.2 * bh and not re.fullmatch(r"[\divxlc.]{1,6}", "".join(w["t"] for w in ws[n + 1:]).lower()): spans.append((k, g0, g1))
    if len(spans) < 5: return lines
    best = (0, None)
    for _, g0, g1 in spans:
        x = (g0 + g1) / 2; n = len({k for k, a, b in spans if a < x < b})
        if n > best[0]: best = (n, x)
    n, x = best
    if n < 5: return lines
    members = sorted({k for k, a, b in spans if a < x < b})
    side = lambda l: "L" if l["x1"] <= x else "R" if l["x0"] >= x else ("S" if any(w["x"] < x < w["x"] + w["w"] for w in l["words"]) else "B")   # left, right, spanning, both
    lo, hi = members[0], members[-1]
    while lo > 0 and side(lines[lo - 1]) in "LR": lo -= 1      # lines of one column standing alone still belong to it
    while hi + 1 < len(lines) and side(lines[hi + 1]) in "LR": hi += 1
    band = range(lo, hi + 1); kinds = [side(lines[k]) for k in band]
    both = kinds.count("B")
    if kinds.count("S") > 0.1 * len(kinds) or n < 0.5 * max(1, both) or kinds.count("L") + both < 4 or kinds.count("R") + both < 3: return lines
    left, right = [], []
    for k in band:
        l = lines[k]; a = [w for w in l["words"] if w["x"] + w["w"] / 2 < x]; b = [w for w in l["words"] if w["x"] + w["w"] / 2 >= x]
        for part, out in ((a, left), (b, right)):
            if part: out.append(dict(l, words=part, x0=part[0]["x"], x1=part[-1]["x"] + part[-1]["w"], lineno=None))
    if stats is not None: stats["two_column_pages"] += 1
    return lines[:lo] + left + right + lines[hi + 1:]

def has_text_layer(doc, sample=12):
    n = len(doc); idx = sorted(set(int(k * (n - 1) / max(1, sample - 1)) for k in range(sample)))
    return sum(1 for i in idx if len(doc[i].get_text().strip()) > 80) * 2 > len(idx)

# ---------- structure ----------
def key_of(text): return re.sub(r"\d+|\b[ivxlc]+\b", "#", text.lower()).strip()

def strip_furniture(pages):
    """Remove running heads, page numbers and printer's signature marks. Returns the printed page label of each page where one was found."""
    top = collections.Counter(); labels = {}
    hs = [l["h"] for lines, dim in pages.values() for l in lines for _ in l["words"]]
    body = statistics.median(hs) if hs else 10
    for i, (lines, dim) in pages.items():
        if lines: top[key_of(" ".join(w["t"] for w in lines[0]["words"]))] += 1
    with_no = lambda l: " ".join(w["t"] for w in l["words"]) + (" " + l["lineno"] if l.get("lineno") else "")     # a page number far to the right was set aside as a line number
    # where running heads sit: the height on the page that the first line of many pages shares
    firsts = collections.Counter(round(lines[0]["yb"] / 2) for lines, dim in pages.values() if lines and lines[0]["yb"] < 0.14 * dim[1])
    head_y = None
    if firsts and firsts.most_common(1)[0][1] >= max(3, 0.3 * len(pages)): head_y = firsts.most_common(1)[0][0] * 2
    for i, (lines, dim) in pages.items():
        if not lines: continue
        Hh = dim[1]; bh = statistics.median(l["h"] for l in lines)
        def num(text):
            toks = re.findall(r"[A-Za-z0-9]+", text)
            for tok in (toks[:1] + toks[-1:]):                  # a page number sits at one end of the line
                if tok.isdigit() and len(tok) <= 4: return tok
            if len(toks) == 1 and ROMAN.match(toks[0]): return toks[0].lower()
            for tok in (toks[:1] + toks[-1:]):                  # a roman page number beside a running head
                if len(toks) > 1 and ROMAN.match(tok) and (tok.islower() or len(tok) >= 2) and core_roman_val(tok) <= 150: return tok.lower()      # front matter does not run to page mix or dc
            return None
        lines[:] = [l for l in lines if not re.fullmatch(r"\W*this page (is )?intentionally (left )?blank\W*", " ".join(w["t"] for w in l["words"]), re.I)]
        if not lines: continue
        for _ in range(3):                                       # a running head and its page number can be separate pieces on one line
            if not lines: break
            t0 = " ".join(w["t"] for w in lines[0]["words"])
            gap = (lines[1]["y"] - lines[0]["yb"]) if len(lines) > 1 else 9e9
            same_row = len(lines) > 1 and abs(lines[1]["yb"] - lines[0]["yb"]) < 0.5 * bh
            is_num = re.fullmatch(r"\W*(\d{1,4}|[ivxlc]+)\W*", t0, re.I) is not None
            display = lines[0]["h"] > 1.3 * body                # a chapter title often repeats as the running head of its later pages
            # a short chapter's running head is seen only once or twice: know it by its place, its page number and the space under it
            gaps = sorted(b_["y"] - a_["yb"] for a_, b_ in zip(lines[1:], lines[2:]) if b_["yb"] > a_["yb"])
            by_place = head_y is not None and abs(lines[0]["yb"] - head_y) <= 2 and num(with_no(lines[0])) is not None and len(t0.split()) <= 12 and len(lines) > 3 and gaps and gap > max(1.5 * gaps[len(gaps) // 2], gaps[len(gaps) // 2] + 0.3 * bh)
            if lines[0]["yb"] < 0.14 * Hh and not display and (is_num or by_place or (top[key_of(t0)] >= 3 and len(lines) > 1 and (gap > 0.5 * bh or same_row))):
                if num(with_no(lines[0])): labels.setdefault(i, num(with_no(lines[0])))
                lines.pop(0)
            else: break
        while lines:
            tl = " ".join(w["t"] for w in lines[-1]["words"]); low = lines[-1]["y"] > 0.8 * Hh
            if low and re.fullmatch(r"\W*(\d{1,4}|[ivxlc]+)\W*", tl, re.I):
                labels.setdefault(i, num(tl)); lines.pop()
            elif low and len(tl) <= 14 and re.fullmatch(r"[\W\dA-Za-z]{1,3}[\s.,]*[A-Za-z][\s.,]*[A-Za-z0][\s.,]*[—–-]+\s*\S{1,2}", tl.strip()): lines.pop()   # signature mark such as "T.W.D.—2"
            else: break
    return infer_labels(labels, sorted(pages))

def infer_labels(labels, order):
    """Fill in page numbers the print leaves off (chapter openings, blank pages) from the pages either side."""
    seq = {i: n + 1 for n, i in enumerate(order)}
    arab = collections.Counter(seq[i] - int(v) for i, v in labels.items() if v.isdigit())
    if arab:
        off, votes = arab.most_common(1)[0]
        if votes >= 3 and votes >= 0.8 * sum(arab.values()):
            first = min(seq[i] for i, v in labels.items() if v.isdigit() and seq[i] - int(v) == off)
            start = max(off + 1, min(first, off + 1))
            for i in order:
                if seq[i] >= start: labels[i] = str(seq[i] - off)
            rom = collections.Counter(seq[i] - core_roman_val(v) for i, v in labels.items() if not v.isdigit() and seq[i] < start)
            for i in [i for i, v in labels.items() if not v.isdigit()]: del labels[i]      # roman numerals are refilled below, or left out
            if rom:
                roff, rv = rom.most_common(1)[0]
                if rv >= 0.6 * sum(rom.values()):
                    for i in order:
                        if roff < seq[i] < start: labels[i] = to_roman(seq[i] - roff)
            labels["_inferred"] = "1"
    return labels

def core_roman_val(s):
    vals = dict(i=1, v=5, x=10, l=50, c=100, d=500, m=1000); t = 0; s = s.lower()
    for k, ch in enumerate(s):
        v = vals.get(ch, 0); t += -v if k + 1 < len(s) and vals.get(s[k + 1], 0) > v else v
    return t
def to_roman(n):
    out = ""
    for v, r in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v: out += r; n -= v
    return out

class Block:
    def __init__(s, kind, cls=""): s.kind = kind; s.cls = cls; s.runs = []; s.lines = []

def line_runs(l):
    runs = []
    prev = None
    for w in l["words"]:
        if runs and not (w.get("sup") and prev is not None and prev.get("glue")): runs.append([" ", frozenset()])
        st = {"i"} if w.get("italic") else set()
        if w.get("sc"): st.add("sc")
        if w.get("sup"): st = {"sup"}
        runs.append([w["t"], frozenset(st)]); prev = w
    if l.get("lineno"): runs.append([l["lineno"], frozenset({"ln"})])
    return runs

ALGO_HEAD = re.compile(r"^[A-Za-z][\w',]{0,4}\s*=\s*[\"“”„«�]")     # M = "On input w:   (a machine or procedure described in steps)
ALGO_STEP = re.compile(r"^\d{1,2}\.$")
ALGO_END = re.compile(r"[\"”�]$")
LABEL = re.compile(r"^(theorem|lemma|corollary|definition|example|proof|claim|proposition)\b", re.I)

def algorithm_lines(lines, bh):
    """Lines of a procedure set out in numbered steps, as in books on computing:  M = "On input w:  then steps "1.", "2." set in under it,
    a step's further lines set in deeper, and maybe a procedure inside a step. The block starts at a line that names the procedure, an equals
    sign and an opening quote, with a numbered step set in at least two body heights right under it, and two steps or more; it goes on while
    lines stay set in from the first line, with no blank line. Returns {line number: "head", "item" or "turn"}."""
    out = {}; k = 0
    tx = lambda q: " ".join(w["t"] for w in lines[q]["words"])
    step = lambda q: bool(lines[q]["words"]) and bool(ALGO_STEP.match(lines[q]["words"][0]["t"]))
    while k + 1 < len(lines):
        x = lines[k]["x0"]; close = lambda a, b: 0 < lines[b]["yb"] - lines[a]["yb"] < 3 * bh
        if not (ALGO_HEAD.match(tx(k)) and step(k + 1) and lines[k + 1]["x0"] - x >= 2 * bh and close(k, k + 1)): k += 1; continue
        j = k + 1; depth = 1 - bool(ALGO_END.search(tx(k + 1)))           # quotes still open: the procedure ends where its closing quote is
        while depth > 0 and j + 1 < len(lines) and lines[j + 1]["x0"] - x >= 2 * bh and close(j, j + 1):
            j += 1; depth += bool(ALGO_HEAD.match(tx(j))) - bool(ALGO_END.search(tx(j)))
        if sum(1 for q in range(k + 1, j + 1) if step(q)) < 2: k += 1; continue
        out[k] = "head"
        for q in range(k + 1, j + 1): out[q] = "item" if (step(q) or ALGO_HEAD.match(tx(q))) else "turn"
        k = j + 1
    return out

def heading_case(t):
    """Small-capital headings are stored as lower case in many PDFs. Give them ordinary capitals."""
    if re.sub(r"[^A-Za-z]", "", t).islower():
        small = {"a", "an", "the", "of", "and", "in", "on", "to", "for", "with", "or"}
        ws = t.split()
        return " ".join(w.upper() if ROMAN.match(w) and len(ws) > 1 and k == len(ws) - 1 else (w if (w in small and k) else w[:1].upper() + w[1:]) for k, w in enumerate(ws))
    return t

BULLETS = "\u2022\u25cf\u25aa\u25a0\u25e6\u2023\u25cb\u25b8\u25ba\u27a2"

def list_marker(l):
    """(kind, value, x where the item's text starts) when the line opens with a bullet, a number or a letter in brackets."""
    ws = l["words"]; w0 = ws[0]; t = w0["t"]
    if w0.get("sup") or not t: return None
    if t[0] in BULLETS:
        if len(t) == 1: return ("ul", t, ws[1]["x"]) if len(ws) > 1 else None
        return ("ul", t[0], w0["x"] + 1.5 * w0["w"] / len(t))
    if len(ws) < 2: return None
    m = re.fullmatch(r"\(?(\d{1,3})[.)]", t)
    if m: return ("ol", int(m.group(1)), ws[1]["x"])
    m = re.fullmatch(r"\(([ivx]{1,5})\)", t)
    if m and core_roman_val(m.group(1)) and to_roman(core_roman_val(m.group(1))) == m.group(1): return ("ol-i", core_roman_val(m.group(1)), ws[1]["x"])
    m = re.fullmatch(r"\(?([a-z])\)", t)
    if m: return ("ol-a", ord(m.group(1)) - 96, ws[1]["x"])
    return None

def find_lists(lines, bh, is_head, carry=None):
    """Mark the lines that belong to bulleted or numbered lists.

    An item is its marker line plus the lines under it that start where its text starts (a hanging indent).
    Bullets need two items in a row, numbers three counting up from 1, so one stray number does not make a list.
    A list set further in, under an item, is a list inside that item; there two items are enough.
    carry is the list left open at the end of the page before: (kind, last value or bullet).
    Returns role per line: None, ("s", list number, kind, continues the carried list, depth) or ("c", list number, depth).
    """
    role = [None] * len(lines); marks = [list_marker(l) for l in lines]; count = [0]
    near = lambda a, b_, pitch: 0 < lines[b_]["yb"] - lines[a]["yb"] <= pitch * max(lines[a]["h"], bh)
    def chain(k, depth, carry):
        """A list starting at line k: fills role and returns the index after its last line, or None when it is not a list."""
        kind, val, tx = marks[k]; mx = lines[k]["x0"]
        cont = bool(carry) and k == 0 and carry[0] == kind and (carry[1] == val if kind == "ul" else carry[1] + 1 == val)
        if kind != "ul" and val != 1 and not cont: return None
        items = []; j = k
        while True:
            e = j
            while e + 1 < len(lines) and not is_head(e + 1) and near(e, e + 1, 1.7):
                nx = e + 1
                if marks[nx] and marks[nx][0] == kind and abs(lines[nx]["x0"] - mx) <= 0.6 * bh: break      # the next item of this list
                if marks[nx] and lines[nx]["x0"] >= mx + 0.8 * bh and depth < 3:                       # a list inside this item
                    keep = list(role); end = chain(nx, depth + 1, None)
                    if end is not None: e = end - 1; continue
                    role[:] = keep
                if abs(lines[nx]["x0"] - tx) <= 0.6 * bh: e += 1; continue
                break
            items.append((j, e)); nx = e + 1
            if nx < len(lines) and marks[nx] and marks[nx][0] == kind and abs(lines[nx]["x0"] - mx) <= 0.6 * bh and near(e, nx, 2.6) \
               and (marks[nx][1] == val if kind == "ul" else marks[nx][1] == val + 1):
                val = marks[nx][1]; tx = marks[nx][2]; j = nx; continue
            break
        if len(items) < (1 if cont else 2 if (kind == "ul" or depth) else 3): return None
        count[0] += 1
        for a, z in items:
            role[a] = ("s", count[0], kind, cont, depth)
            for q in range(a + 1, z + 1):
                if role[q] is None: role[q] = ("c", count[0], depth)
        return items[-1][1] + 1
    k = 0
    while k < len(lines):
        if marks[k] and not is_head(k):
            keep = list(role); end = chain(k, 0, carry)
            if end is not None: k = end; continue
            role[:] = keep
        k += 1
    return role

def contents_pages(pages, bh):
    """Which pages are the book's contents pages. The same test build_blocks uses, run early so tables are not looked for there."""
    fold = lambda s: re.sub(r"[\W_]", "", s.lower()); out = set(); inside = False
    for i in sorted(pages):
        lines = pages[i][0]
        if not lines: continue
        if any(fold(" ".join(w["t"] for w in l["words"])) in ("contents", "tableofcontents") for l in lines[:3]): inside = True
        elif inside:
            ends = sum(1 for l in lines if re.fullmatch(r"\d{1,4}|[ivxlc]{1,7}", l["words"][-1]["t"].lower()) or l.get("lineno"))
            if lines[0]["h"] > 1.3 * bh or ends < 0.3 * len(lines): inside = False
        if inside: out.add(i)
    return out

def narrow_turnovers(lines, vflag, bh, stray_stops=True, centred_stops=True):
    """Verse in a measure narrower than the page: the lines that are the rest of the verse line above them (a long line turned over,
    its last words set in on the next line). Returns their numbers. A line counts when it stands 0.75 to 1.75 body heights further in than
    the verse line above, in the same type, with no blank line between, starts in lower case, the line above does not end a sentence, and
    its first word would not have fitted at the end of the line above. The measure is the longest verse line on the page in the type of
    the line above. A line with the same middle as the line above is centred under it, not set in (centred verse: a shorter line starts
    further in). Lines set in like that after a line that had room for more show the page sets lines in for another reason (second
    lines of couplets, refrains): then nothing on the page is joined at that left edge."""
    same = lambda a, b: abs(a["h"] - b["h"]) < 0.05 * max(a["h"], b["h"], 1e-6)
    def shaped(k):
        a, l = lines[k - 1], lines[k]
        return vflag[k] and vflag[k - 1] and l["words"] and a["words"] and same(a, l) and 0.75 * bh <= l["x0"] - a["x0"] < 1.75 * bh and 0 < l["yb"] - a["yb"] < 1.6 * bh
    def fills(k):
        a, l = lines[k - 1], lines[k]
        measure = max(q["x1"] for j, q in enumerate(lines) if vflag[j] and same(q, a))
        gaps = [w2["x"] - (w1["x"] + w1["w"]) for w1, w2 in zip(a["words"], a["words"][1:])]
        space = max(min(gaps), 0) if gaps else 0.2 * a["h"]
        centred = centred_stops and abs((a["x0"] + a["x1"]) - (l["x0"] + l["x1"])) < 0.54 * bh
        return not centred and a["x1"] + space + l["words"][0]["w"] > measure
    cand = [k for k in range(1, len(lines)) if shaped(k)]; full = {k: fills(k) for k in cand}; out = set()
    for k in cand:
        a, l = lines[k - 1], lines[k]
        if not full[k]: continue
        if stray_stops and any(not full[q] and abs(lines[q - 1]["x0"] - a["x0"]) < 0.27 * bh and same(lines[q - 1], a) for q in cand): continue
        if l["words"][0]["t"][:1].islower() and not re.search(r"[.?!][\"'”’)\]]*$", a["words"][-1]["t"]): out.add(k)
    return out

def build_blocks(pages, labels, H, report, extras=None, front=None, extent=None):
    extras = extras or {}; front = front or {}; extent = extent or {}; carry = None; leaving = False
    allh = [l["h"] for lines, dim in pages.values() for l in lines for _ in l["words"]]
    bh = statistics.median(allh) if allh else 10
    widths = sorted(l["x1"] - l["x0"] for lines, dim in pages.values() for l in lines if sum(len(w["t"]) for w in l["words"]) > 20)
    full_width = widths[int(len(widths) * 0.9)] if widths else 1e9
    chapters = []; cur_ch = None; cur = None; seq = 0; in_contents = False
    structure_fold = lambda s: re.sub(r"[\W_]", "", s.lower())
    def new_chapter(title, kind=None):
        nonlocal cur_ch, cur
        cur_ch = dict(title=title, blocks=[], notes=[], type=kind); chapters.append(cur_ch); cur = None
    for i in sorted(pages):
        lines, dim = pages[i]; seq += 1
        lab = labels.get(i) or ("" if labels.get("_inferred") else f"[{seq}]")
        pbrun = [lab, frozenset({"pb"})]; placed = not lab
        ex = sorted(extras.get(i, []), key=lambda e: e[0])          # pictures and tables on this page, by height on the page
        def emit(upto, after_text, end=False, fresh=False):
            nonlocal cur, placed
            if not placed and not end:
                # a picture at the top of a page. If the page goes on with a paragraph from the page before, wait for its first line, so the page
                # marker lands in that paragraph and the picture follows it. If the page opens with a new paragraph: marker, picture, paragraph.
                if not (fresh and ex and ex[0][0] <= upto): return
                if cur_ch is None: new_chapter("Front matter")
                b0 = Block("p", "cont"); b0.runs.append(list(pbrun)); cur_ch["blocks"].append(b0); placed = True; cur = None
            while ex and ex[0][0] <= upto:
                if cur_ch is None: new_chapter("Front matter")
                b = ex.pop(0)[1]; cur_ch["blocks"].append(b)
                if b.kind == "table" and after_text: cur = None      # a table in the run of the text ends the paragraph above it
        if not lines:
            if cur_ch is None: new_chapter("Front matter")
            b = Block("p", "cont"); b.runs.append(list(pbrun)); cur_ch["blocks"].append(b); emit(9e9, False, True); cur = None; continue
        W, Hh = dim
        kind = front.get(i)
        if kind in ("copyright-page", "dedication"): new_chapter(dict(dedication="Dedication").get(kind, "Copyright"), kind); leaving = False
        elif cur_ch is not None and cur_ch.get("type") in ("copyright-page", "dedication"): leaving = True
        tops = [structure_fold(" ".join(w["t"] for w in l["words"])) for l in lines[:3]]
        if any(x in ("contents", "tableofcontents") for x in tops): in_contents = True
        elif in_contents:
            ends = sum(1 for l in lines if re.fullmatch(r"\d{1,4}|[ivxlc]{1,7}", l["words"][-1]["t"].lower()))
            if lines[0]["h"] > 1.3 * bh or ends < 0.3 * len(lines): in_contents = False
        if in_contents:
            merged = []                                     # a title and its page number can be separate pieces on one baseline
            for l in sorted(lines, key=lambda l: (round(l["yb"] / (0.5 * bh)), l["x0"])):
                if merged and abs(merged[-1]["yb"] - l["yb"]) < 0.5 * bh and l["x0"] >= merged[-1]["x1"]:
                    m_ = merged[-1]; m_["words"] = m_["words"] + l["words"]; m_["x1"] = l["x1"]
                else: merged.append(dict(l))
            lines = merged; report["contents_pages"] += 1
        # footnotes: small type at the foot of the page
        k = len(lines)
        mostly_small = sum(1 for l in lines if l["h"] <= 0.87 * bh) > 0.5 * len(lines)     # a notes or index page, not footnotes
        while not mostly_small and k > 0 and lines[k - 1]["h"] <= 0.87 * bh and lines[k - 1]["y"] > 0.55 * Hh: k -= 1
        foot = lines[k:] if k < len(lines) and k > 0 else []
        if foot: lines = lines[:k]
        xs = collections.Counter(round(l["x0"] / (0.25 * bh)) for l in lines)
        Lm = xs.most_common(1)[0][0] * 0.25 * bh
        Lm = statistics.median([l["x0"] for l in lines if abs(l["x0"] - Lm) < 0.4 * bh] or [Lm]); R = max(l["x1"] for l in lines)
        if i in extent and len(lines) < 6:                     # a table took most of the page: its margins are still the page's margins, or a heading above it is not seen as centred
            Lm = min(Lm, extent[i][0]); R = max(R, extent[i][1])
        centre = (Lm + R) / 2; refusals = {}
        pe = sorted(lines[m + 1]["yb"] - lines[m]["yb"] for m in range(len(lines) - 1) if lines[m + 1]["yb"] > lines[m]["yb"])
        pitch_e = pe[len(pe) // 4] if pe else bh * 1.4
        def sc_line(q):                                         # a line all in small capitals, in type a little over the body's but under the size test below
            l = lines[q]; al = [w for w in l["words"] if re.search(r"[A-Za-z]", w["t"])]
            return bool(al) and all(w.get("sc") for w in al) and 1.1 * bh <= l["h"] < 1.18 * bh and len(l["words"]) <= 12 and sum(len(re.sub(r"[^A-Za-z]", "", w["t"])) for w in al) >= 3
        def sc_title(k):
            """The first line of the small-capital title that line k is in, or None. Such a title is one to three lines set close together, with space above and below."""
            if kind in ("copyright-page", "dedication") or not sc_line(k): return None
            near = lambda q: sc_line(q) and sc_line(q + 1) and abs(lines[q]["h"] - lines[q + 1]["h"]) < 0.05 * bh and lines[q + 1]["y"] - lines[q]["yb"] <= 0.6 * bh
            a = z = k
            while a > 0 and near(a - 1): a -= 1
            while z + 1 < len(lines) and near(z): z += 1
            above = a == 0 or lines[a]["y"] - lines[a - 1]["yb"] > 0.6 * bh
            below = z + 1 >= len(lines) or lines[z + 1]["y"] - lines[z]["yb"] > 0.6 * bh
            return a if (above and below and z - a <= 2) else None
        def heading(k, l):
            return ordinary(k, l) or (2 if sc_title(k) is not None else 0)      # a small-capital title is always second level: first on its page, it still does not open a new part
        def ordinary(k, l):
            t = " ".join(w["t"] for w in l["words"]); letters = re.sub(r"[^A-Za-z]", "", t)
            if not letters or len(t.split()) > 12 or kind in ("copyright-page", "dedication"): return 0
            big = l["h"] >= 1.18 * bh
            centred = l["x0"] > Lm + 0.6 * bh and l["x1"] < R - 0.6 * bh and abs((l["x0"] + l["x1"]) / 2 - centre) < 1.5 * bh
            small_caps = all(w.get("sc") for w in l["words"] if re.search(r"[A-Za-z]", w["t"]))      # a line all in small capitals counts as a line in capitals
            caps = (letters.isupper() or small_caps) and len(letters) >= 3
            alone = (k + 1 >= len(lines) or lines[k + 1]["y"] - l["yb"] > 0.6 * bh)
            if not ((big and (centred or caps or alone)) or (centred and caps and alone)): return 0
            why = refused(k, l, t, letters)
            if why: refusals[k] = why; return 0
            return 1 if (k == 0 or all(ordinary(j, lines[j]) for j in range(k))) else 2
        def refused(k, l, t, letters):
            """Why a line that has the look of a heading is not one: a line of mathematics, or one that is mostly not letters; the last line
            of a paragraph, under a full line (by the book's measure, not only the page's) at the page's own line spacing and at its left edge (a scan can read a short last line as taller than the rest); the
            statement under a label line ("THEOREM 1.25"); a page's first line, at the margin, in lower case and ending in a stop or comma, that carries on the paragraph from the page
            before (a title stored in lower case for small capitals has no stop)."""
            if re.search(r"[=<>{}|\\^]", t) or len(letters) < 0.6 * len(re.sub(r"\s", "", t)): return "mathematics"
            if k > 0:
                a = lines[k - 1]
                if a["x1"] > R - 2 * bh and a["x1"] - Lm > 0.8 * full_width and 0 < l["yb"] - a["yb"] < 1.35 * pitch_e and abs(l["x0"] - a["x0"]) < 0.5 * bh: return "last_lines"
                if LABEL.match(a["words"][0]["t"]) and len(a["words"]) <= 3: return "under_a_label"
            elif cur is not None and cur.kind == "p" and t.lstrip()[:1].islower() and re.search(r"[.,;:)]$", t) and abs(l["x0"] - Lm) < 0.5 * bh and not l["words"][0].get("sc"): return "last_lines"
            return None
        ind = [l["x0"] - Lm for l in lines]; vflag = [False] * len(lines)
        hang = sum(1 for x in ind if x < -0.5 * bh) >= 3            # notes and bibliographies: first line out, the rest in
        if hang: report["hanging_indent_pages"] += 1
        # a page of numbered entries (notes): each number that follows the last one opens an entry, and short entries are not verse
        algo = {} if in_contents else algorithm_lines(lines, bh)      # a procedure in numbered steps (below): its steps do not make a page of entries
        opens = [int(l["words"][0]["t"].rstrip(".")) if re.fullmatch(r"\d{1,3}\.?", l["words"][0]["t"]) and len(l["words"]) > 1 and q not in algo else None for q, l in enumerate(lines)]
        nums = [x for x in opens if x is not None]
        entries = len(nums) >= 3 and sum(1 for a, b in zip(nums, nums[1:]) if b == a + 1) >= 0.6 * (len(nums) - 1)
        if entries: report["numbered_entry_pages"] += 1
        if in_contents: hang = False; entries = False
        # a page of entries with hanging indents where most entries fit one line (an index, a list of works): the entry lines are then the
        # commonest left edge, so the test above does not see it. Its shape: lines set in a little always follow a full line (prose sets a line
        # in after a paragraph's short last line), and many lines at the margin open with a capital after a short line or after a line set in
        shape = False
        if not (hang or entries or in_contents) and len(lines) >= 10:
            at = lambda q: abs(ind[q]) < 0.4 * bh
            inn = lambda q: 0.5 * bh <= ind[q] < 1.6 * bh
            pairs = [q for q in range(1, len(lines)) if abs(lines[q]["h"] - lines[q - 1]["h"]) < 0.05 * bh]        # two lines in the same type
            ran = lambda q: lines[q - 1]["x1"] > R - 2 * bh                                                        # the line above fills the measure
            turned = sum(1 for q in pairs if inn(q) and ran(q)); stray = sum(1 for q in pairs if inn(q) and not ran(q))
            opened = sum(1 for q in pairs if at(q) and lines[q]["words"][0]["t"][:1].isupper() and (not ran(q) or inn(q - 1)))
            fit = sum(1 for q in pairs if at(q) or inn(q)); n_ = len(lines) - 1
            shape = turned >= 3 and stray == 0 and opened >= 0.3 * n_ and fit >= 0.9 * n_
        # the entries are the lines in the page's commonest type. A few lines of the chapter's text in body type, a heading or a quotation can share
        # the page: lines in another type are read as on any other page, and a change of type between two lines starts a new paragraph
        ent = [False] * len(lines)
        if shape:
            report["pages_of_entries_found_by_shape"] += 1; report.setdefault("_entry_pages", []).append(i)
            own = collections.Counter(round(l["h"], 2) for l in lines).most_common(1)[0][0]
            ent = [abs(l["h"] - own) < 0.03 * own for l in lines]
        k = len(lines) if (hang or entries or in_contents) else 0
        while k < len(lines):
            j = k
            while j + 1 < len(lines) and ind[k] > 0.75 * bh and ind[j + 1] > 0.75 * bh and (abs(ind[j + 1] - ind[k]) < 0.27 * bh or (ind[k] > 1.5 * bh and ind[j + 1] > 1.5 * bh)) and not heading(j + 1, lines[j + 1]) and not heading(k, lines[k]): j += 1
            if j > k:
                pitch = statistics.median([lines[m + 1]["yb"] - lines[m]["yb"] for m in range(k, j)])
                body_pitch = statistics.median([lines[m + 1]["yb"] - lines[m]["yb"] for m in range(len(lines) - 1)] or [pitch])
                if ind[k] > 1.5 * bh or pitch < 0.96 * body_pitch or j - k >= 2:
                    for m in range(k, j + 1): vflag[m] = True
            k = j + 1
        # verse also shows as a run of lines that stop well short of the right margin (prose only does that on a paragraph's last line)
        short = [(l["x1"] - Lm) < 0.88 * full_width and not heading(k, l) for k, l in enumerate(lines)]
        k = len(lines) if (hang or entries or in_contents) else 0
        while k < len(lines):
            if not short[k]: k += 1; continue
            if k > 0 and not short[k - 1] and not heading(k - 1, lines[k - 1]) and ind[k] < 0.75 * bh and k + 1 < len(lines) \
               and (lines[k]["yb"] - lines[k - 1]["yb"]) <= 1.15 * (lines[k + 1]["yb"] - lines[k]["yb"]):
                k += 1; continue                               # ends the paragraph above
            j = k; n_short = 1
            while j + 1 < len(lines) and not heading(j + 1, lines[j + 1]) and (short[j + 1] or (j + 2 < len(lines) and short[j + 2])):
                j += 1; n_short += short[j]
            while j > k and not short[j]: j -= 1
            if n_short >= 3 and n_short >= 0.75 * (j - k + 1):
                for m in range(k, j + 1): vflag[m] = True
            k = j + 1
        if shape: vflag = [v and not e for v, e in zip(vflag, ent)]      # short entries are not verse; lines in another type keep what was found
        # a procedure set out in numbered steps is not verse, a list or headings. Its steps can go on at the top of the next page, set in
        if cur is not None and cur.kind == "algo" and cur.open and not algo.get(0):
            q = 0
            while q < len(lines) and ind[q] >= 2 * bh and q not in algo:
                algo[q] = "item" if (ALGO_STEP.match(lines[q]["words"][0]["t"]) or ALGO_HEAD.match(layout.text(lines[q]))) else "turn"; q += 1
        for q in algo: vflag[q] = False
        turned = narrow_turnovers(lines, vflag, bh) if any(vflag) else set()
        pitches = sorted(lines[m + 1]["yb"] - lines[m]["yb"] for m in range(len(lines) - 1) if lines[m + 1]["yb"] > lines[m]["yb"])
        pitch0 = pitches[len(pitches) // 4] if pitches else bh * 1.4
        notes_part = cur_ch is not None and structure_fold(cur_ch["title"]).startswith(("notes", "endnotes"))
        role = [None] * len(lines)
        if not (in_contents or mostly_small or notes_part or kind):
            role = find_lists(lines, bh, lambda q: bool(heading(q, lines[q])), carry if (cur is not None and cur.kind == "list") else None)
        for q in algo: role[q] = None
        carry = None
        if leaving and not (heading(0, lines[0]) == 1 and not vflag[0] and not role[0]): new_chapter("Front matter")
        leaving = False
        goes_on = cur is not None and cur.kind == "p" and not role[0] and not vflag[0] and not heading(0, lines[0]) and not in_contents and not entries \
                  and not (ind[0] < 0.4 * bh if ent[0] else ind[0] < -0.5 * bh if hang else ind[0] > 0.75 * bh)
        fresh0 = not goes_on and heading(0, lines[0]) != 1      # a chapter title comes first: its picture belongs under it, not at the end of the chapter before
        nest = [cur] if (cur is not None and cur.kind == "list") else []
        for k, l in enumerate(lines):
            emit(l["y"], k > 0, fresh=(k == 0 and fresh0))
            if k in algo:
                if cur_ch is None: new_chapter("Front matter")
                if algo[k] == "head" or cur is None or cur.kind != "algo":
                    cur = Block("algo"); cur.x = l["x0"] if algo[k] == "head" else Lm; cur.page = i; cur_ch["blocks"].append(cur); report["procedures_in_steps"] += 1
                    report.setdefault("_algo_pages", []).append(i)
                runs = ([list(pbrun)] if not placed else []) + line_runs(l); placed = True
                if algo[k] == "turn" and cur.lines: H.append(cur.lines[-1][1], runs)
                else: cur.lines.append([(l["x0"] - (cur.x if cur.page == i else Lm)) / bh, runs])    # how far in, in body heights, from the procedure's first line
                cur.open = not ALGO_END.search(layout.text(l)); report["procedure_lines"] += 1
                continue
            if role[k]:
                if cur_ch is None: new_chapter("Front matter")
                depth = role[k][4] if role[k][0] == "s" else role[k][2]
                if role[k][0] == "s":
                    lk = role[k][2]; mk = list_marker(l)
                    if depth == 0:
                        if not (cur is not None and cur.kind == "list" and (cur.ln == (i, role[k][1]) or (role[k][3] and cur.ln[0] != i))):
                            cur = Block("list"); cur.ordered = lk != "ul"; cur.items = []; cur.subs = {}; cur_ch["blocks"].append(cur); report["lists"] += 1
                        cur.ln = (i, role[k][1]); cur.items.append([]); carry = (lk, mk[1]); nest = [cur]
                    else:                                         # a list inside the item above it
                        parent = nest[depth - 1]; inner = parent.subs.setdefault(len(parent.items) - 1, [])
                        if not inner or inner[-1].ln != (i, role[k][1]):
                            child = Block("list"); child.ordered = lk != "ul"; child.items = []; child.subs = {}; child.ln = (i, role[k][1]); inner.append(child); report["lists_inside_lists"] += 1
                        nest[depth:] = [inner[-1]]; inner[-1].items.append([])
                    report["list_items"] += 1
                    if lk == "ul":                                # the bullet itself is not text: the reading system draws one
                        l = dict(l, words=([dict(l["words"][0], t=l["words"][0]["t"][1:])] if len(l["words"][0]["t"]) > 1 else []) + l["words"][1:])
                tgt = nest[min(depth, len(nest) - 1)]
                if not placed: tgt.items[-1].append(list(pbrun)); placed = True
                H.append(tgt.items[-1], line_runs(l)); continue
            hd = 0 if vflag[k] else heading(k, l)
            if hd:
                t = " ".join(w["t"] for w in l["words"])
                if t != heading_case(t):
                    for w, nt in zip(l["words"], heading_case(t).split()): w["t"] = nt
                    t = heading_case(t); report["headings_recapitalised"] += 1
                if hd == 1:
                    if cur_ch is not None and cur_ch["blocks"] and cur_ch["blocks"][-1].kind == "h1" and cur_ch["blocks"][-1].page == i:
                        cur_ch["blocks"][-1].runs += [[" ", frozenset()]] + line_runs(l); cur_ch["title"] += " " + t; continue
                    new_chapter(t, "titlepage" if kind == "titlepage" and not any(c.get("type") == "titlepage" for c in chapters) else None)
                elif cur_ch is None: new_chapter("Front matter")
                sc0 = sc_title(k)
                if sc0 is not None and sc0 < k and cur_ch["blocks"] and cur_ch["blocks"][-1].kind == "h2" and getattr(cur_ch["blocks"][-1], "sc_title", None) == (i, sc0):
                    cur_ch["blocks"][-1].runs += [[" ", frozenset()]] + line_runs(l); continue      # the second line of a small-capital title
                b = Block("h1" if hd == 1 else "h2"); b.page = i
                if hd == 2 and sc0 is not None: b.sc_title = (i, sc0)
                if not placed: b.runs.append(list(pbrun)); placed = True
                b.runs += line_runs(l); cur_ch["blocks"].append(b); cur = None; continue
            if cur_ch is None: new_chapter("Front matter")
            if vflag[k]:
                a = k
                while a > 0 and vflag[a - 1]: a -= 1
                z = k
                while z + 1 < len(lines) and vflag[z + 1]: z += 1
                base = min([lines[m]["x0"] for m in range(a, z + 1)] + [lines[m]["x0"] for m in (a - 1, z + 1) if 0 <= m < len(lines) and sc_title(m) is not None])   # a small-capital title next to these lines stands at their margin
                stanza = k > a and lines[k]["yb"] - lines[k - 1]["yb"] > 1.5 * pitch0
                if stanza or not (cur is not None and cur.kind == "verse" and (k > a or k == 0)):
                    cur = Block("verse"); cur_ch["blocks"].append(cur)
                report["verse_lines"] += 1
                if not placed: cur.lines.append([list(pbrun)]); placed = True
                ran_out = k > a and (lines[k - 1]["x1"] - Lm) > 0.8 * full_width
                if l["x0"] > base + 0.6 * bh and ran_out and cur.lines and not (len(cur.lines[-1]) == 1 and "pb" in cur.lines[-1][0][1]): H.append(cur.lines[-1], line_runs(l))
                elif k in turned and k > a and cur.lines and not role[k - 1] and not (len(cur.lines[-1]) == 1 and "pb" in cur.lines[-1][0][1]):
                    # the verse is set in a measure narrower than the page, so the long line did not reach the right margin
                    H.append(cur.lines[-1], line_runs(l)); report["verse_turnovers_joined_in_a_narrow_measure"] += 1
                    if i not in report.setdefault("_turnover_pages", []): report["_turnover_pages"].append(i)
                else: cur.lines.append(line_runs(l))
                continue
            new = (ind[k] < -0.5 * bh if hang else ind[k] > 0.75 * bh) or cur is None or cur.kind != "p"
            if ent[k]: new = ind[k] < 0.4 * bh or cur is None or cur.kind != "p"     # each line at the margin is an entry; a line set in is its turnover
            if in_contents: new = True                      # one contents entry per line
            if entries: new = opens[k] is not None or cur is None or cur.kind != "p" or (not hang and ind[k] > 0.75 * bh and opens[k] is None and k > 0 and lines[k - 1]["x1"] < R - 2 * bh)
            if not new and k > 0 and lines[k]["y"] - lines[k - 1]["yb"] > 1.1 * bh and lines[k - 1]["x1"] < R - 2 * bh: new = True     # blank line between paragraphs
            turn = shape and k > 0 and ent[k] != ent[k - 1]                           # the type changes here: text above a list, or a list above text
            if turn: new = True
            if new and not turn and k > 0 and cur is not None and cur.kind == "p" and not in_contents and not role[k - 1] and not vflag[k - 1]:
                # the line above runs to the right margin and stops inside a word, and this line carries the word on: whatever its indent, it is the same paragraph
                a = lines[k - 1]
                if re.search(r"[^\W\d_]{2}-$", a["words"][-1]["t"]) and l["words"][0]["t"][:1].islower() and a["x1"] > R - 2 * bh \
                   and 0 < l["yb"] - a["yb"] <= 1.5 * pitch0 and abs(l["h"] - a["h"]) < 0.05 * max(a["h"], 1e-6):
                    new = False; report["paragraphs_kept_whole_at_a_broken_word"] += 1
                # a page judged to have hanging indents, where this line and the line above both stand at the outer margin. An entry that
                # fills its line runs on to a line set in; when the line above fills the measure, does not end a sentence, and this line
                # starts in lower case, the two are running text at the margin (the lines set in are a passage beside it), not two entries
                if new and hang and not entries and ind[k] < -0.5 * bh and ind[k - 1] < -0.5 * bh and abs(l["x0"] - a["x0"]) < 0.27 * bh \
                   and a["x1"] > R - 2 * bh and l["words"][0]["t"][:1].islower() and not re.search(r"[.?!][\"'”’)\]]*$", a["words"][-1]["t"]) \
                   and 0 < l["yb"] - a["yb"] <= 1.5 * pitch0 and abs(l["h"] - a["h"]) < 0.05 * max(a["h"], 1e-6):
                    new = False; report["paragraphs_kept_whole_at_the_outer_margin"] += 1
                # a plain page: this line stands much further in than the line above (further than a first line is set in), in the same type and
                # with no blank line between, and starts in lower case; the line above fills the measure and does not end a sentence. It is the
                # rest of that line (an entry or a numbered passage whose later lines are set in), not a new paragraph
                if new and not (hang or entries or ent[k]) and 1.25 * bh <= l["x0"] - a["x0"] < 3.2 * bh and a["x1"] > R - 2 * bh \
                   and l["words"][0]["t"][:1].islower() and not re.search(r"[.?!][\"'”’)\]]*$", a["words"][-1]["t"]) \
                   and 0 < l["yb"] - a["yb"] < 1.6 * bh and abs(l["h"] - a["h"]) < 0.05 * max(a["h"], 1e-6):
                    new = False; report["paragraphs_kept_whole_at_a_line_set_far_in"] += 1; report.setdefault("_far_in_pages", []).append(i)
            if new:
                cur = Block("p", "hang" if (hang or ent[k]) else ("" if ind[k] > 0.75 * bh else "cont")); cur_ch["blocks"].append(cur)
            if not placed: cur.runs.append(list(pbrun)); placed = True
            H.append(cur.runs, line_runs(l))
        if not placed and cur_ch is not None:
            b = Block("p", "cont"); b.runs.append(list(pbrun)); cur_ch["blocks"].append(b)
        for why in refusals.values():
            report["headings_refused_" + why] += 1; report.setdefault("_refused_pages", []).append(i)
        emit(9e9, True, True)
        if foot:
            fb = None
            for l in foot:                                  # each line that opens with a number starts a new note
                w0 = l["words"][0]["t"]
                m = re.fullmatch(r"(\d{1,3})\.?", w0) if (len(l["words"]) > 1) else None
                if m or fb is None:
                    fb = Block("p", "cont"); fb.fn = int(m.group(1)) if m else None; cur_ch["notes"].append((lab, fb))
                H.append(fb.runs, line_runs(l))
            report["footnote_pages"] += 1
    return chapters, bh

def ell(s):
    s = re.sub(r"(?<=[\w’,>])[  ]?\.(?:[  ]?\.){1,2} ?(?=[\w‘<])", " . . . ", s)
    return re.sub(r" \.(?: ?\.){2}(?=[^.])", " . . .", s)

def runs_html(runs, ctx):
    o = []
    for t, st in runs:
        if "pb" in st:
            if not t.strip("[] "): continue                  # a page whose number is not known gets no marker
            ident = "pg" + re.sub(r"\W", "", t)
            if ident in ctx["seen"]: ident += f"-{len(ctx['seen'])}"
            ctx["seen"].add(ident)
            o.append(f'<span epub:type="pagebreak" role="doc-pagebreak" id="{ident}" aria-label=" Page {esc(t.strip("[]"))}. "></span>'); ctx["pages"].append((t.strip("[]"), f'{ctx["file"]}#{ident}')); continue
        e = esc(t)
        if "ln" in st: o.append(f' <span class="ln">{e}</span>'); continue
        link = next((x for x in st if x.startswith("nr:")), None)
        if link:
            ident = next((x[3:] for x in st if x.startswith("id:")), None)
            o.append(f'<a class="nr" epub:type="noteref" role="doc-noteref" href="{link[3:]}"' + (f' id="{ident}"' if ident else "") + f"><sup>{e}</sup></a>"); continue
        if "sup" in st: o.append(f"<sup>{e}</sup>"); continue
        if "sc" in st: e = f'<span class="sc">{e}</span>'
        o.append(f"<i>{e}</i>" if "i" in st else e)
    s = re.sub(r"</i>( ?)<i>", r"\1", "".join(o))
    while True:                                              # small-capital words side by side are one run. Only a small-capital span is joined on: a page marker or a line number before it keeps its own closing tag
        s2 = re.sub(r'(<span class="sc">[^<]*)</span>( ?)<span class="sc">', r"\1\2", s)
        if s2 == s: break
        s = s2
    return ell(s)

CSS = """@namespace epub "http://www.idpf.org/2007/ops";
body { margin: 0 5%; line-height: 1.5; text-align: left; -webkit-hyphens: manual; hyphens: manual; }
h1 { font-size: 1.45em; text-align: center; margin: 2em 0 1.2em; font-weight: normal; }
h2 { font-size: 1.15em; text-align: center; margin: 1.6em 0 0.8em; font-weight: normal; }
p { margin: 0; text-indent: 1.3em; text-align: left; }
p.cont { text-indent: 0; }
p.hang { text-indent: -1.4em; margin-left: 1.4em; }
a.nr { text-decoration: underline; }
div.verse { margin: 0.8em 0 0.8em 1.6em; }
p.vl { text-indent: -1.4em; margin-left: 1.4em; }
div.verse + div.verse { margin-top: 1em; }
div.algorithm { margin: 0.8em 0; } div.algorithm p { text-indent: -1.4em; margin-left: 1.4em; }
div.algorithm p.al1 { margin-left: 3.2em; } div.algorithm p.al2 { margin-left: 5em; } div.algorithm p.al3 { margin-left: 6.8em; } div.algorithm p.al4 { margin-left: 8.6em; }
sup { font-size: 0.7em; line-height: 0; }
span.ln { float: right; font-size: 0.75em; opacity: 0.75; text-indent: 0; padding-left: 1em; }
section.pagenotes { font-size: 0.9em; margin-top: 2em; border-top: 1px solid; }
section.pagenotes p { text-indent: 0; margin-top: 0.4em; }
figure { margin: 1em 0; text-align: center; } figure img { max-width: 100%; }
span.sc { font-variant: small-caps; letter-spacing: 0.04em; }
figcaption { font-size: 0.9em; margin-top: 0.4em; text-align: left; }
ul, ol { margin: 0.6em 0; padding-left: 1.6em; } li { margin: 0.2em 0; }
ol.printed { list-style: none; padding-left: 0; } ol.printed li { text-indent: -1.6em; margin-left: 1.6em; }
table { border-collapse: collapse; margin: 1em 0; font-size: 0.92em; }
caption { text-align: left; font-style: italic; margin-bottom: 0.3em; }
th, td { border-top: 1px solid; border-bottom: 1px solid; padding: 0.2em 0.6em 0.2em 0; text-align: left; vertical-align: top; }
div.cover { text-align: center; } div.cover img { max-width: 100%; max-height: 100vh; }
"""

def second_reading(doc, raw_words, work, sample=8, log=print, detail=None, differ=None):
    """Read pages a second way (OCR of the page picture) and compare with the PDF's own text.

    A text layer can be wrong while looking fine: missing spaces, wrong letters from a broken font. The picture of
    the page does not have those faults, so a low match on a page means the text layer there should not be trusted.
    sample is how many pages to read, spread through the book, or "all". detail, if given, is filled with {page index: match}.
    Returns a check, or None when there is nothing to compare.
    """
    if not ocr.have_tesseract(): return ("warn", "second reading: not run, because Tesseract is not installed. Words in the PDF's text were not checked against the page pictures")
    fold = lambda t: re.sub(r"[\W_]", "", t.lower())
    cand = [i for i in sorted(raw_words) if len(raw_words[i]) >= 120]
    if not cand: return None
    whole = sample == "all" or int(sample) >= len(cand)
    idx = cand if whole else sorted({cand[int(k * (len(cand) - 1) / max(1, int(sample) - 1))] for k in range(int(sample))})
    todo = [i for i in idx if not os.path.exists(os.path.join(work, f"verify-{i:04d}.tsv"))]
    pngs = {}
    for i in todo:                                             # pictures are made here, one at a time; the reading runs several at once
        pngs[i] = os.path.join(work, f"verify-{i:04d}.png"); doc[i].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).save(pngs[i])
    def read(i):
        ocr._run([ocr.tesseract_cmd(), pngs[i], os.path.join(work, f"verify-{i:04d}"), "--psm", "3", "--dpi", "200", "-l", "eng", "-c", "tessedit_create_tsv=1"])
        try: os.remove(pngs[i])
        except OSError: pass
    if todo:
        import concurrent.futures
        if len(todo) > 16: log(f"{now()} second reading: {len(todo)} pages to read from their pictures")
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(8, (os.cpu_count() or 2) // 2))) as pool: list(pool.map(read, todo))
    rates = []
    for i in idx:
        tsv = os.path.join(work, f"verify-{i:04d}.tsv")
        if not os.path.exists(tsv): continue
        seen = collections.Counter(fold(w["t"]) for l in ocr.read_tsv(tsv, i) for w in l["words"] if len(fold(w["t"])) >= 3)
        ours = collections.Counter(x for x in (fold(t) for t in raw_words[i]) if len(x) >= 3)
        if sum(seen.values()) < 60: continue
        # hyphenated line ends and ligatures differ between the two readings, so compare letters as well as whole words
        match = sum((seen & ours).values()) / max(1, max(sum(seen.values()), sum(ours.values())))
        rates.append((match, i))
        if differ is not None and match < 0.85:               # for the review report: the words each reading has that the other lacks
            differ[i] = ([w for w, _ in (ours - seen).most_common(25)], [w for w, _ in (seen - ours).most_common(25)])
    if not rates: return None
    if detail is not None: detail.update({i: round(r, 3) for r, i in rates})
    mean = sum(r for r, i in rates) / len(rates); low = sorted((r, i) for r, i in rates if r < 0.85)
    lvl = "ok" if mean >= 0.9 and not low else ("fail" if mean < 0.75 else "warn")
    msg = f"second reading: on {'all ' if whole else ''}{len(rates)} {'' if whole else 'sample '}pages, {mean * 100:.0f}% of words agree between the PDF's text and a fresh reading of the page picture"
    if low: msg += f". {len(low)} pages under 85%, lowest: " + ", ".join(f"{i + 1} ({r * 100:.0f}%)" for r, i in low[:8])
    return (lvl, msg)

def convert(pdf, out, work, title=None, author=None, lang="eng", corrections=None, force_ocr=False, log=print, verify=True, verify_pages=8, pictures=None):
    os.makedirs(work, exist_ok=True)
    pymupdf.TOOLS.mupdf_display_errors(False)
    try: doc = pymupdf.open(pdf)
    except Exception as e: raise SystemExit(f"This file could not be opened as a PDF: {e}")
    if doc.needs_pass: raise SystemExit("This PDF is locked with a password. This tool does not remove protection. Open it with its password in a PDF reader and save an unlocked copy you are entitled to make, or use a file that is not locked.")
    n = len(doc); H = Hyphenator()
    if n == 0: raise SystemExit("This PDF has no pages.")
    report = collections.Counter(); pages = {}; flags = []; pngs = {}; reread = {}; differ = {}
    named_fonts = glyphnames.apply(doc)                      # before any page is read: Greek glyphs the PDF names but gives no character for
    use_text = has_text_layer(doc) and not force_ocr
    fixes = collections.defaultdict(dict)
    if corrections and os.path.exists(corrections):
        for r in csv.DictReader(open(corrections, encoding="utf8")):
            fixes[r["page"].strip()][r["find"]] = r["replace"]
    log(f"{now()} {n} pages, source: {'text layer' if use_text else 'OCR'}")
    if use_text:
        if named_fonts: report["_glyph_names"] = named_fonts
        for i in range(n):
            try: pages[i] = (text_layer_lines(doc[i], i, report), (doc[i].rect.width, doc[i].rect.height))
            except Exception as e:                           # one damaged page must not stop the whole book
                pages[i] = ([], (doc[i].rect.width, doc[i].rect.height)); report["pages_that_could_not_be_read"] += 1
        report.pop("_glyph_names", None)
        voter = None
    else:
        if not ocr.have_tesseract(): raise SystemExit("This PDF has no text layer and Tesseract is not installed. Install Tesseract, then run again.")
        legacy = ocr.legacy_dir()
        if not legacy: log(f"{now()} NOTE: no legacy Tesseract model found, so only one OCR engine will read the pages. Errors the second engine would have caught will not be flagged.")
        A = {}; B = {}; dims = {}
        for i in range(n):
            png = os.path.join(work, f"page-{i:04d}.png"); base = os.path.join(work, f"page-{i:04d}")
            if not os.path.exists(png): info = ocr.render(doc, i, png)
            from PIL import Image
            with Image.open(png) as im: dims[i] = im.size
            ocr.recognise(png, base, lang, legacy); pngs[i] = png
            A[i] = ocr.read_tsv(base + ".tsv", i); B[i] = ocr.read_hocr(base + ".legacy.hocr", i) if legacy else []
            if (i + 1) % 20 == 0: log(f"{now()} read {i + 1}/{n} pages")
        voter = vote.Voter(H.in_en)
        for i in range(n): voter.learn(A[i], B[i])
        for i in range(n):
            words = sum(len(l["words"]) for l in A[i]); conf = statistics.mean([w["c"] for l in A[i] for w in l["words"]] or [0])
            if words < 15 or conf < 55:            # a picture, a cover, or a blank page
                pages[i] = ([], dims[i]); report["picture_or_blank_pages"] += 1
                if words >= 3: report["pages_too_poor_to_read"] += 1
                continue
            lines = voter.page(i, A[i], B[i])
            for l in lines: ocr.mark_italics(l, pngs[i])
            pages[i] = (lines, dims[i])
        flags = voter.flags
    # corrections typed by a person after reading the review report
    for i, (lines, dim) in pages.items():
        for l in lines:
            for w in l["words"]:
                for scope in (str(i + 1), "*"):
                    if w["t"] in fixes[scope]: w["t"] = fixes[scope][w["t"]]; report["corrections_applied"] += 1
            l["words"] = [w for w in l["words"] if w["t"] != ""]
        pages[i] = ([l for l in lines if l["words"]], dim)
    from . import structure
    guessed = structure.guess_title(pages); title_page = guessed[2]
    if title or (doc.metadata.get("title") or "").strip(): guessed = (None, None, None)
    words_in = [w["t"] for i in sorted(pages) for l in pages[i][0] for w in l["words"]]
    raw_words = {i: [w["t"] for l in pages[i][0] for w in l["words"]] for i in pages}
    labels = strip_furniture(pages)
    kept = [w["t"] for i in sorted(pages) for l in pages[i][0] for w in l["words"]]
    for i in sorted(pages):
        for l in pages[i][0]: H.feed(" ".join(w["t"] for w in l["words"]))
    hs_ = [l["h"] for lines, dim in pages.values() for l in lines for _ in l["words"]]
    body_h = statistics.median(hs_) if hs_ else 10
    fold_ = lambda t: re.sub(r"[\W_]", "", t.lower())
    lifted = []                                               # lines taken out of the text as captions and tables: the self-check still looks for them
    extras = collections.defaultdict(list); images = {}; pics = []; risk = collections.defaultdict(list); checks = []
    extent = {i: (min(l["x0"] for l in ls), max(l["x1"] for l in ls)) for i, (ls, d) in pages.items() if ls}      # where the text of each page starts and ends, before tables are lifted out
    if True:                                                  # pictures and tables, in text PDFs and on scanned pages
        lone_captions = []; unsure_pages = []; table_pages = []; headless = []; cut_short = []; fig_nums = set(); open_table = None
        def note_numbers(ls):                                  # the numbers the book gives its own figures: "Fig. 7" -> 7
            for l in ls:
                m = layout.CAPTION.match(layout.text(l))
                if m and m.group(1).lower().startswith("fig") and m.group(2).isdigit(): fig_nums.add(int(m.group(2)))
        use = layout.picture_counts(doc) if use_text else {}; skip = contents_pages(pages, body_h)
        said = layout.read_descriptions(pictures or os.path.join(work, "pictures.csv"))
        def as_runs(ls):
            r = []
            for l in ls: H.append(r, line_runs(l))
            return r
        for i in sorted(pages):
            lines, dim = pages[i]; gone = set(); whole = []
            if use_text: found = [] if (i == 0 and not lines) else layout.find_pictures(doc[i], lines, use)       # a first page with no text is the cover
            else:                                              # a scanned page: a picture is ink where the reading found no words
                found = layout.find_pictures_scan(pngs[i], lines) if (lines and i in pngs) else []
                whole = layout.figure_regions_scan(pngs[i], lines, body_h) if (lines and i in pngs) else []      # whole figures, found from their captions
                if whole:
                    within = lambda x, y: any(r["x0"] <= x <= r["x1"] and r["y0"] <= y <= r["y1"] for r in whole)
                    found = [r for r in found if not within((r["x0"] + r["x1"]) / 2, (r["y0"] + r["y1"]) / 2)]      # pieces of the same figure
                    for r in whole: r["cap"] = lines[r["cap"]]
                    for l in lines:                            # the labels inside a figure are part of the picture, not text
                        inner = [w for w in l["words"] if within(w["x"] + w["w"] / 2, w["y"] + w["h"] / 2)]
                        if inner: report["words_kept_inside_whole_figures"] += len(inner); l["words"] = [w for w in l["words"] if w not in inner]
                    report["whole_figures_found_from_captions"] += len(whole); report.setdefault("_whole_figure_pages", []).append(i)
                if found:                                      # stray "words" read inside a picture are not text
                    inside = lambda w: w.get("c", 100) < 60 and any(r["x0"] <= w["x"] + w["w"] / 2 <= r["x1"] and r["y0"] <= w["y"] + w["h"] / 2 <= r["y1"] for r in found)      # only what was read without confidence: sure words stay in the text
                    for l in lines:
                        junk = [w for w in l["words"] if inside(w)]
                        if junk: report["words_dropped_inside_pictures"] += len(junk); l["words"] = [w for w in l["words"] if not inside(w)]
                if found or whole:
                    lines = [l for l in lines if l["words"]]
                    for l in lines: l["x0"] = l["words"][0]["x"]; l["x1"] = l["words"][-1]["x"] + l["words"][-1]["w"]
                    pages[i] = (lines, dim)
            if found or whole:
                caps, lone = layout.match_captions(lines, found, body_h) if found else ({}, [])
                for r in whole:                                # a whole figure has its caption already: the label it was found from, and the lines that go with it
                    k = next((j for j, o in enumerate(lines) if o is r["cap"]), None)
                    idx = layout.label_caption_lines(lines, k, body_h) if k is not None else []
                    caps = {n: v for n, v in caps.items() if not set(v) & set(idx)}; lone = [j for j in lone if j not in idx]
                    r["idx"] = idx
                n0 = len(found); found = found + whole
                for n_, r in enumerate(whole): caps[n0 + n_] = r["idx"]
                for n_, r in enumerate(found):
                    try: data, pw, ph = layout.render(doc[i], r) if use_text else layout.crop(pngs[i], r)
                    except Exception: report["pictures_that_could_not_be_drawn"] += 1; continue
                    b = Block("figure"); b.page = i; b.img = (f"p{i + 1:04d}-{n_ + 1}.jpg", pw, ph); b.caption = as_runs([lines[k] for k in caps.get(n_, [])]); b.alt = said.get(b.img[0], "")
                    images[b.img[0]] = data; extras[i].append((r["y0"], b)); gone.update(caps.get(n_, [])); pics.append(b)
                if lone: lone_captions.append(i)
                note_numbers([lines[k] for k in list(lone) + [c[0] for c in caps.values()]])
            elif lines:
                lone = layout.match_captions(lines, [], body_h)[1]
                if lone: lone_captions.append(i); note_numbers([lines[k] for k in lone])
            rest = [l for k, l in enumerate(lines) if k not in gone]
            tabs, unsure = layout.find_tables(doc[i] if use_text else None, rest, body_h, skip=i in skip)
            gone = set()
            for t in tabs:
                rows_ = [[line_runs(dict(words=c)) for c in row] for row in t["rows"]]
                opens = min(t["used"] + t["caption"]) == 0 and not found                 # nothing on the page above it
                if opens and open_table is not None and open_table[1] == i - 1 and open_table[0].cols == t["cols"] and not t["caption"]:
                    b = open_table[0]                          # the table at the foot of the page before goes on here: one table
                    if b.header and structure.fold("".join(structure.text_of(c) for c in rows_[0])) == structure.fold("".join(structure.text_of(c) for c in b.rows[0])): rows_ = rows_[1:]      # the header row printed again
                    b.rows += rows_; gone.update(t["used"]); report["tables_joined_over_a_page_break"] += 1
                    if t["partial"] and i not in cut_short: cut_short.append(i)
                else:
                    b = Block("table"); b.page = i; b.header = t["header"]; b.rows = rows_; b.cols = t["cols"]; b.caption = as_runs([rest[k] for k in t["caption"]])
                    extras[i].append((t["y"], b)); gone.update(t["used"]); gone.update(t["caption"]); report["tables"] += 1; table_pages.append(i)
                    if not t["header"]: headless.append(i)
                    if t["partial"]: cut_short.append(i)
                closes = max(t["used"] + t["caption"]) == len(rest) - 1
                open_table = (b, i) if closes else None
            if not tabs and lines: open_table = None
            if unsure:                                         # where the page is plainly two columns of text, these rows are part of the columns, as before
                left = [l for k, l in enumerate(rest) if k not in gone]; trial = {id(l) for l in split_columns(left, body_h)}
                in_runs = {id(rest[k]) for run in unsure for k in run}
                if sum(1 for l in left if id(l) not in trial and id(l) not in in_runs) >= 3:      # the columns go on beyond these rows
                    def prose(run):                            # both halves of nearly every row are a line of text: not a term and its meaning, not an entry and its reference number
                        halves = [layout.cells_of(rest[k], 1.2 * body_h) for k in run]
                        if any(sum(1 for c in halves if len(c) == 2 and any(ch.isdigit() for w in c[m] for ch in w["t"])) >= 0.6 * len(halves) for m in (0, 1)): return False
                        return sum(1 for c in halves if len(c) == 2 and min(len(c[0]), len(c[1])) >= 3) >= 0.75 * len(halves)
                    unsure = [run for run in unsure if all(id(rest[k]) in trial for k in run) or not prose(run)]
            if unsure: unsure_pages.append(i); report["pages_with_text_in_columns_left_as_text"] += 1
            for run in unsure:                                 # read these across, row by row: if it is a table, reading down the columns would pull every row apart
                for k in run: rest[k]["rowwise"] = True
            kept_ = {id(o) for k, o in enumerate(rest) if k not in gone}      # a table row is looked for cell by cell: a cell that ran on to a second line was joined up
            lifted += [(i, fold_("".join(w["t"] for w in c))) for l in lines if id(l) not in kept_ for c in layout.cells_of(l, 1.2 * body_h)]
            pages[i] = ([l for k, l in enumerate(rest) if k not in gone], dim)
        n_of = lambda n_, one, many=None: f"{n_} {one if n_ == 1 else (many or one + 's')}"
        show = lambda ps: ", ".join(str(q + 1) for q in ps[:12]) + (f" and {len(ps) - 12} more" if len(ps) > 12 else "")
        if table_pages: checks.append(("ok", f"tables: {n_of(len(table_pages), 'table')} written as real tables, on PDF pages {show(sorted(set(table_pages)))}"))
        if headless: checks.append(("warn", f"tables: {n_of(len(headless), 'table has', 'tables have')} no header row that could be recognised, on PDF pages {show(sorted(set(headless)))}. A screen reader cannot name the columns"))
        if unsure_pages: checks.append(("warn", f"tables: text set out in columns on {n_of(len(unsure_pages), 'page')} may be a table. It was kept as running text in reading order. Compare PDF pages {show(unsure_pages)}"))
        if cut_short: checks.append(("warn", f"tables: {n_of(len(cut_short), 'table')} may be cut short: rows next to {'it' if len(cut_short) == 1 else 'them'} did not fit the columns and were left as text. PDF pages {show(sorted(set(cut_short)))}"))
        for q in unsure_pages: risk[q].append("text in columns that may be a table")
        for q in sorted(set(cut_short)): risk[q].append("table that may be cut short")
        for q in headless: risk[q].append("table with no header row")
        if pics:
            os.makedirs(os.path.join(work, "pictures"), exist_ok=True)
            for b in pics: open(os.path.join(work, "pictures", b.img[0]), "wb").write(images[b.img[0]])
            lab_of = lambda q: labels.get(q, "")
            layout.write_descriptions(os.path.join(work, "pictures.csv"), [(b.img[0], b.page + 1, lab_of(b.page), structure.text_of(b.caption)[:80], b.alt) for b in pics])
            bare = [b for b in pics if not b.alt]; capt = sum(1 for b in pics if b.caption)
            report["pictures"] = len(pics); report["pictures_with_captions"] = capt; report["pictures_without_description"] = len(bare)
            msg = f"pictures: {n_of(len(pics), 'picture')} placed, {capt} with a caption"
            if bare:
                checks.append(("warn", msg + f". {n_of(len(bare), 'has', 'have')} no description, so a blind reader gets nothing from them. Write one for each in the description column of {os.path.join(work, 'pictures.csv')} (the pictures are in the pictures folder beside it) and run again"))
                for b in bare: risk[b.page].append("picture with no description")
            else: checks.append(("ok", msg + ", all with a description written by a person"))
        if lone_captions:
            checks.append(("warn", f"pictures: captions with no picture that could be found on {n_of(len(lone_captions), 'page')} (a drawing made of lines, or a picture this tool cannot see). PDF pages {show(lone_captions)}"))
            for q in lone_captions: risk[q].append("caption with no picture")
        gaps_ = [k for k in range(1, max(fig_nums) + 1) if k not in fig_nums] if len(fig_nums) >= 3 else []
        if gaps_: checks.append(("warn", f"pictures: the book numbers its figures up to {max(fig_nums)}, but no caption was found for figure {', '.join(str(k) for k in gaps_[:12])}{' and more' if len(gaps_) > 12 else ''}. A picture or its caption may be missing from the EPUB"))
        elif len(fig_nums) >= 3: checks.append(("ok", f"pictures: figures 1 to {max(fig_nums)} each have their caption"))
        for i in (sorted(pages) if use_text else []):
            out_, seg = [], []
            for l in pages[i][0] + [None]:                     # columns are looked for in the stretches between rows that are kept whole
                if l is None or l.get("rowwise"):
                    out_ += split_columns(seg, body_h, report); seg = []
                    if l is not None: out_.append(l)
                else: seg.append(l)
            pages[i] = (out_, pages[i][1])
    front = structure.front_matter(pages, title_page)
    touched = {i for i, _ in lifted}                          # only pages that lost lines to a table or a caption need their old margins
    chapters, bh = build_blocks(pages, labels, H, report, extras, front, {i: e for i, e in extent.items() if i in touched})
    entry_pages = report.pop("_entry_pages", []); turnover_pages = report.pop("_turnover_pages", []); far_in_pages = sorted(set(report.pop("_far_in_pages", []))); whole_fig_pages = sorted(set(report.pop("_whole_figure_pages", [])))
    algo_pages = sorted(set(report.pop("_algo_pages", []))); refused_pages = sorted(set(report.pop("_refused_pages", [])))
    checks += structure.link_notes(chapters, report) + structure.check_contents(chapters)
    if use_text and verify:
        c2 = second_reading(doc, raw_words, work, sample=verify_pages, log=log, detail=reread, differ=differ)
        if c2: checks.append(c2)
    if report["pages_that_could_not_be_read"]: checks.append(("warn", f"pages: {report['pages_that_could_not_be_read']} pages could not be read and are missing from the EPUB"))
    unmapped = report.pop("_unmapped_pages", {}); bad_pages = sorted(unmapped); mapped_pages = report.pop("_mapped_pages", set())
    if report["characters_given_real_letters"]:
        checks.append(("ok", f"fonts: {report['characters_given_real_letters']} old-style digits and small capitals on {len(mapped_pages)} pages were given their real letters, from the published table for expert fonts"))
    named_pages = report.pop("_named_pages", set())
    if report["characters_read_from_glyph_names"]:
        checks.append(("ok", f"fonts: {report['characters_read_from_glyph_names']} Greek letters and breathings on {len(named_pages)} pages were read from the names the font gives its glyphs, where the PDF gives them no character"))
    for q in bad_pages: risk[q].append(f"{unmapped[q]} characters with no meaning")
    for q, r_ in reread.items():
        if r_ < 0.85: risk[q].append(f"second reading agrees on only {r_ * 100:.0f}% of words")
    if report["unmapped_characters"]:
        share = report["unmapped_characters"] / max(1, sum(len(w) for w in kept))
        checks.append(("fail" if share > 0.002 else "warn", f"characters: {report['unmapped_characters']} characters on {len(bad_pages)} pages have no real character in the PDF (special fonts). Control codes are shown as \ufffd. First pages: {', '.join(str(p + 1) for p in bad_pages[:10])}"))
    # ---------- write ----------
    ctx = dict(pages=[], seen=set(), file=""); docs = []; toc = []; cover = None; landmarks = []; fig_n = 0
    if not pages[0][0]:
        pm = doc[0].get_pixmap(dpi=110); images["cover.jpg"] = pm.tobytes("jpeg"); cover = ("cover.jpg", pm.width, pm.height)
    for c, ch in enumerate(chapters):
        fn = f"part{c + 1:03d}.xhtml"; ctx["file"] = fn; o = []; has_h1 = False
        for b in ch["blocks"]:
            if b.kind == "verse":
                o.append('<div class="verse">'); carry = ""
                for ln in b.lines:
                    if len(ln) == 1 and "pb" in ln[0][1]: carry = runs_html(ln, ctx); continue
                    o.append(f'<p class="vl">{carry}{runs_html(ln, ctx)}</p>'); carry = ""
                if carry: o.append(f'<p class="vl">{carry}</p>')
                o.append("</div>")
            elif b.kind == "algo":
                # a procedure in steps: one line for each step, set in by its depth (the distinct indents of the block, in order)
                deep = []
                for x, _ in b.lines:
                    if not any(abs(x - d) < 1 for d in deep): deep.append(x)
                deep.sort(); o.append('<div class="algorithm">')
                for x, runs in b.lines:
                    lv = min(min(range(len(deep)), key=lambda q: abs(deep[q] - x)), 4)
                    o.append(f'<p class="al{lv}">{runs_html(runs, ctx)}</p>')
                o.append("</div>")
            elif b.kind == "list":
                def list_html(lb):
                    o.append('<ol class="printed" role="list">' if lb.ordered else "<ul>")
                    for n_, it in enumerate(lb.items):
                        o.append(f"<li>{runs_html(it, ctx)}")
                        for inner in getattr(lb, "subs", {}).get(n_, []): list_html(inner)
                        o.append("</li>")
                    o.append("</ol>" if lb.ordered else "</ul>")
                list_html(b)
            elif b.kind == "table":
                o.append("<table>")
                if b.caption: o.append(f"<caption>{runs_html(b.caption, ctx)}</caption>")
                rows = list(b.rows); wide = max(len(r) for r in rows)
                if b.header: o.append("<thead><tr>" + "".join(f'<th scope="col">{runs_html(c, ctx)}</th>' for c in rows.pop(0)) + "</tr></thead>")
                cell = lambda r, c: f'<td colspan="{wide}">{runs_html(c, ctx)}</td>' if len(r) == 1 and wide > 1 else f"<td>{runs_html(c, ctx)}</td>"
                o.append("<tbody>"); o += ["<tr>" + "".join(cell(r, c) for c in r) + "</tr>" for r in rows]; o.append("</tbody></table>")
            elif b.kind == "figure":
                fig_n += 1; name, pw, ph = b.img
                alt = b.alt or ("Picture with no description yet. Its caption follows." if b.caption else "Picture with no description yet.")
                o.append(f'<figure id="fig-{fig_n}"><img src="../images/{name}" alt="{html.escape(alt, quote=True)}" width="{pw}" height="{ph}"/>' + (f"<figcaption>{runs_html(b.caption, ctx)}</figcaption>" if b.caption else "") + "</figure>")
            elif b.kind in ("h1", "h2"):
                tag = b.kind if has_h1 or b.kind == "h1" else "h2"
                ident = f' id="h-{c + 1}"' if b.kind == "h1" and not has_h1 else ""; has_h1 = has_h1 or b.kind == "h1"
                o.append(f"<{tag}{ident}>{runs_html(b.runs, ctx)}</{tag}>")
            else:
                s = runs_html(b.runs, ctx); pid = ""
                if getattr(b, "note", None):
                    nid, back = b.note; pid = f' id="{nid}"'
                    s = re.sub(r"^((?:<span[^>]*></span>)?)(\d{1,3})(\.?)", lambda m: f'{m.group(1)}<a href="{back}" role="doc-backlink" aria-label="Note {m.group(2)}, back to text">{m.group(2)}</a>{m.group(3)}' if back else m.group(0), s, count=1)
                if s.strip(): o.append(f'<p{pid}{" class=" + chr(34) + b.cls + chr(34) if b.cls else ""}>{s}</p>')
        if not has_h1: o.insert(0, f'<h1 id="h-{c + 1}" class="vh">{esc(ch["title"])}</h1>')
        if ch["notes"]:
            o.append(f'<section class="pagenotes" aria-label="Notes printed at the foot of the pages"><h2>Notes</h2>')
            for lab, fb in ch["notes"]:
                s = runs_html(fb.runs, ctx); pid = ""
                if getattr(fb, "note", None):
                    nid, back = fb.note; pid = f' id="{nid}"'
                    s = re.sub(r"^(?:<sup>)?(\d{1,3})(?:</sup>)?(\.?)", lambda m: (f'<a href="{back}" role="doc-backlink" aria-label="Note {m.group(1)}, back to text">{m.group(1)}</a>' if back else m.group(1)) + m.group(2), s, count=1)
                    o.append(f"<p{pid}>{s}</p>")
                else: o.append(f"<p>[page {esc(lab.strip('[]'))}] {s}</p>")
            o.append("</section>")
        body = "\n".join(o)
        kind = structure.part_kind(ch); ch["kind"] = kind
        attrs = f'epub:type="{kind[0]}"' + (f' role="{kind[1]}"' if kind[1] else "")
        if kind[2] and not any(lm[0] == kind[0] for lm in landmarks): landmarks.append((kind[0], fn, kind[2]))
        docs.append((fn, ch["title"], XHEAD.format(title=esc(ch["title"]), css="../style.css", lang="en") + f'<body>\n<section {attrs} aria-labelledby="h-{c + 1}">\n{body}\n</section>\n</body></html>\n'))
        toc.append((1, ch["title"][:80], fn))
    kinds = [ch["kind"][0] for ch in chapters]
    lead = [c for c, k in enumerate(kinds) if k in ("titlepage", "copyright-page", "dedication") or structure.fold(chapters[c]["title"]) in ("contents", "tableofcontents")]
    start = min(max(lead) + 1, len(docs) - 1) if lead and max(lead) < min(12, len(docs)) else 0      # where the reading starts: after the title, copyright and contents pages
    if landmarks: checks.append(("ok", "front and back matter: marked for navigation: " + ", ".join(lm[2].lower() for lm in landmarks)))
    meta_t = title or (doc.metadata.get("title") or "").strip() or guessed[0] or os.path.splitext(os.path.basename(pdf))[0]
    if not author and not (doc.metadata.get("author") or "").strip() and guessed[1]: author = guessed[1]
    if guessed[0] and not title: checks.append(("ok", f"title: read from the title page (PDF page {guessed[2] + 1}) as '{guessed[0]}'" + (f", author '{guessed[1]}'" if guessed[1] else ", no author found") + ". Use --title and --author if that is wrong"))
    elif not title and not (doc.metadata.get("title") or "").strip(): checks.append(("warn", "title: no title could be read from the PDF, so the file name was used. Set it with --title and --author"))
    meta = dict(title=meta_t, lang="en", authors=[(author or doc.metadata.get("author") or "Unknown", author or doc.metadata.get("author") or "Unknown", "aut")], publisher="Unknown",
                date=datetime.date.today().isoformat(), id="urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "pdf2epub:" + meta_t)), source="urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "pdf2epub-src:" + meta_t)),
                cover_alt="Front cover of the book.", landmarks=landmarks)
    bare = report["pictures_without_description"]
    if bare: meta["no_alt_text"] = True                       # do not claim alternative text the book does not have
    summary = ("Converted automatically from a PDF" + ("" if use_text else " by optical character recognition") + ". Headings, a table of contents, print page numbers and marked italics are provided. Recognition errors may remain."
               + (f" {bare} of {report['pictures']} pictures have no text description." if bare else (" Pictures have text descriptions." if report["pictures"] else "")))
    write_epub(out, meta, CSS + ".vh { position: absolute; left: -999em; }\n", docs, images, toc, ctx["pages"], cover, docs[start][0] if docs else "", summary)
    # ---------- self-checks ----------
    import zipfile
    z = zipfile.ZipFile(out); fold = lambda s: re.sub(r"[\W_]", "", s.lower())
    epub = "".join(fold(html.unescape(re.sub(r"<[^>]+>", "", z.read(f"OEBPS/text/{d[0]}").decode().split("<body>")[1]))) for d in docs)
    pos = 0; lost = 0; moved = 0; lost_on = collections.Counter()
    for i in sorted(pages):
        for l in pages[i][0]:
            s = fold("".join(w["t"] for w in l["words"]))
            if not s: continue
            k = epub.find(s, pos)
            if 0 <= k - pos <= 6000: pos = k + len(s)       # found where expected
            elif epub.find(s) < 0: lost += 1; lost_on[i] += 1      # not in the book at all
            elif len(s) > 12: moved += 1                    # present, but not where the page order says
    for i, s in lifted:
        if s and epub.find(s) < 0: lost += 1; lost_on[i] += 1
    for q, n_ in lost_on.items(): risk[q].append(f"{n_} lines missing from the EPUB")
    for f in flags:
        if f.get("prio", 9) <= 2: risk[f["page"]].append("word")
    for q in list(risk):                                      # many flagged words on one page become one reason
        n_ = risk[q].count("word")
        if n_: risk[q] = [x for x in risk[q] if x != "word"] + ([f"{n_} words the two readings could not settle"] if n_ >= 5 else [])
        if not risk[q]: del risk[q]
    nwords = len(kept); pr = collections.Counter(f["prio"] for f in flags)
    res = dict(when=now(), pdf=os.path.basename(pdf), source="text layer" if use_text else "OCR", pages=n, words=nwords, chapters=len(chapters), furniture_words_removed=len(words_in) - len(kept),
               page_labels_found=len([k for k in labels if k != "_inferred"]), lines_lost=lost, lines_out_of_order=moved, flags_high=pr[1], flags_check=pr[2], flags_info=pr[3], flags_per_1000_words=round((pr[1] + pr[2]) * 1000 / max(1, nwords), 1),
               second_engine=bool(voter and ocr.legacy_dir()), **report, rules=dict(voter.stats) if voter else {})
    res["pages_to_check"] = [dict(pdf_page=q + 1, printed_page=labels.get(q, ""), reasons=risk[q]) for q in sorted(risk)]
    res["second_reading_pages"] = [dict(pdf_page=q + 1, agree=r_) for q, r_ in sorted(reread.items())]
    res["checks"] = [list(c) for c in checks]
    json.dump(res, open(os.path.join(work, "report.json"), "w"), indent=1)
    if flags:
        from . import review
        review.write(flags, pngs, os.path.join(work, "review.html"), os.path.join(work, "corrections.csv"), res)
    broken = sum(1 for a, b in zip(kept, kept[1:]) if a.lower().strip("‘“(") in ("fi", "fl", "ff", "ffi", "ffl") or (re.fullmatch(r"[A-Za-z]*(fi|fl|ff|ft)", a) and not H.in_en(a) and H.in_en(a + b.strip(".,;:!?’”)"))))
    res["broken_ligature_words"] = broken
    json.dump(res, open(os.path.join(work, "report.json"), "w"), indent=1)
    if use_text:
        log(f"{now()} text layer: {report['phantom_spaces_removed']} false spaces removed, {broken} words still look broken at a ligature, {report['verse_lines']} verse lines, {report['line_numbers_found']} line numbers, {report['note_numbers_found']} note numbers raised, {report['headings_recapitalised']} headings given capitals, {report['footnote_pages']} pages with small-type notes moved to the end of their part")
    if report["spaces_restored_after_a_ligature"]: log(f"{now()} text layer: {report['spaces_restored_after_a_ligature']} spaces put back after a ligature, where the PDF stores no space but the next word stands apart")
    if report["characters_read_from_glyph_names"]: log(f"{now()} fonts: {report['characters_read_from_glyph_names']} Greek letters and breathings read from the font's own glyph names")
    if report["paragraphs_kept_whole_at_a_broken_word"]: log(f"{now()} paragraphs: {report['paragraphs_kept_whole_at_a_broken_word']} lines kept in the paragraph above, because that line stops inside a word at the right margin")
    if report["paragraphs_kept_whole_at_the_outer_margin"]: log(f"{now()} paragraphs: {report['paragraphs_kept_whole_at_the_outer_margin']} lines kept in the paragraph above, on pages with hanging indents, because both lines stand at the outer margin and the first runs on to the right margin")
    if whole_fig_pages: log(f"{now()} pictures: {report['whole_figures_found_from_captions']} whole figures found above a caption label on a line of its own, on scanned pages; {report['words_kept_inside_whole_figures']} words read inside them are left in the picture and not in the text. PDF pages {', '.join(str(q + 1) for q in whole_fig_pages)}")
    if algo_pages: log(f"{now()} procedures: {report['procedures_in_steps']} procedures set out in numbered steps ({report['procedure_lines']} lines) kept as steps, not verse or lists: a line that names it with an equals sign and an opening quote, then two steps or more set in under it. PDF pages {', '.join(str(q + 1) for q in algo_pages)}")
    if refused_pages: log(f"{now()} headings: lines that look like headings kept as text: {report['headings_refused_mathematics']} lines of mathematics or mostly not letters, {report['headings_refused_last_lines']} last lines of a paragraph, {report['headings_refused_under_a_label']} statements under a label such as THEOREM. PDF pages {', '.join(str(q + 1) for q in refused_pages[:40])}" + (" and more" if len(refused_pages) > 40 else ""))
    if far_in_pages: log(f"{now()} paragraphs: {report['paragraphs_kept_whole_at_a_line_set_far_in']} lines kept in the paragraph above: the line above fills the measure and does not end a sentence, and this line is set much further in and starts in lower case. PDF pages {', '.join(str(q + 1) for q in far_in_pages)}")
    if turnover_pages: log(f"{now()} verse: {report['verse_turnovers_joined_in_a_narrow_measure']} lines joined to the verse line above, in verse set narrower than the page: the line above fills its measure and does not end a sentence, and this line is set in and starts in lower case. PDF pages {', '.join(str(q + 1) for q in turnover_pages)}")
    if entry_pages: log(f"{now()} paragraphs: {len(entry_pages)} pages read as entries with hanging indents from their shape (most entries fit one line): each line at the margin opens an entry. PDF pages {', '.join(str(q + 1) for q in entry_pages)}")
    jar = epubcheck_jar()
    if jar:
        import subprocess, shutil
        r = subprocess.run([find_java() or "java", "-jar", jar, out], capture_output=True, text=True)
        line = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("Messages:")), "no summary line")
        checks.append(("ok" if r.returncode == 0 else "fail", f"EPUBCheck: {line.replace('Messages: ', '')}"))
    else: checks.append(("warn", "EPUBCheck was not run (needs Java and tools/epubcheck/epubcheck.jar), so the file is not validated"))
    res["checks"] = [list(c) for c in checks]; res["failed_checks"] = sum(1 for c in checks if c[0] == "fail"); res["warned_checks"] = sum(1 for c in checks if c[0] == "warn")
    json.dump(res, open(os.path.join(work, "report.json"), "w"), indent=1)
    for lvl, text in checks: log(f"{now()} {dict(ok='CHECK OK  ', warn='CHECK WARN', fail='CHECK FAIL')[lvl]} {text}")
    if res["pages_to_check"]:
        worst = sorted(res["pages_to_check"], key=lambda r: -len(r["reasons"]))[:8]
        where = f"each with its picture and reasons in {os.path.join(work, 'review.html')}, and listed in pages-to-check.csv" if use_text else f"listed with reasons in {os.path.join(work, 'pages-to-check.csv')}"
        log(f"{now()} pages to look at first ({len(res['pages_to_check'])} in all, {where}): " + "; ".join(f"{r['pdf_page']} ({', '.join(r['reasons'])})" for r in sorted(worst, key=lambda r: r["pdf_page"])))
        with open(os.path.join(work, "pages-to-check.csv"), "w", encoding="utf-8", newline="") as fh:
            w_ = csv.writer(fh); w_.writerow(["pdf_page", "printed_page", "reasons"]); w_.writerows([r["pdf_page"], r["printed_page"], "; ".join(r["reasons"])] for r in res["pages_to_check"])
    if use_text:                                              # the review report for a text PDF: checks, then the pages to look at
        from . import review
        try: review.write_pages(doc, res, differ, os.path.join(work, "review.html"))
        except Exception as e: log(f"{now()} the review report could not be written: {e}")
    log(f"{now()} wrote {out}: {len(chapters)} parts, {nwords} words, lines lost {lost}, review items {pr[1] + pr[2]} ({res['flags_per_1000_words']} per 1000 words)")
    return res
