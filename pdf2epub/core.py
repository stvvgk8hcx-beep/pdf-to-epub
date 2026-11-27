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
"""Shared PDF-text machinery: characters -> visual lines -> styled runs, de-hyphenation, EPUB packaging."""
import re, io, statistics, unicodedata, collections, zipfile, html, datetime
import pymupdf

LIG = {"ﬁ": "fi", "ﬀ": "ff", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}
WORD_RE = re.compile(r"[^\W\d_]+(?:[-’][^\W\d_]+)*")

def is_unmapped(c):
    """True for a character the PDF gives no real meaning for: a control code, a private-use code point, or a replacement mark.
    scan.py and auto.py both count with this, so the difficulty score and the conversion check agree."""
    o = ord(c)
    return (o < 32 or 0x7f <= o <= 0x9f or 0xE000 <= o <= 0xF8FF or o in (0xFFFD, 0xFFFE) or o >= 0xF0000) and not c.isspace()
def is_control(c):
    o = ord(c); return o < 32 or 0x7f <= o <= 0x9f or o == 0xFFFE

class Ch:
    __slots__ = ("c", "x0", "x1", "oy", "size", "font", "y0", "y1")
    def __init__(s, c, bbox, origin, size, font):
        s.c, s.x0, s.y0, s.x1, s.y1 = c, bbox[0], bbox[1], bbox[2], bbox[3]
        s.oy, s.size, s.font = origin[1], size, font

class Line:
    def __init__(s, chars):
        s.chars = list(chars); s.recalc()      # keep the PDF's own character order: never sort letters by position
    def recalc(s):
        vis = [c for c in s.chars if c.c.strip()]
        cnt = collections.Counter(round(c.size, 1) for c in vis)
        s.size = max(cnt.items(), key=lambda kv: (kv[1], kv[0]))[0]
        dom = [c for c in vis if abs(c.size - s.size) < 0.3]
        s.base = statistics.median(c.oy for c in dom)
        s.x0 = min(c.x0 for c in vis); s.x1 = max(c.x1 for c in vis)
        s.y0 = min(c.y0 for c in dom); s.y1 = max(c.y1 for c in dom)
        s.font = collections.Counter(c.font for c in dom).most_common(1)[0][0]
    @property
    def width(s): return s.x1 - s.x0


def insert_by_x(host, new):
    """Insert a run of characters into a line at its horizontal position, without reordering either part."""
    nv = [c for c in new if c.c.strip()]
    if not nv: return host + new
    x = min(c.x0 for c in nv)
    for i, c in enumerate(host):
        if c.c.strip() and c.x0 >= x: return host[:i] + new + host[i:]
    return host + new

def order_violations(raw_objs, lines):
    """Count source text objects whose letters are not in their original order in the built lines."""
    pos = {}
    for li, ln in enumerate(lines):
        for ci, c in enumerate(ln.chars): pos[id(c)] = (li, ci)
    bad = 0
    for chars in raw_objs:
        p = [pos[id(c)] for c in chars if c.c.strip() and id(c) in pos]
        if any(a[0] != b[0] or a[1] >= b[1] for a, b in zip(p, p[1:])): bad += 1
    return bad
ORDER_BAD = [0]

def page_lines(page, small_max=7.0):
    """Visual lines of a page: objects on one baseline are merged, detached super/subscripts re-attached."""
    raw = []
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            if abs(l.get("dir", (1, 0))[0] - 1) > 0.01: continue
            chars = [Ch(c["c"], c["bbox"], c["origin"], s["size"], s["font"]) for s in l["spans"] for c in s["chars"]]
            if any(c.c.strip() for c in chars): raw.append(Line(chars))
    raw_objs = [list(l.chars) for l in raw]
    raw.sort(key=lambda l: (l.base, l.x0))
    rows = []
    for l in raw:
        tgt = None
        for r in rows[-8:]:
            if abs(r.base - l.base) < 1.2 and abs(r.size - l.size) < 1.4 and not any(c.c.strip() and c.x0 < l.x1 - 1 and c.x1 > l.x0 + 1 for c in r.chars):
                tgt = r
        if tgt: tgt.chars = insert_by_x(tgt.chars, l.chars); tgt.recalc()
        else: rows.append(l)
    final = []
    for r in rows:
        if r.size <= small_max and r.width < 40:
            cand = [h for h in rows if h is not r and h.size > r.size + 0.9 and h.y0 - 2 <= r.base <= h.y1 + 3 and h.x0 - 3 <= r.x0 <= h.x1 + 15]
            if cand:
                h = min(cand, key=lambda h: abs(h.base - r.base))
                h.chars = insert_by_x(h.chars, r.chars)
                vis = [c for c in h.chars if c.c.strip()]
                h.x0 = min(c.x0 for c in vis); h.x1 = max(c.x1 for c in vis)
                continue
        final.append(r)
    final.sort(key=lambda l: (round(l.base), l.x0))
    ORDER_BAD[0] += order_violations(raw_objs, final)
    return final

def split_cells(chars, gap=12.0):
    cells, cur, prev = [], [], None
    for ch in chars:
        if not ch.c.strip():
            if cur: cur.append(ch)
            continue
        if prev is not None and ch.x0 - prev.x1 > gap: cells.append(cur); cur = []
        cur.append(ch); prev = ch
    if cur: cells.append(cur)
    out = []
    for c in cells:
        while c and not c[-1].c.strip(): c.pop()
        if c: out.append(c)
    return out

def tidy(runs):
    res = []
    for t, st in runs:
        t = t.replace(" ", " ")
        if not t: continue
        if not t.strip(): st = frozenset()
        st = frozenset(st)
        if res and res[-1][1] == st and not (st & {"img", "pb"}): res[-1][0] += t
        else: res.append([t, st])
    k = 1
    while k < len(res) - 1:
        if res[k][0].strip() == "" and res[k - 1][1] == res[k + 1][1] and res[k - 1][1] and not (res[k - 1][1] & {"fn", "pb", "sup", "sub", "img"}):
            res[k - 1][0] += res[k][0] + res[k + 1][0]; del res[k:k + 2]
        else: k += 1
    for r in res:
        if not (r[1] & {"img", "pb"}): r[0] = re.sub(r" {2,}", " ", r[0])
    for a, b in zip(res, res[1:]):
        if a[0].endswith(" ") and b[0].startswith(" "): b[0] = b[0].lstrip(" ")
    res = [r for r in res if r[0]]
    if res: res[0][0] = res[0][0].lstrip(" ")
    if res: res[-1][0] = res[-1][0].rstrip(" ")
    return [r for r in res if r[0]]

def rtext(runs): return "".join(t for t, st in runs if "pb" not in st and "img" not in st)

class Hyphenator:
    """Decides whether a hyphen at a line end is real, from the book's own vocabulary plus an English word list."""
    def __init__(s):
        s.freq_w, s.freq_h, s.freq_case = collections.Counter(), collections.Counter(), collections.Counter()
        s.log = collections.Counter(); s.prev_h = False
        try:
            from english_words import get_english_words_set
            s.EN = get_english_words_set(["web2", "gcide"], lower=True)
            s.ENC = get_english_words_set(["web2", "gcide"], lower=False)
        except Exception: s.EN = set(); s.ENC = set()
    def feed(s, txt):
        toks = WORD_RE.findall(txt); ends = txt.rstrip().endswith("-")
        for t in toks[1 if s.prev_h else 0: len(toks) - 1 if ends else len(toks)]:
            s.freq_case[t] += 1
            parts = t.split("-")
            if len(parts) == 1: s.freq_w[t.lower()] += 1
            else:
                for a in range(len(parts)):
                    for b in range(a + 2, len(parts) + 1): s.freq_h["-".join(parts[a:b]).lower()] += 1
        s.prev_h = ends
    def in_en(s, w):
        w = w.lower()
        if w in s.EN: return True
        for suf in ("s", "es", "ed", "d", "ing", "ly", "er", "est", "ness", "ment"):
            if w.endswith(suf) and len(w) - len(suf) >= 3 and (w[:-len(suf)] in s.EN or w[:-len(suf)] + "e" in s.EN): return True
        if w.endswith(("ies", "ied")) and w[:-3] + "y" in s.EN: return True
        for suf in ("ed", "ing"):
            if w.endswith(suf) and len(w) > len(suf) + 3 and w[-len(suf) - 1] == w[-len(suf) - 2] and w[:-len(suf) - 1] in s.EN: return True
        return False
    def keep(s, a_tok, b_tok):
        a_last, b_first = a_tok.split("-")[-1], b_tok.split("-")[0]
        b_first = re.sub(r"’s?$", "", b_first)
        joined, hy = (a_last + b_first).lower(), (a_last + "-" + b_first).lower()
        cj, ch = s.freq_w[joined], s.freq_h[hy]
        if cj or ch: keep, rule = ((ch > cj) if cj != ch else not s.in_en(joined)), 1
        elif "-" not in a_tok and s.in_en(joined): keep, rule = False, 2
        elif b_first[:1].isupper() or "-" in a_tok: keep, rule = True, 3
        elif b_first.lower() in ("hood", "women", "woman", "men", "man", "ship", "like", "less", "ness", "ward", "wards", "wise", "some", "plate"): keep, rule = False, 6
        elif len(a_last) >= 3 and len(b_first) >= 3 and (s.in_en(a_last) or s.freq_w[a_last.lower()]) and (s.in_en(b_first) or s.freq_w[b_first.lower()]): keep, rule = True, 4
        else: keep, rule = False, 5
        s.log[(rule, keep, a_tok, b_tok)] += 1
        return keep
    def append(s, par, runs):
        """Append a visual line to a paragraph's runs."""
        runs = [list(r) for r in runs]
        if not runs: return
        idx = None
        for k in range(len(par) - 1, -1, -1):
            if "pb" not in par[k][1]: idx = k; break
        if idx is None: par.extend(runs); return
        if "img" not in par[idx][1]: par[idx][0] = par[idx][0].rstrip(" ")
        last = par[idx][0]; whole = rtext(par); nxt = rtext(runs)
        m_a = re.search(r"([^\W\d_]+(?:[-’][^\W\d_]+)*)-$", whole); m_b = re.match(r"[^\W\d_]+(?:[-’][^\W\d_]+)*", nxt)
        sep = " "
        if m_a and m_b and last.endswith("-") and "img" not in par[idx][1]:
            if not s.keep(m_a.group(1), m_b.group(0)): par[idx][0] = last[:-1]
            sep = ""
        elif whole.endswith(("—", "–", "-", "/")) and not whole.endswith((" —", " –")): sep = ""
        elif re.search(r"https?://\S*$", whole) and whole.endswith(("/", ".", "-", "_")) : sep = ""
        if sep: par.insert(idx + 1, [sep, frozenset()])
        par.extend(runs)

def esc(t): return html.escape(t, quote=False)

XHEAD = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}">
<head><meta charset="utf-8"/><title>{title}</title><link rel="stylesheet" type="text/css" href="{css}"/></head>
"""

def write_epub(out, meta, css, docs, images, toc, pages, cover, start_file, summary):
    """docs: [(name, title, xhtml)], toc: [(level, title, href)], pages: [(label, href)], cover: (filename, w, h) or None."""
    lang = meta.get("lang", "en")
    def nav_html(prefix):
        o = ["<ol>"]; level = toc[0][0] if toc else 1; base = level; open_li = False
        for lv, title, href in toc:
            if lv > level: o.append("<ol>"); level = lv
            else:
                if open_li: o.append("</li>")
                while level > lv: o.append("</ol></li>"); level -= 1
            o.append(f'<li><a href="{prefix}{href}">{esc(title)}</a>'); open_li = True
        if open_li: o.append("</li>")
        while level > base: o.append("</ol></li>"); level -= 1
        o.append("</ol>"); return "\n".join(o)
    pl = "\n".join(f'<li><a href="text/{h}">{esc(l)}</a></li>' for l, h in pages)
    cov_li = '<li><a epub:type="cover" href="text/cover.xhtml">Cover</a></li>' if cover else ""
    extra_lm = "\n".join(f'<li><a epub:type="{t}" href="text/{h}">{esc(l)}</a></li>' for t, h, l in meta.get("landmarks", []))
    nav = XHEAD.format(title="Contents", css="style.css", lang=lang) + f"""<body>
<nav epub:type="toc" role="doc-toc" id="toc"><h1>Contents</h1>
{nav_html("text/")}
</nav>
<nav epub:type="page-list" role="doc-pagelist" id="page-list" hidden="hidden"><h2>Pages of the print edition</h2><ol>
{pl}
</ol></nav>
<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h2>Guide</h2><ol>
{cov_li}
<li><a epub:type="toc" href="nav.xhtml#toc">Contents</a></li>
<li><a epub:type="bodymatter" href="text/{start_file}">Start of text</a></li>
{extra_lm}
</ol></nav>
</body></html>
"""
    man = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
           '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>', '<item id="css" href="style.css" media-type="text/css"/>']
    spine = []
    if cover:
        man.append('<item id="cover" href="text/cover.xhtml" media-type="application/xhtml+xml"/>'); spine.append('<itemref idref="cover"/>')
    for fn in images:
        mt = "image/jpeg" if fn.endswith(".jpg") else "image/png"
        prop = ' properties="cover-image"' if cover and fn == cover[0] else ""
        man.append(f'<item id="img-{fn.replace(".", "-")}" href="images/{fn}" media-type="{mt}"{prop}/>')
    for name, title, d in docs:
        man.append(f'<item id="{name[:-6]}" href="text/{name}" media-type="application/xhtml+xml"/>'); spine.append(f'<itemref idref="{name[:-6]}"/>')
    spine.insert(2 if cover else 1, '<itemref idref="nav"/>')
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    creators = "\n".join(f'<dc:creator id="cr{i}">{esc(a)}</dc:creator>\n<meta refines="#cr{i}" property="role" scheme="marc:relators">{r}</meta>\n<meta refines="#cr{i}" property="file-as">{esc(fa)}</meta>' for i, (a, fa, r) in enumerate(meta["authors"]))
    ident = meta["id"]; src = meta["source"]
    subjects = "\n".join(f"<dc:subject>{esc(x)}</dc:subject>" for x in meta.get("subjects", []))
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="{lang}" prefix="ibooks: http://vocabulary.itunes.apple.com/rdf/ibooks/vocabulary-extensions-1.0/">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{ident}</dc:identifier>
<dc:title id="t1">{esc(meta["title"])}</dc:title>
<meta refines="#t1" property="file-as">{esc(meta.get("title_sort", meta["title"]))}</meta>
{creators}
{subjects}
<dc:type>Text</dc:type>
<dc:language>{lang}</dc:language>
<dc:publisher>{esc(meta["publisher"])}</dc:publisher>
<dc:date>{meta["date"]}</dc:date>
<dc:source>{src}</dc:source>
<meta property="dcterms:modified">{now}</meta>
<meta property="pageBreakSource">{src}</meta>
<meta property="ibooks:specified-fonts">true</meta>
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual,visual</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">tableOfContents</meta>
<meta property="schema:accessibilityFeature">readingOrder</meta>
{'' if meta.get("no_alt_text") else '<meta property="schema:accessibilityFeature">alternativeText</meta>'}
<meta property="schema:accessibilityFeature">pageBreakMarkers</meta>
<meta property="schema:accessibilityFeature">pageNavigation</meta>
<meta property="schema:accessibilityFeature">displayTransformability</meta>
<meta property="schema:accessibilityFeature">ARIA</meta>
<meta property="schema:accessibilityFeature">index</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">{esc(summary)}</meta>
{'<meta name="cover" content="img-' + cover[0].replace(".", "-") + '"/>' if cover else ""}
</metadata>
<manifest>
{chr(10).join(man)}
</manifest>
<spine toc="ncx">
{chr(10).join(spine)}
</spine>
</package>
"""
    o = []; n = 0; open_pt = 0; level = 0
    for lv, title, href in toc:
        while open_pt and level >= lv: o.append("</navPoint>"); open_pt -= 1; level -= 1
        n += 1; o.append(f'<navPoint id="np{n}" playOrder="{n}"><navLabel><text>{esc(title)}</text></navLabel><content src="text/{href}"/>'); open_pt += 1; level = lv
    o.extend(["</navPoint>"] * open_pt)
    ncx = f"""<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="{lang}">
<head><meta name="dtb:uid" content="{ident}"/><meta name="dtb:depth" content="3"/><meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>
<docTitle><text>{esc(meta["title"])}</text></docTitle>
<navMap>
{chr(10).join(o)}
</navMap>
</ncx>
"""
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        w = lambda name, data: z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
        w("META-INF/container.xml", '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>\n')
        w("OEBPS/content.opf", opf); w("OEBPS/nav.xhtml", nav); w("OEBPS/toc.ncx", ncx); w("OEBPS/style.css", css)
        if cover:
            w("OEBPS/text/cover.xhtml", XHEAD.format(title="Cover", css="../style.css", lang=lang) + f'<body><div class="cover" epub:type="cover"><img src="../images/{cover[0]}" alt="{html.escape(meta["cover_alt"], quote=True)}" width="{cover[1]}" height="{cover[2]}"/></div></body></html>\n')
        for name, title, d in docs: w("OEBPS/text/" + name, d)
        for fn, data in images.items(): z.writestr("OEBPS/images/" + fn, data, compress_type=zipfile.ZIP_STORED)
