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
"""Convert the OUP 'Literature of Ancient Sumer' PDF into a reflowable, accessible EPUB 3.

Profile for the 2004 Oxford University Press edition (ISBN 0-19-926311-6).
Run through the command line:  python -m pdf2epub convert sumer INPUT.pdf OUTPUT.epub
"""
import sys, re, io, json, zipfile, statistics, unicodedata, collections, datetime, html, os
import pymupdf
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langtag import tag_runs, LOG as LANGLOG
from typo import typo

# Descriptions of what each picture shows, written for this edition (the captions say what the objects are).
ALT = {
 "1": "Map of ancient southern Mesopotamia. The Tigris and Euphrates run south-east to the head of the Gulf, with the Diyala joining the Tigris in the north. The regions Akkad, in the north, and Sumer, in the south, are named.",
 "2": "Map of the Middle East centred on the Gulf, reaching from the eastern Mediterranean coast across Iran towards the Indus region.",
 "3": "Line drawing of a rounded, pear-shaped stone mace-head. A broad band around its middle is divided into vertical columns filled with cuneiform signs.",
 "4": "Line drawing of a broken plaque showing the upper body of a bearded god in profile, facing left, in a close-fitting cap. He holds up a mace with a double curved head, and a dagger is tucked at his chest.",
 "5": "Black-and-white photograph of the back of the same small clay tablet: mostly smooth and uninscribed, with a ruled line near the top edge and a worn, pitted surface.",
 "5-pre": "Two black-and-white photographs of a small rectangular clay tablet: its front face, covered with rows of cuneiform signs and chipped at the lower edge, and a narrow view of one side showing how thick it is.",
 "6": "Ink drawing of both faces of the tablet. The front carries about sixteen rows of cuneiform signs, with hatching where the surface is damaged; the back is blank apart from a few signs and two ruled lines at the top.",
 "7": "Line drawing of a plaque: a man in a round cap sits in profile on a folding stool, facing right, playing a tall upright harp that he holds against his body.",
 "8": "Line drawing of a rectangular stone plaque with a square notch cut out of its lower edge. A lion with a striped mane attacks a cow from behind, its jaws on her back, while a small calf stands beneath her.",
 "9": "Line drawing of a lion-headed eagle seen from the front. Its wings are spread wide and patterned like a grid of feathers, its body is scaled, its tail fanned, and a lion's paw stretches out on each side.",
 "10": "Line drawing of a square stone plaque, broken and pieced together, carved in three rows. Top: seated banqueters raise cups, with attendants and a lyre player. Middle: men lead cattle on either side of a short inscription. Bottom: mostly broken away, with faint traces of figures.",
 "11": "Line drawing of a headless seated statue in a long robe, hands clasped, with a tablet resting on its lap. Beside it is an enlarged drawing of the tablet: the ground plan of a walled enclosure with buttresses and gateways.",
 "12": "Line drawing of a plaque showing a nude winged goddess standing face-on. She wears a horned headdress and holds a rod-and-ring symbol in each raised hand. Her taloned feet rest on two lions lying back to back, and a large owl stands on either side.",
 "13": "Line drawing of a cylinder seal impression. A bearded god sits at the left; in front of him a goat rears up against a plant beneath a star, and two robed figures approach from the right with more goats.",
 "14": "Line drawing of a terracotta model of a bed seen from above, with its frame and woven webbing. On it a nude couple embrace face to face.",
 "15": "Line drawing of a cylinder seal impression. A goddess in a tiered robe and horned crown, with weapons rising from her shoulders, holds out a rod and ring to a king, who pours a libation into a tall vase holding a plant. A smaller goddess stands behind each of them, and a tall tree stands at the far left.",
 "16": "Line drawing of a cylinder seal impression. A deity sits in a boat whose prow rises into the upper body of a god holding a pole. A four-legged creature stands ahead of the boat and a crescent moon hangs above its stern.",
 "17": "Line drawing of a cylinder seal impression, symmetrical about its centre. On each side a kneeling nude hero with curled hair holds a flowing vase from which a water buffalo drinks. The buffaloes' great curved horns frame a panel of cuneiform. Beneath runs a band of mountains above wavy water.",
 "18": "Line drawing of a long, narrow frieze: five bull calves walk in single file.",
 "19": "Faint line drawing of a cracked band of relief. At each end sits a deity; in front of each a figure pours a libation into a vase holding a plant, so that the two halves mirror each other, with attendants in the centre.",
 "20": "Line drawing of a square stone plaque carved in three rows. Top: seated figures at each end raise cups while attendants stand between them. Middle: badly worn, with animals. Bottom: a boat with a high prow and stern carrying rowers, and fish in the water below.",
 "21": "Line drawing of a standing bearded man seen from the front. He wears a brimmed cap, a broad collar of many strands and a long fringed robe, and holds what appears to be an axe against his chest.",
 "22": "Line drawing of a rounded stone mace-head carved with lions: one head in profile at the top with a paw resting over the edge, and two more faces looking straight out below, their manes shown as hatched lines.",
 "23": "Line drawing of an angular fragment of a stela. A lion-headed eagle with outspread wings grips a lion in each talon, above what remains of the curved front of a chariot.",
 "24": "Line drawing of a round-topped plaque: a woman with her hair gathered in a bun sits in profile on a stool, facing left, holding an infant to her breast.",
 "25": "Line drawing of a plaque fragment: a man stands behind a woman as they have sex; she bends forward, drinking through a straw from a jar on the ground.",
 "26": "Line drawing of a round-topped plaque: a woman and a bearded man stand side by side with their arms around each other. She wears a necklace and a long dress; he wears a cap and a long robe.",
 "27": "Line drawing of a cylinder seal impression. On the right a god sits enthroned inside a rectangular frame with streams of water around him. A god with two faces stands before him, a nude bearded hero holds a gatepost on each side, and a worshipper stands at the far left.",
 "28": "Line drawing of a long decorated band, broken at the right, divided into panels by hatched borders: a water bird, fish among reeds, a walking animal and a boat.",
 "29": "Line drawing of a stela fragment showing a striding man from the waist down. From each hand hangs a string of fish.",
 "30": "Line drawing of a stela fragment with three figures in a row. A bearded god in a horned crown and flounced robe, with serpent heads rising from his shoulders, leads a shaven-headed man by the wrist; the man carries a palm frond and has a panel of cuneiform on his robe. A second bearded god with a staff stands at the right.",
 "31": "Line drawing of a round-topped plaque: a standing musician holding a percussion instrument faces a kneeling musician who holds up a large round drum.",
 "32": "Line drawing of a cylinder seal scene: a shaven-headed man in a long robe stands with hands clasped before a seated king in a brimmed cap and flounced robe, who holds out a small cup.",
 "33": "Line drawing of a plaque: a bearded man in a round cap sits on the back of a large animal with a tufted fleece, one hand raised and a stick in the other.",
 "34": "Line drawing of a plaque fragment: the head and shoulders of a woman in profile, facing left, with long wavy hair and a headband, carrying a long-handled forked tool over her shoulder.",
 "35": "Line drawing of a cylinder seal impression in two rows. Above: seated figures drink through long straws from a large jar on a stand, with an attendant. Below: seated banqueters raise cups, served by attendants, beside a stand piled with food.",
 "36": "Line drawing of a cylinder seal scene. A king in a cap and long robe pours a libation into a tall stand hung with clusters of fruit, facing a god in a horned crown who stretches out his hand. A goddess stands behind the king with both hands raised.",
 "37": "Line drawing of a fragmentary relief. A woman in a tall headdress with a rolled brim and a flounced robe stands in profile, facing left, one hand raised. Shaven-headed attendants, partly restored in outline, stand in front of and behind her.",
 "38": "Line drawing of a vessel fragment: a goddess shown face-on, with long curling locks and a horned crown topped with plants. Stalks sprout from her shoulders and she holds a cluster of fruit in one hand.",
 "39": "Line drawing of a worn plaque: a bearded man on the left seizes a squat, grimacing monster with a broad wrinkled face by the head and strikes at its throat.",
}
COVER_ALT = "Book cover. A golden image of a worn terracotta plaque showing a couple embracing, set on a dark blue background. Above it is the publisher's name, Oxford; below are the title and the names of the four translators."
SIGN_ALT = {"sign-33-2.png": "the cuneiform sign read am3, a tight cluster of wedges", "sign-33-1.png": "the cuneiform sign read am, a different cluster of wedges"}

SRC, OUT, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(WORK, exist_ok=True)
LOG = open(os.path.join(WORK, "convert.log"), "w")
def log(*a): print(*a, file=LOG)

L_MARGIN, R_MARGIN, CENTER = 37.0, 331.0, 184.0
SUMUR = {"s": "š", "S": "Š", "g": "ĝ", "G": "Ĝ", "h": "ḫ", "H": "Ḫ", "i": "ī", "e": "ē", "a": "ā",
         "[": "⌈", "]": "⌉"}
LIG = {"ﬁ": "fi", "ﬀ": "ff", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}
SUPDIG = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9"}
OVERLAY = {"ˇ": "̌", "¯": "̄", "´": "́", "`": "̀", "ˆ": "̂", "¨": "̈", "˘": "̆"}

def roman(n):
    out = ""
    for v, s in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v: out += s; n -= v
    return out
def page_label(idx): return roman(idx) if idx <= 64 else str(idx - 64)

# ---------------------------------------------------------------- characters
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
        cnt = collections.Counter()
        for c in vis: cnt[round(c.size, 1)] += 1
        s.size = max(cnt.items(), key=lambda kv: (kv[1], kv[0]))[0]
        dom = [c for c in vis if abs(c.size - s.size) < 0.3]
        s.base = statistics.median(c.oy for c in dom)
        s.x0 = min(c.x0 for c in vis); s.x1 = max(c.x1 for c in vis)
        s.y0 = min(c.y0 for c in dom); s.y1 = max(c.y1 for c in dom)
        fc = collections.Counter(c.font for c in dom)
        s.font = fc.most_common(1)[0][0]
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

def map_char(ch):
    """-> (text, styleset) for one PDF char."""
    c, f = ch.c, ch.font
    if f.startswith("INLINEIMG:"): return f[10:], {"img"}
    st = set()
    if "Ital" in f: st.add("i")
    if "emibold" in f.lower() or "0sfsem" in f: st.add("b")
    if "Sum" in f or f.endswith("OsFS"):      # the heading italic variant has a truncated font name
        c = SUMUR.get(c, c)
    if "Exp" in f:
        o = ord(c)
        if 0xF730 <= o <= 0xF739: c = chr(o - 0xF730 + 48)
        elif 0xF761 <= o <= 0xF77A: c = chr(o - 0xF761 + 65); st.add("sc")
        elif c in SUPDIG: c = SUPDIG[c]; st.add("fn")
    if f.endswith("SC") and not c.isdigit() and c not in "–-.,":
        c = c.upper(); st.add("sc")
    if c in LIG: c = LIG[c]
    if 0xE000 <= ord(c[0]) <= 0xF8FF:
        log("UNMAPPED PUA", hex(ord(c[0])), f); c = "�"
    return c, st

def runs_from_chars(chars, dom_size, base):
    """Build styled runs, restoring missing word spaces and overlaid accents."""
    out = []  # [text, frozenset]
    prev = None
    gaps = []
    vv = [c for c in chars]
    for a, b in zip(vv, vv[1:]):
        if a.c.strip() and b.c.strip() and b.c not in OVERLAY: gaps.append((b.x0 - a.x1) / max(a.size, b.size))
    med = statistics.median(gaps) if gaps else 0.0
    tracked = med > 0.05
    tight = (not tracked) and sum(1 for g in gaps if 0.06 <= g < 0.11) >= 4
    # this line's own word gap, measured across its real space characters
    sg = []
    for i, c in enumerate(vv):
        if c.c.strip(): continue
        a = next((d for d in reversed(vv[:i]) if d.c.strip()), None); b = next((d for d in vv[i + 1:] if d.c.strip()), None)
        if a is not None and b is not None: sg.append((b.x0 - a.x1) / max(a.size, b.size))
    learned = max(0.07, 0.6 * min(sg)) if len(sg) >= 3 else None
    for ch in chars:
        if ch.c in OVERLAY and prev is not None and ch.x0 < prev.x1 - 0.5 and out and out[-1][0] and out[-1][0][-1].strip():
            t = out[-1][0]
            out[-1][0] = t[:-1] + unicodedata.normalize("NFC", t[-1] + OVERLAY[ch.c])
            continue
        c, st = map_char(ch)
        if ch.c.strip() and ch.size < dom_size * 0.86 and "sc" not in st and "fn" not in st:
            if ch.oy < base - 1.4: st.add("sup")
            elif ch.oy > base + 0.7: st.add("sub")
        if prev is not None and ch.c.strip() and prev.c.strip():
            gap = (ch.x0 - prev.x1) / max(ch.size, prev.size)
            soft_ok = ch.c not in "°.,;:!?)’”]" and prev.c not in "(‘“[-–—" and ch.c not in OVERLAY and not (map_char(prev)[0].isdigit() and map_char(ch)[0].isdigit())
            if tracked: need = gap > 0.15 + med
            elif gap > 0.15: need = True
            elif learned is not None and gap >= learned and not (prev.font != ch.font and any("Sum" in f or f.endswith("OsFS") for f in (prev.font, ch.font))):
                need = soft_ok      # a word gap whose space character is missing
            elif gap >= 0.11: need = soft_ok
            elif gap >= 0.06: need = tight and soft_ok
            else: need = False
            if need or prev.font.startswith("INLINEIMG:") or ch.font.startswith("INLINEIMG:"):
                out.append([" ", frozenset()])
        st = frozenset(st)
        if not c.strip(): st = frozenset()
        if out and out[-1][1] == st and "img" not in st: out[-1][0] += c
        else: out.append([c, st])
        prev = ch
    return tidy(out)

def tidy(runs):
    """Merge runs, collapse whitespace, move edge spaces out of styled runs."""
    res = []
    for t, st in runs:
        t = t.replace(" ", " ")
        if not t: continue
        if not t.strip(): st = frozenset()
        if res and res[-1][1] == st and "img" not in st: res[-1][0] += t
        else: res.append([t, st])
    # a bare space between two runs of the same style belongs to that style
    k = 1
    while k < len(res) - 1:
        if res[k][0].strip() == "" and res[k - 1][1] == res[k + 1][1] and res[k - 1][1] and not (res[k - 1][1] & {"fn", "pb", "sup", "sub"}):
            res[k - 1][0] += res[k][0] + res[k + 1][0]; del res[k:k + 2]
        else: k += 1
    for r in res: r[0] = re.sub(r" {2,}", " ", r[0])
    # collapse spaces across run boundaries
    for a, b in zip(res, res[1:]):
        if a[0].endswith(" ") and b[0].startswith(" "): b[0] = b[0].lstrip(" ")
    res = [r for r in res if r[0]]
    if res: res[0][0] = res[0][0].lstrip(" ")
    if res: res[-1][0] = res[-1][0].rstrip(" ")
    return [r for r in res if r[0]]

def rtext(runs): return "".join(t for t, st in runs if "pb" not in st and "img" not in st)

# ---------------------------------------------------------------- page -> lines
def page_lines(page):
    raw = []
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            chars = [Ch(c["c"], c["bbox"], c["origin"], s["size"], s["font"]) for s in l["spans"] for c in s["chars"]]
            if any(c.c.strip() for c in chars): raw.append(chars)
    gar, other = [], []
    raw_objs = [list(c) for c in raw]
    for chars in raw:
        vis = [c for c in chars if c.c.strip()]
        if sum("Gar" in c.font for c in vis) >= len(vis) / 2: gar.append(Line(chars))
        else: other.append(Line(chars))
    # 1. merge objects sharing a baseline (table cells, contents lines)
    gar.sort(key=lambda l: (l.base, l.x0))
    rows = []
    for l in gar:
        tgt = None
        for r in rows[-6:]:
            lead_like = (r.size <= 8.6 and r.x1 < 66.5 and l.x0 >= 66) or (l.size <= 8.6 and l.x1 < 66.5 and r.x0 >= 66)
            if abs(r.base - l.base) < 1.2 and (abs(r.size - l.size) < 1.4 or lead_like) and not any(c.c.strip() and c.x0 < l.x1 - 1 and c.x1 > l.x0 + 1 for c in r.chars):
                tgt = r
        if tgt: tgt.chars = insert_by_x(tgt.chars, l.chars); tgt.recalc()
        else: rows.append(l)
    # 2. attach detached super/subscript fragments to their host line
    hosts = [r for r in rows]
    final = []
    for r in rows:
        if r.size <= 8.2 and r.width < 40:
            cand = [h for h in hosts if h is not r and h.size > r.size + 0.9 and h.y0 - 2 <= r.base <= h.y1 + 3
                    and h.x0 - 3 <= r.x0 <= h.x1 + 15]
            if cand:
                h = min(cand, key=lambda h: abs(h.base - r.base))
                keep = (h.size, h.base, h.y0, h.y1, h.font)
                h.chars = insert_by_x(h.chars, r.chars)
                vis = [c for c in h.chars if c.c.strip()]
                h.x0 = min(c.x0 for c in vis); h.x1 = max(c.x1 for c in vis)
                continue
        final.append(r)
    final.sort(key=lambda l: (round(l.base), l.x0))
    ORDER_BAD[0] += order_violations(raw_objs, final)
    return final, other

def split_cells(chars, gap=12.0):
    cells, cur, prev = [], [], None
    for ch in chars:
        if not ch.c.strip():
            if cur: cur.append(ch)
            continue
        if prev is not None and ch.x0 - prev.x1 > gap:
            cells.append(cur); cur = []
        cur.append(ch); prev = ch
    if cur: cells.append(cur)
    out = []
    for c in cells:
        while c and not c[-1].c.strip(): c.pop()
        if c: out.append(c)
    return out

LEAD_RE = re.compile(r"^(?:[A-Za-z]{0,2} ?\d[\d–\-, A-Za-z]*|[A-Z]{1,3}(?:–[A-Z]{1,3})?)$")
def split_lead(line):
    """Marginal line-number label (e.g. 1–5), set in 8pt figures, followed by the text."""
    vis = [c for c in line.chars if c.c.strip()]
    if not vis or vis[0].x0 > 63 or line.size < 8.7: return None, line.chars, False
    k = None
    for i, c in enumerate(line.chars):
        if not c.c.strip(): continue
        if c.size <= 8.6: continue
        if c.c in "0123456789–-," and c.x0 < 66 and any(d.size <= 8.6 for d in line.chars[i + 1:i + 3] if d.c.strip()): continue
        if c.c in "0123456789" and i > 0 and line.chars[i - 1].c.strip() and line.chars[i - 1].size <= 8.6 and c.x0 - line.chars[i - 1].x1 < 0.6: continue
        k = i; break
    if k is None or k == 0: return None, line.chars, False
    lead = line.chars[:k]
    lv = [c for c in lead if c.c.strip()]
    if not lv or sum(c.size <= 8.6 for c in lv) * 2 <= len(lv): return None, line.chars, False
    txt = re.sub(r"\s+", " ", "".join(map_char(c)[0] for c in lead)).strip()
    if not LEAD_RE.match(txt) or len(txt) > 44: return None, line.chars, False
    return txt, line.chars[k:], line.chars[k].x0 < 64

# ---------------------------------------------------------------- overprinted letters (found with a second engine)
def find_overprints(path):
    """MuPDF silently merges two identical letters printed on the same spot. Where one of them comes from a
    diacritic font (plain s under š), the merged letter must keep the diacritic. pdfminer sees both glyphs."""
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LTChar, LTContainer
    def walk(o):
        if isinstance(o, LTChar): yield o
        elif isinstance(o, LTContainer):
            for x in o: yield from walk(x)
    is_sum = lambda f: "Sum" in f or f.endswith("OsFS")
    rm = PDFResourceManager(); dev = PDFPageAggregator(rm, laparams=None); interp = PDFPageInterpreter(rm, dev)
    found = collections.defaultdict(list)
    with open(path, "rb") as fh:
        for idx, page in enumerate(PDFPage.get_pages(fh)):
            if page.rotate: continue
            interp.process_page(page); lt = dev.get_result(); H = lt.height
            cs = [c for c in walk(lt) if c.get_text().strip()]
            for a, b in zip(cs, cs[1:]):
                if a.get_text() == b.get_text() and abs(a.x0 - b.x0) < 1.5 and abs(a.y0 - b.y0) < 1.5 and is_sum(a.fontname) != is_sum(b.fontname):
                    sf = a.fontname if is_sum(a.fontname) else b.fontname
                    found[idx].append((b.x0, H - b.y1, a.get_text(), "Ital" in sf))
    return found
OVERPRINTS = find_overprints(SRC)
log("OVERPRINTED DIACRITIC LETTERS", {k: [(round(x, 1), c) for x, t, c, i in v] for k, v in OVERPRINTS.items()})

def fix_overprints(idx, lines):
    for (x, top, letter, ital) in OVERPRINTS.get(idx, []):
        hit = [c for ln in lines for c in ln.chars if c.c == letter and abs(c.x0 - x) < 1.2 and abs(c.y0 - top) < 7 and not ("Sum" in c.font or c.font.endswith("OsFS"))]
        if len(hit) == 1: hit[0].font = "AGar-ItalicOsFSumur" if ital else "AGarOSFSumur"
        else: log(f"OVERPRINT NOT APPLIED idx {idx} x {x:.1f}: {len(hit)} candidates")

# ---------------------------------------------------------------- pass 1: read everything
pymupdf.TOOLS.mupdf_display_errors(False)
doc = pymupdf.open(SRC)
NP = doc.page_count
PAGES = []
for i in range(NP):
    if doc[i].rotation: doc[i].remove_rotation()
    lines, other = page_lines(doc[i])
    fix_overprints(i, lines)
    PAGES.append((lines, other))

SKIP_PAGES = {0, 1, 2, 7, 8, 9}
for i, (lines, other) in enumerate(PAGES):
    if not lines and i != 0: SKIP_PAGES.add(i)

# corpus statistics for de-hyphenation and heading capitalisation
WORD_RE = re.compile(r"[^\W\d_]+(?:[-’][^\W\d_]+)*")
freq_w, freq_h, freq_case = collections.Counter(), collections.Counter(), collections.Counter()
prev_hyph = False
for i, (lines, other) in enumerate(PAGES):
    if i in SKIP_PAGES: continue
    for ln in lines:
        if ln.y0 < 45 or ln.size >= 11.7: continue
        txt = rtext(runs_from_chars(ln.chars, ln.size, ln.base))
        toks = WORD_RE.findall(txt)
        ends_h = txt.rstrip().endswith("-")
        use = toks[1 if prev_hyph else 0: len(toks) - 1 if ends_h else len(toks)]
        for t in use:
            freq_case[t] += 1
            parts = t.split("-")
            if len(parts) == 1: freq_w[t.lower()] += 1
            else:
                for p in parts: freq_w[p.lower()] += 0  # components are not counted as free words
                for a in range(len(parts)):
                    for b in range(a + 2, len(parts) + 1):
                        freq_h["-".join(parts[a:b]).lower()] += 1
        prev_hyph = ends_h
try:
    from english_words import get_english_words_set
    EN = get_english_words_set(["web2", "gcide"], lower=True)
except Exception as e:
    log("no english word list", e); EN = set()
def in_en(w):
    w = w.lower()
    if w in EN: return True
    for suf in ("s", "es", "ed", "d", "ing", "ly", "er", "est", "ness", "ment"):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and (w[:-len(suf)] in EN or w[:-len(suf)] + "e" in EN): return True
    if w.endswith("ies") and w[:-3] + "y" in EN: return True
    if w.endswith("ied") and w[:-3] + "y" in EN: return True
    if len(w) > 4 and w[-1] == w[-2] is False: return False
    for suf in ("ed", "ing"):
        if w.endswith(suf) and len(w) > len(suf) + 3 and w[-len(suf) - 1] == w[-len(suf) - 2] and w[:-len(suf) - 1] in EN: return True
    return False

HYLOG = collections.Counter()
def hyphen_decision(a_tok, b_tok):
    """True -> keep the hyphen; False -> join the two halves."""
    a_last, b_first = a_tok.split("-")[-1], b_tok.split("-")[0]
    joined, hy = (a_last + b_first).lower(), (a_last + "-" + b_first).lower()
    cj, ch = freq_w[joined], freq_h[hy]
    if cj or ch:
        if cj != ch: keep = ch > cj
        else: keep = not in_en(joined)
        rule = 1
    elif "-" not in a_tok and in_en(joined): keep, rule = False, 2
    elif b_first[:1].isupper() or "-" in a_tok or any(ord(c) > 127 for c in a_last + b_first): keep, rule = True, 3
    elif len(a_last) >= 3 and len(b_first) >= 3 and (in_en(a_last) or freq_w[a_last.lower()]) and (in_en(b_first) or freq_w[b_first.lower()]):
        keep, rule = True, 4
    else: keep, rule = False, 5
    HYLOG[(rule, keep, a_tok, b_tok)] += 1
    return keep

def append_line(par, runs):
    """Append a visual line to a paragraph's runs, resolving line-end hyphens."""
    runs = [list(r) for r in runs]
    if not runs: return
    idx = None
    for k in range(len(par) - 1, -1, -1):
        if "pb" not in par[k][1]: idx = k; break
    if idx is None:
        par.extend(runs); return
    last = par[idx][0].rstrip(" ")
    par[idx][0] = last
    whole = rtext(par)
    nxt = rtext(runs)
    m_a = re.search(r"([^\W\d_]+(?:[-’][^\W\d_]+)*)-$", whole)
    m_b = re.match(r"[^\W\d_]+(?:[-’][^\W\d_]+)*", nxt)
    sep = " "
    if m_a and m_b and last.endswith("-"):
        if hyphen_decision(m_a.group(1), m_b.group(0)): sep = ""
        else: par[idx][0] = last[:-1]; sep = ""
    elif whole.endswith(("—", "–", "-", "/")) and not whole.endswith((" —", " –")):
        sep = ""
    elif "<http" in whole and ">" not in whole[whole.rfind("<http"):]:
        sep = ""
    if sep: par.insert(idx + 1, [sep, frozenset()])
    par.extend(runs)

# proper-noun aware sentence case for headings set in capitals / small capitals
def smart_case(text, _re=WORD_RE):
    def fix(m):
        w = m.group(0); lw = w.lower()
        c1, c2 = lw.capitalize(), "-".join(p.capitalize() for p in lw.split("-"))
        cap, low, up = max(freq_case[c1], freq_case[c2]), freq_case[lw], freq_case[w.upper()]
        if 1 < len(w) <= 6 and up > 0 and up > low and up >= cap: return w.upper()
        if cap >= 2 and cap > 3 * low: return c1 if freq_case[c1] >= freq_case[c2] else c2
        return lw
    out = _re.sub(fix, text)
    m = re.search(r"[^\W\d_]", out)
    if m: out = out[:m.start()] + out[m.start()].upper() + out[m.start() + 1:]
    return re.sub(r"^([A-Ja-j])\. (\w)", lambda m: m.group(1).upper() + ". " + m.group(2).upper(), out)

# ---------------------------------------------------------------- figures
IMG = {}   # filename -> bytes
def render_region(page, rect, name, vector):
    rect = rect & page.rect
    pm = page.get_pixmap(clip=rect, dpi=400 if vector else 220, alpha=False)
    im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
    g = im.convert("L")
    bbox = Image.eval(g, lambda v: 255 if v < 245 else 0).getbbox()
    if bbox: im = im.crop(bbox)
    rgb = im.convert("RGB"); gray = im.convert("L").convert("RGB")
    is_gray = rgb.resize((64, 64)).tobytes() == gray.resize((64, 64)).tobytes()
    if is_gray: im = im.convert("L")
    buf = io.BytesIO()
    if vector:
        fn = name + ".png"; im.save(buf, "PNG", optimize=True)
    else:
        fn = name + ".jpg"; im.save(buf, "JPEG", quality=88, optimize=True)
    IMG[fn] = buf.getvalue()
    return fn, im.size

def figure_regions(page, caps, cap_x, cap_xr):
    """caps: list of (y0, y1) caption extents, top to bottom. -> list of (rect, vector?)"""
    imgs = [pymupdf.Rect(b["bbox"]) for b in page.get_text("dict")["blocks"] if b["type"] == 1]
    draws = []
    for d in page.get_drawings():
        r = pymupdf.Rect(d["rect"])
        if r.y0 < 48 and r.height < 3: continue
        if r.width < 0.5 and r.height < 0.5: continue
        draws.append(r)
    res = []
    pr = page.rect
    draws = [q for q in draws if q.x0 >= -1 and q.y0 >= -1 and q.x1 <= pr.x1 + 1 and q.y1 <= pr.y1 + 1 and (q.width > 3 or q.height > 3)]
    lo = 44.0
    for n, (cy0, cy1) in enumerate(caps):
        r = None; vec = False
        if imgs:
            # raster figure: the photographs that start above the end of this caption
            for q in imgs:
                if q.y0 >= lo - 2 and q.y0 < cy1: r = q if r is None else r | q
            # a caption printed underneath must not be photographed into the picture
            if r is not None and cap_x[n] < r.x1 - 5 and cap_xr[n] > r.x0 + 5 and cy0 > (r.y0 + r.y1) / 2: r.y1 = min(r.y1, cy0 - 2.6)
        else:
            # vector figure (the two maps): everything drawn above, or beside, the caption
            vec = True
            side = not any(q.y1 <= cy0 + 4 and q.height > 40 for q in draws)
            for q in draws:
                if side or (q.y0 >= lo - 2 and q.y1 <= cy0 + 4): r = q if r is None else r | q
            if r is not None and side and cap_x[n] > (r.x0 + r.x1) / 2: r.x1 = min(r.x1, cap_x[n] - 4)
        res.append((r, vec))
        lo = cy1
    return res

# ---------------------------------------------------------------- pass 2: assemble blocks
BLOCKS = []       # dicts
FOOT = {}         # number -> runs
state = dict(cur=None, mode="prose", part="", pend_figs=[], pend_pb=[], last_fn=None, grp_x=None, in_groups=False,
             special=None, prev_base=None, prev_x1=None, prev_page=None)

def near(x, v, tol=2.5): return abs(x - v) <= tol

def flush():
    c = state["cur"]
    if c is not None:
        BLOCKS.append(c); state["cur"] = None
    if state["pend_figs"]:
        BLOCKS.extend(state["pend_figs"]); state["pend_figs"] = []

def take_pb():
    pbs = [[lab, frozenset({"pb"})] for lab in state["pend_pb"]]
    state["pend_pb"] = []
    return pbs

def start(block):
    flush()
    state["cur"] = block
    return block

def add_to(block_runs, runs):
    pbs = take_pb()
    if pbs and block_runs:
        # page turned inside this paragraph
        txt = rtext(block_runs).rstrip()
        if txt.endswith("-"):
            append_line(block_runs, runs)
            # put marker right after the joined word start (before the new text): locate insertion point = len before new runs
            block_runs[len(block_runs) - len(runs):len(block_runs) - len(runs)] = pbs
            return
        append_line(block_runs, runs)
        k = len(block_runs) - len(runs)
        block_runs[k:k] = pbs
    else:
        block_runs.extend(pbs) if not block_runs else None
        append_line(block_runs, runs)

def line_runs(line, chars=None):
    return runs_from_chars(chars if chars is not None else line.chars, line.size, line.base)

def heading_kind(line):
    f, s = line.font, line.size
    if s >= 15.5: return "h1"
    if 11.7 <= s <= 12.3 and "Exp" not in f and "Ital" not in f and line.x0 > 60: return "h1"
    if 11.7 <= s <= 12.3 and "Exp" in f and line.x0 < 45: return "sc"
    if 13.7 <= s <= 14.3 and "emibold" in f.lower(): return "comp"
    if 11.0 <= s <= 11.6 and "Ital" in f and line.x0 < 45: return "sub"
    return None

def do_table_page(lines):
    """Chronological table: three columns."""
    rows, head = [], [[], [], []]
    for ln in lines:
        cells = split_cells(ln.chars)
        row = [None, None, None]
        for c in cells:
            x = min(ch.x0 for ch in c if ch.c.strip())
            col = 0 if x < 105 else (1 if x < 160 else 2)
            r = runs_from_chars(c, ln.size, ln.base)
            if row[col] is None: row[col] = r
            else: append_line(row[col], r)
        is_new = row[1] is not None and re.match(r"^\d", rtext(row[1]))
        if is_new: rows.append([row[0] or [], row[1], row[2] or []])
        else:
            tgt = rows[-1] if rows else head
            for k in range(3):
                if row[k]:
                    if tgt[k]: append_line(tgt[k], row[k])
                    else: tgt[k] = row[k]
    BLOCKS.append(dict(t="table", head=head, rows=rows, cls="chron", pbs=take_pb()))

def process_page(idx):
    lines, other = PAGES[idx]
    page = doc[idx]
    label = page_label(idx)
    body = []
    for ln in lines:
        if ln.y0 < 45:
            txt = rtext(line_runs(ln))
            toks = [t for t in re.split(r"\s+", txt) if re.fullmatch(r"\d+|[ivxlc]+", t)]
            if toks and label not in toks: log(f"LABEL MISMATCH idx {idx}: header {txt!r} vs {label}")
            continue
        body.append(ln)
    state["pend_pb"].append(label)
    # captions and figure areas
    cap_groups = []
    for ln in body:
        if "0sfsem" not in ln.font: continue
        if re.match(r"F\s*IG\s*\.", rtext(line_runs(ln))): cap_groups.append([ln])
        elif cap_groups and 0 < ln.base - cap_groups[-1][-1].base < 14: cap_groups[-1].append(ln)
    regions = figure_regions(page, [(g[0].y0, g[-1].y1) for g in cap_groups], [min(l.x0 for l in g) for g in cap_groups], [max(l.x1 for l in g) for g in cap_groups]) if cap_groups else []
    if not cap_groups and idx != 0:
        ims = [pymupdf.Rect(b["bbox"]) for b in page.get_text("dict")["blocks"] if b["type"] == 1]
        signs = [q for q in ims if q.height < 30 and q.width < 60]
        ims = [q for q in ims if q not in signs]
        for k, q in enumerate(signs):
            host = [ln for ln in body if ln.y0 - 3 <= (q.y0 + q.y1) / 2 <= ln.y1 + 3]
            if not host: log(f"INLINE IMAGE WITHOUT LINE idx {idx}"); continue
            ln = min(host, key=lambda l: abs(l.base - q.y1))
            pm = page.get_pixmap(clip=q, dpi=400); im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples).convert("L")
            buf = io.BytesIO(); im.save(buf, "PNG", optimize=True); fn = f"sign-{idx}-{k + 1}.png"; IMG[fn] = buf.getvalue()
            ln.chars = insert_by_x(ln.chars, [Ch("\ufffc", (q.x0, q.y0, q.x1, q.y1), (q.x0, ln.base), ln.size, "INLINEIMG:" + fn)])
            ln.x0 = min(ln.x0, q.x0); ln.x1 = max(ln.x1, q.x1)
            log(f"INLINE SIGN IMAGE idx {idx} at x {q.x0:.0f}")
        if ims:
            u = ims[0]
            for q in ims[1:]: u |= q
            state.setdefault("orphans", []).append(render_region(page, u + (-2, -2, 2, 2), f"fig-extra-{idx}", False))
            log(f"UNCAPTIONED IMAGES on idx {idx}: attached to the next figure")
    figs = []
    for g, (rect, vec) in zip(cap_groups, regions):
        runs = []
        for ln in g:
            r = [[t, st - {"b"}] for t, st in line_runs(ln)]
            if runs: append_line(runs, r)
            else: runs = r
        runs = tidy(runs)
        cap_txt = rtext(runs)
        m = re.match(r"F\s*IG\s*\.\s*(\d+)\s*\.?\s*", cap_txt, re.I)
        num = m.group(1) if m else f"p{idx}"
        fn = size = None; labels = ""
        if rect is not None:
            fn, size = render_region(page, rect + (-2, -2, 2, 2), f"fig-{num}", vec)
            lab = [rtext(runs_from_chars(o.chars, o.size, o.base)) for o in other if rect.contains(pymupdf.Point((o.x0 + o.x1) / 2, o.base))]
            lab = [t for t in lab if re.search(r"[^\W\d_]{3,}", t) and "°" not in t and "Km" not in t]
            labels = ", ".join(dict.fromkeys(lab))
        else: log(f"FIGURE WITHOUT IMAGE idx {idx} {cap_txt[:50]!r}")
        figs.append(dict(t="fig", num=num, img=fn, size=size, cap=runs, labels=labels, y=g[0].y0, rect=rect, pre=state.pop("orphans", [])))
    cap_ids = {id(ln) for g in cap_groups for ln in g}
    body = [ln for ln in body if id(ln) not in cap_ids]
    # drop any Garamond text that lies inside a figure rectangle (none expected)
    def in_fig(ln):
        return any(f["rect"] is not None and f["rect"].contains(pymupdf.Point((ln.x0 + ln.x1) / 2, ln.base)) for f in figs)
    body = [ln for ln in body if not in_fig(ln)]
    # lone folio at the foot of chapter-opening pages
    body = [ln for ln in body if not (ln.y0 > 540 and re.fullmatch(r"\d+|[ivxlc]+", rtext(line_runs(ln)).strip()) and ln.width < 25)]

    if idx == 17 and any(heading_kind(ln) == "h1" for ln in body):
        tbl = [ln for ln in body if heading_kind(ln) is None]
        heads = [ln for ln in body if heading_kind(ln) is not None]
        for ln in heads: handle_line(ln, idx)
        c = state["cur"]
        if c is not None and c["t"] == "h": finish_heading(c)
        flush(); do_table_page(tbl); return

    events = [(ln.base, 0, ln) for ln in body] + [(f["y"], 1, f) for f in figs]
    events.sort(key=lambda e: (e[0], e[1]))
    state["prev_base"] = None
    for _, kind, obj in events:
        if kind == 1:
            if state["cur"] is None: BLOCKS.append(obj)
            else: state["pend_figs"].append(obj)
        else:
            handle_line(obj, idx)
            if obj.size > 8.3: state["prev_base"], state["prev_x1"] = obj.base, obj.x1

def handle_line(ln, idx):
    cur = state["cur"]
    hk = heading_kind(ln)
    gap = (ln.base - state["prev_base"]) if state["prev_base"] is not None else None
    # ---------------- headings
    if hk:
        runs = line_runs(ln)
        if cur is not None and cur["t"] == "h" and cur["kind"] == hk and (gap is None or gap < ln.size * 2.0):
            add_to(cur["runs"], runs); return
        b = start(dict(t="h", kind=hk, runs=[], idx=idx))
        add_to(b["runs"], runs)
        return
    # close a heading once body text begins, and set modes
    if cur is not None and cur["t"] == "h":
        finish_heading(cur); flush(); cur = None
    # ---------------- footnotes
    if ln.size <= 8.2 and idx >= 13:
        runs = line_runs(ln)
        if runs and "fn" in runs[0][1]:
            n = runs[0][0]
            rest = tidy(runs[1:])
            if n in FOOT: log(f"DUPLICATE FOOTNOTE {n} idx {idx}")
            FOOT[n] = rest; state["last_fn"] = n
        elif state["last_fn"]:
            append_line(FOOT[state["last_fn"]], runs)
        else: log(f"ORPHAN SMALL LINE idx {idx}: {rtext(runs)[:60]!r}")
        return
    small = ln.size < 9.8
    mode = state["mode"]
    if 8.7 <= ln.size <= 8.9:
        last = BLOCKS[-1] if BLOCKS and cur is None else None
        if last is None or last["t"] != "table" or last["cls"] != "sources":
            flush(); last = dict(t="table", head=[[] for _ in range(7)], rows=[], cls="sources", pbs=take_pb()); BLOCKS.append(last)
        bounds = [40, 100, 156, 218, 262, 303]
        row = [[] for _ in range(7)]
        for cell in split_cells(ln.chars, 4.5):
            x = min(c.x0 for c in cell if c.c.strip())
            col = sum(x >= b for b in bounds)
            r = runs_from_chars(cell, ln.size, ln.base)
            if col == 3 and rtext(r).endswith(" —"):
                r[-1][0] = r[-1][0][:-2]; row[4] = [["—", frozenset()]]
            if row[col]: append_line(row[col], r)
            else: row[col] = r
        if row[0] and re.fullmatch(r"[A-Z]", rtext(row[0]).strip()): last["rows"].append(row)
        else:
            tgt = last["rows"][-1] if last["rows"] else last["head"]
            for k in range(7):
                if row[k]:
                    if tgt[k]: append_line(tgt[k], row[k])
                    else: tgt[k] = row[k]
        return
    # ---------------- special chapter modes
    if state["special"] == "illus":
        pref = None; chars = ln.chars
        tail = [c for c in ln.chars if c.x0 >= 303]
        head = [c for c in ln.chars if c.x0 < 303]
        tt = "".join(map_char(c)[0] for c in tail).strip()
        hv = [c for c in head if c.c.strip()]
        if tail and re.fullmatch(r"\d+|[ivxlc]+", tt) and hv and min(c.x0 for c in tail if c.c.strip()) - hv[-1].x1 > 3:
            pref, chars = tt, head
        runs = line_runs(ln, chars)
        m = re.match(r"^(\d+)\.\s", rtext(runs))
        if m: cur = start(dict(t="illus", num=m.group(1), runs=[], page=None))
        if cur is None or cur["t"] != "illus": cur = start(dict(t="p", cls="noindent", runs=[]))
        add_to(cur["runs"], runs)
        if pref and cur["t"] == "illus": cur["page"] = pref
        return
    if state["special"] == "catalogue":
        left = [c for c in ln.chars if c.x0 < 200]; right = [c for c in ln.chars if c.x0 >= 200]
        last = BLOCKS[-1] if BLOCKS and cur is None else None
        if last is None or last["t"] != "table" or last["cls"] != "catalogue":
            flush(); last = dict(t="table", head=None, rows=[], cls="catalogue", pbs=[]); BLOCKS.append(last)
        pbs = take_pb(); num = ""; new = False
        lv = [c for c in left if c.c.strip()]
        if lv:
            k = 0
            while k < len(left) and (map_char(left[k])[0].isdigit() or not left[k].c.strip()) and left[k].x0 < 48.5: k += 1
            num = "".join(map_char(c)[0] for c in left[:k]).strip(); left = left[k:]
            lv = [c for c in left if c.c.strip()]
        lr = runs_from_chars(left, ln.size, ln.base) if lv else []
        rr = runs_from_chars(right, ln.size, ln.base) if any(c.c.strip() for c in right) else []
        if lv and lv[0].x0 <= 54:
            sep = bool(last["rows"]) and gap is not None and gap > 20
            last["rows"].append([[[num, frozenset()]] if num else [], pbs + lr, rr, sep]); new = True
        elif last["rows"]:
            row = last["rows"][-1]
            if lr: append_line(row[1], pbs + lr); pbs = []
            if rr:
                if row[2]: append_line(row[2], pbs + rr)
                else: row[2] = pbs + rr
        else: log(f"CATALOGUE STRAY idx {idx}")
        return
    if state["special"] == "index":
        cells = split_cells(ln.chars, 9)
        cr = [runs_from_chars(c, ln.size, ln.base) for c in cells]
        last = BLOCKS[-1] if BLOCKS and cur is None else None
        if last is None or last["t"] != "table":
            flush(); last = dict(t="table", head=None, rows=[], cls="index", pbs=[]); BLOCKS.append(last)
        pbs = take_pb()
        if len(cr) >= 3:
            row = [cr[0], cr[1], cr[-1]]
            for extra in cr[2:-1]: append_line(row[1], extra)
            if pbs: row[0] = pbs + row[0]
            last["rows"].append(row)
        elif len(cr) == 2 and re.match(r"^[\d.]+$", rtext(cr[0])):
            last["rows"].append([pbs + cr[0], cr[1], []])
        elif last["rows"]:
            # wrapped title and/or trailing group letter
            for c in cr:
                if re.fullmatch(r"[A-J]", rtext(c).strip()) and not last["rows"][-1][2]: last["rows"][-1][2] = c
                else: append_line(last["rows"][-1][1], c)
        else: log(f"INDEX STRAY idx {idx}: {[rtext(c) for c in cr]}")
        return
    # ---------------- numbered paragraphs (translations and their notes)
    lead, rest, flow = split_lead(ln)
    if lead is not None:
        b = start(dict(t="num", cls="note" if small else "tl", lead=lead, runs=[], flow=flow))
        add_to(b["runs"], line_runs(ln, rest)); return
    runs = line_runs(ln)
    x0 = ln.x0
    # ---------------- 'Group X  Title' lists
    if small:
        vis = [c for c in ln.chars if c.c.strip()]
        if near(x0, L_MARGIN, 3) and len(vis) > 7 and "".join(c.c for c in vis[:6]) in tuple("Group" + g for g in "ABCDEFGHIJ") and vis[6].x0 - vis[5].x1 > 2.5:
            tx = vis[6].x0
            if cur is None or cur["t"] != "grp": cur = start(dict(t="grp", rows=[]))
            state["grp_x"] = tx
            r = runs_from_chars(ln.chars[ln.chars.index(vis[6]):], ln.size, ln.base)
            cur["rows"].append(["Group " + vis[5].c, take_pb() + r]); return
        if cur is not None and cur["t"] == "grp" and state["grp_x"] is not None:
            if near(x0, state["grp_x"], 3):
                cur["rows"].append(["", take_pb() + runs]); return
            if x0 > state["grp_x"] + 3 and cur["rows"]:
                add_to(cur["rows"][-1][1], runs); return
    # ---------------- continuation of hanging numbered paragraph
    if cur is not None and cur["t"] in ("num", "rubric") and x0 >= 66 and (x0 <= 70.8 or state["mode"] in ("trans", "notes")) and (small == (cur.get("cls") == "note") or cur["t"] == "rubric"):
        add_to(cur["runs"], runs); return
    full_prev = state["prev_x1"] is not None and state["prev_x1"] > R_MARGIN - 22
    if cur is not None and cur["t"] == "num" and cur.get("flow") and near(x0, L_MARGIN) and full_prev and (gap is None or gap < 14.5) and small == (cur["cls"] == "note"):
        add_to(cur["runs"], runs); return
    centered = x0 > 58 and abs((ln.x0 + ln.x1) / 2 - CENTER) < 5 and ln.x1 < R_MARGIN - 20
    if not small:
        if mode == "trans":
            if x0 >= 66 and cur is not None and cur["t"] == "rubric":
                add_to(cur["runs"], runs); return
            b = start(dict(t="rubric", runs=[])); add_to(b["runs"], runs); return
        if near(x0, L_MARGIN):
            if cur is not None and cur["t"] == "p" and cur["cls"] in ("", "noindent"):
                add_to(cur["runs"], runs); return
            b = start(dict(t="p", cls="noindent", runs=[])); add_to(b["runs"], runs); return
        if (44.5 <= x0 <= 50.8 and not centered) or (50.8 < x0 <= 56 and ln.x1 > R_MARGIN - 40):
            b = start(dict(t="p", cls="", runs=[])); add_to(b["runs"], runs); return
    else:
        if mode == "notes":
            if x0 >= 66 and cur is not None and cur["t"] == "p" and cur["cls"] == "note":
                add_to(cur["runs"], runs); return
            if near(x0, L_MARGIN) or x0 < 66 or (66 <= x0 <= 70.8):
                if cur is not None and cur["t"] == "p" and cur["cls"] == "note" and full_prev and near(x0, L_MARGIN):
                    add_to(cur["runs"], runs); return
                m = re.match(r"^(\d+[a-z]?(?:–\d+)?) (?=\D)", rtext(runs))
                if m and x0 < 62 and runs and runs[0][0].startswith(m.group(0)):
                    runs[0][0] = runs[0][0][len(m.group(0)):]
                    b = start(dict(t="num", cls="note", lead=m.group(1), runs=[], flow=False)); add_to(b["runs"], tidy(runs)); return
                b = start(dict(t="p", cls="note", runs=[])); add_to(b["runs"], runs); return
        if mode == "hang":
            if near(x0, L_MARGIN):
                b = start(dict(t="p", cls="hang", runs=[])); add_to(b["runs"], runs); return
            if 43.5 <= x0 <= 49 and cur is not None and cur["t"] == "p" and cur["cls"] == "hang":
                add_to(cur["runs"], runs); return
        if near(x0, L_MARGIN) and not centered:
            if cur is not None and cur["t"] == "p" and cur["cls"] in ("bq", "bq first") and full_prev and (gap is None or gap < 14.5):
                cur["n"] = cur.get("n", 1) + 1
                add_to(cur["runs"], runs); return
            tightgap = gap is not None and gap < ln.size * 1.42
            if cur is not None and cur["t"] == "p" and cur["cls"] == "bq first" and cur.get("n", 1) == 1 and not full_prev and tightgap:
                # two short lines in a row at normal leading: this is verse, not prose
                nb = dict(t="lines", cls="small", lines=[dict(runs=cur["runs"], indent=0, center=False, stanza=False)])
                state["cur"] = cur = nb
                cur["lines"].append(dict(runs=take_pb() + runs, indent=0, center=False, stanza=False)); return
            if cur is not None and cur["t"] == "lines" and cur["cls"] == "small" and cur.get("verse0") is not False and cur["lines"] and cur["lines"][-1]["indent"] == 0 and not cur["lines"][-1]["center"] and gap is not None and gap < ln.size * 1.75 and not full_prev:
                cur["lines"].append(dict(runs=take_pb() + runs, indent=0, center=False, stanza=not tightgap)); return
            b = start(dict(t="p", cls="bq first", runs=[], n=1)); add_to(b["runs"], runs); return
        if 44 <= x0 <= 48.5 and not centered and ln.x1 > R_MARGIN - 60 and cur is not None and cur["t"] == "p" and cur["cls"] in ("bq", "bq first"):
            # an indented new paragraph inside a prose quotation (a quotation that opens indented is verse)
            b = start(dict(t="p", cls="bq", runs=[])); add_to(b["runs"], runs); return
    # ---------------- fallback: keep the visual line as a line
    cells = split_cells(ln.chars, 12)
    if len(cells) > 1:
        runs = []
        for c in cells:
            r = runs_from_chars(c, ln.size, ln.base)
            if runs: runs.append([" ", frozenset()])
            runs.extend(r)
    cls = "small" if small else "body"
    if cur is not None and cur["t"] == "lines" and cur["cls"] == cls and (gap is None or gap < ln.size * 1.75):
        pass
    else:
        cur = start(dict(t="lines", cls=cls, lines=[]))
    indent = 0 if centered else max(0, round((x0 - L_MARGIN) / 5.5))
    tight = gap is not None and gap < ln.size * 1.42
    if cur["lines"] and not centered and not cur["lines"][-1]["center"] and full_prev and tight and indent > cur["lines"][-1]["indent"]:
        add_to(cur["lines"][-1]["runs"], runs); return   # a verse line that wrapped in print
    cur["lines"].append(dict(runs=take_pb() + runs, indent=indent, center=centered, stanza=bool(cur["lines"]) and not tight))

def finish_heading(h):
    txt = rtext(h["runs"]).strip()
    low = txt.lower()
    kind = h["kind"]
    state["special"] = None
    if kind == "h1":
        state["part"] = txt
        state["in_groups"] = bool(re.match(r"^[A-J]\. ", txt))
        state["mode"] = "hang" if low.startswith("glossary") else "prose"
        if low.startswith("list of illustrations"): state["special"] = "illus"
        elif low.startswith("chronological"): state["special"] = "chron"
        elif low.startswith("index of"): state["special"] = "index"
        state["h1special"] = state["special"]
    elif kind == "comp":
        state["mode"] = "prose"; state["comp"] = low
    elif kind == "sc":
        state["mode"] = "hang" if low.startswith("further reading") else "prose"
        state["special"] = state.get("h1special")
    elif kind == "sub":
        state["mode"] = "trans" if low == "translation" else ("notes" if low in ("notes", "note") else "prose")
        state["special"] = state.get("h1special")
        if low == "translation" and state.get("comp", "").startswith("literary catalogue"): state["special"] = "catalogue"
    if kind in ("comp", "sc", "sub") and state.get("h1special") in ("illus", "index", "chron"):
        pass

# cover
cov = doc[0].get_pixmap(dpi=200)
cim = Image.frombytes("RGB", (cov.width, cov.height), cov.samples)
buf = io.BytesIO(); cim.save(buf, "JPEG", quality=88, optimize=True); IMG["cover.jpg"] = buf.getvalue()
COVER_SIZE = cim.size

for idx in range(NP):
    if idx in SKIP_PAGES:
        continue
    process_page(idx)
c = state["cur"]
if c is not None and c["t"] == "h": finish_heading(c)
flush()

# ---------------------------------------------------------------- post-processing of blocks
HN = 0
for b in BLOCKS:
    if b["t"] != "h": continue
    HN += 1; b["id"] = f"h{HN}"
    raw = rtext(b["runs"]).strip()
    if b["kind"] in ("h1", "sc") and raw.upper() == raw:
        # rebuild runs in sentence case, keeping page-break markers
        pbs = [r for r in b["runs"] if "pb" in r[1]]
        b["runs"] = pbs + [[smart_case(re.sub(r"\s+", " ", raw)), frozenset()]]
    else:
        b["runs"] = [[t, st - {"b", "sc"} - ({"i"} if b["kind"] == "sub" else set())] for t, st in b["runs"]]
        b["runs"] = tidy([r for r in b["runs"] if "pb" not in r[1]]) and ([r for r in b["runs"] if "pb" in r[1]] + tidy([r for r in b["runs"] if "pb" not in r[1]]))
    b["title"] = re.sub(r"\s+", " ", rtext(b["runs"])).strip()

json.dump([{k: v for k, v in b.items() if k not in ("rect",)} for b in BLOCKS], open(os.path.join(WORK, "blocks.json"), "w"),
          ensure_ascii=False, default=lambda o: sorted(o) if isinstance(o, (set, frozenset)) else str(o), indent=0)

# ---------------------------------------------------------------- XHTML rendering
def esc(t): return html.escape(t, quote=False)
PAGE_IDS = []
def render_runs(runs, fnmap=None):
    out = []
    m = []
    for t, st in runs:
        st = frozenset(st)
        if m and m[-1][1] == st and not (st & {"pb", "fn", "img"}): m[-1][0] += t
        elif len(m) >= 2 and m[-1][0] == " " and m[-2][1] == st and st and not (st & {"pb", "fn", "sup", "sub"}): m[-2][0] += " " + t; m.pop()
        else: m.append([t, st])
    runs = m
    for t, st in runs:
        if "pb" in st:
            pid = "page-" + t
            PAGE_IDS.append(t)
            out.append(f'<span epub:type="pagebreak" role="doc-pagebreak" id="{pid}" aria-label="Page {t}."></span>')
            continue
        if "img" in st:
            out.append(f'<img class="sign" src="../images/{t}" alt="{SIGN_ALT.get(t, "a cuneiform sign")}"/>'); continue
        s = esc(typo(t))
        if "fn" in st:
            if t in FOOT:
                USED_FN.add(t)
                out.append(f'<sup><a epub:type="noteref" role="doc-noteref" id="fnref-{t}" href="#fn-{t}">{s}</a></sup>')
            else:
                log("FOOTNOTE REF WITHOUT NOTE", t); out.append(f"<sup>{s}</sup>")
            continue
        lg = next((x[5:] for x in st if x.startswith("lang:")), None)
        if lg and "i" not in st: s = f'<span lang="{lg}" xml:lang="{lg}">{s}</span>'
        if "sc" in st: s = f'<span class="sc">{s}</span>'
        if "sup" in st: s = f"<sup>{s}</sup>"
        if "sub" in st: s = f"<sub>{s}</sub>"
        if "i" in st: s = f'<i lang="{lg}" xml:lang="{lg}">{s}</i>' if lg else f"<i>{s}</i>"
        if "b" in st: s = f"<b>{s}</b>"
        out.append(s)
    return "".join(out)

USED_FN = set()
FIG_FILE, HEAD_FILE, PAGE_FILE = {}, {}, {}

COMP = {}      # normalised composition title -> (file, id)
def norm_title(t): return re.sub(r"[^a-z0-9ĝšḫīāēū]+", " ", re.sub(r"\s*\([^)]*\)\s*$", "", t.lower())).strip()
def comp_link(runs):
    inner = render_runs(runs)
    key = norm_title(rtext(runs))
    hit = COMP.get(key)
    if hit is None: MISSED_LINKS.append(rtext(runs)); return inner
    pbs = "".join(re.findall(r'<span epub:type="pagebreak".*?</span>', inner))
    return pbs + f'<a href="{hit[0]}#{hit[1]}">' + re.sub(r'<span epub:type="pagebreak".*?</span>', "", inner) + "</a>"
MISSED_LINKS = []
MISSING_ALT = []
def render_block(b):
    t = b["t"]
    if t == "h":
        tag, cls = {"h1": ("h1", ""), "comp": ("h2", "comp"), "sub": ("h3", "sub")}.get(b["kind"], (None, None))
        if b["kind"] == "sc": tag, cls = ("h2", "sc")
        c = f' class="{cls}"' if cls else ""
        return f'<{tag} id="{b["id"]}"{c}>{render_runs(b["runs"])}</{tag}>'
    if t == "p":
        cl = "note plain" if b["cls"] == "note" else b["cls"]
        c = f' class="{cl}"' if cl else ""
        return f"<p{c}>{render_runs(b['runs'])}</p>"
    if t == "num":
        pbs = [r for r in b["runs"] if "pb" in r[1]]
        lead_pb = []
        runs = list(b["runs"])
        while runs and "pb" in runs[0][1]: lead_pb.append(runs.pop(0))
        return f'<p class="{b["cls"]}">{render_runs(lead_pb)}<span class="ln">{esc(b["lead"])}</span> {render_runs(runs)}</p>'
    if t == "rubric":
        return f'<p class="rubric">{render_runs(b["runs"])}</p>'
    if t == "lines":
        base = min([l["indent"] for l in b["lines"] if not l["center"]] or [0])
        for l in b["lines"]: l["indent"] = max(0, l["indent"] - base)
        out = [f'<div class="lines {b["cls"]}">']
        for l in b["lines"]:
            cls = "c" if l["center"] else f"in{min(l['indent'], 12)}"
            if l.get("stanza"): cls += " st"
            out.append(f'<p class="{cls}">{render_runs(l["runs"])}</p>')
        out.append("</div>")
        return "\n".join(out)
    if t == "grp":
        # a description list: each group label is a term, each composition under it a description
        out = ['<dl class="grp">']; open_div = False
        for lab, r in b["rows"]:
            if lab:
                if open_div: out.append("</div>")
                out.append(f"<div><dt>{esc(lab)}</dt>"); open_div = True
            elif not open_div:
                out.append('<div><dt class="cont">(continued)</dt>'); open_div = True
            out.append(f"<dd>{comp_link(r)}</dd>")
        if open_div: out.append("</div>")
        out.append("</dl>")
        return "\n".join(out)
    if t == "table":
        out = [render_runs(b.get("pbs") or [])] if b.get("pbs") else []
        tlabel = {"chron": "Chronological table", "sources": "Manuscript sources", "catalogue": "Literary catalogue: first lines and the compositions they identify", "index": "Index of compositions by catalogue number"}.get(b["cls"], "Table")
        out.append(f'<table class="{b["cls"]}" aria-label="{tlabel}">')
        if b["cls"] == "index":
            out.append('<thead><tr><th scope="col">ETCSL number</th><th scope="col">Composition</th><th scope="col">Group</th></tr></thead>')
        elif b["cls"] == "catalogue":
            out.append('<thead><tr><th scope="col">Entry</th><th scope="col">First line</th><th scope="col">Composition</th></tr></thead>')
        elif b["cls"] == "sources":
            out.append("<thead><tr>" + "".join(f'<th scope="col">{render_runs(h)}</th>' for h in b["head"]) + "</tr></thead>")
        elif b["head"]:
            out.append("<thead><tr>" + "".join(f'<th scope="col">{render_runs(h)}</th>' for h in b["head"][:2]) + '<th scope="col">Notes</th></tr></thead>')
        out.append("<tbody>")
        for r in b["rows"]:
            sep = ' class="sep"' if len(r) > 3 and r[3] else ""
            ncol = 7 if b["cls"] == "sources" else 3
            cells = [render_runs(c) for c in r[:ncol]]
            if b["cls"] == "index": cells[1] = comp_link(r[1])
            out.append(f"<tr{sep}>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        out.append("</tbody></table>")
        return "\n".join(out)
    if t == "illus":
        link = FIG_FILE.get(b["num"])
        body = render_runs(b["runs"])
        if link: body = f'<a href="{link}#fig-{b["num"]}">{body}</a>'
        pg = f' <span class="pg">(page {esc(b["page"])})</span>' if b.get("page") else ""
        return f'<p class="hang">{body}{pg}</p>'
    if t == "fig":
        cap = render_runs(b["cap"])
        if b["img"]:
            alt = ALT.get(b["num"])
            if alt is None: MISSING_ALT.append(b["num"]); alt = "Illustration; see the caption."
            if b["labels"]: alt += " Places labelled: " + b["labels"] + "."
            w, h = b["size"]
            img = f'<img src="../images/{b["img"]}" alt="{html.escape(alt, quote=True)}" width="{w}" height="{h}"/>'
            k = 0
            for pfn, (pw, ph) in b.get("pre") or []:
                k += 1
                palt = ALT.get(b["num"] + "-pre") or MISSING_ALT.append(b["num"] + "-pre") or "Illustration; see the caption."
                img = f'<img src="../images/{pfn}" alt="{html.escape(palt, quote=True)}" width="{pw}" height="{ph}"/>' + img
        else: img = ""
        return f'<figure id="fig-{b["num"]}">{img}<figcaption>{cap}</figcaption></figure>'
    raise ValueError(t)

# mark non-English titles in the reading lists and footnotes
for b in BLOCKS:
    if b["t"] == "p" and b["cls"] == "hang": b["runs"] = tag_runs([[t, frozenset(st)] for t, st in b["runs"]])
for n in FOOT: FOOT[n] = tag_runs([[t, frozenset(st)] for t, st in FOOT[n]])
# split into files
FILES = []  # dict(name, title, blocks)
cur = dict(name="", title="Title page", blocks=[])
part_is_group = False
for b in BLOCKS:
    if b["t"] == "h":
        if b["kind"] == "h1":
            part_is_group = bool(re.match(r"^[A-J]\. ", b["title"]))
        if b["kind"] == "sc" and part_is_group: b["demote"] = True
        if b["kind"] in ("h1", "comp") and cur["blocks"]:
            # the book title on the title page is an h1 but must not open a second file
            if not (len(FILES) == 0 and not any(x["t"] == "h" for x in cur["blocks"]) and False):
                FILES.append(cur); cur = dict(name="", title=b["title"], blocks=[])
        if b["kind"] in ("h1", "comp") and not cur["blocks"]: cur["title"] = b["title"]
    cur["blocks"].append(b)
FILES.append(cur)
for n, f in enumerate(FILES): f["name"] = f"s{n:03d}.xhtml"
for f in FILES:
    for b in f["blocks"]:
        if b["t"] == "fig": FIG_FILE[b["num"]] = f["name"]
        if b["t"] == "h": HEAD_FILE[b["id"]] = f["name"]
        if b["t"] == "h" and b["kind"] == "comp":
            COMP[norm_title(b["title"])] = (f["name"], b["id"])

CSS = """
body { line-height: 1.5; margin: 0 4%; -webkit-hyphens: auto; hyphens: auto; orphans: 2; widows: 2; }
h1, h2, h3 { -webkit-hyphens: none; hyphens: none; page-break-after: avoid; break-after: avoid; page-break-inside: avoid; break-inside: avoid; }
div.lines, table, span.ln, figcaption { -webkit-hyphens: none; hyphens: none; }
dl.glossary { margin: 0; font-size: .93em; }
dl.glossary div.gl { margin: .35em 0 .35em 1.3em; text-indent: -1.3em; }
dl.glossary dt, dl.glossary dd { display: inline; margin: 0; }
dl.glossary dfn { font-style: normal; font-weight: bold; }
h1 { font-size: 1.5em; text-align: center; margin: 2em 0 1.2em; font-weight: normal; text-transform: uppercase; letter-spacing: .06em; }
h2 { font-size: 1.25em; margin: 1.8em 0 .7em; text-align: left; }
h2.sc, h3.sc { font-size: 1em; font-weight: normal; text-transform: uppercase; letter-spacing: .08em; margin: 1.8em 0 .6em; }
h3.sub { font-size: 1.1em; font-style: italic; font-weight: normal; margin: 1.4em 0 .5em; }
p, li, dd, dt, td, th, figcaption, blockquote { text-align: left; }
p { margin: 0; text-indent: 1.3em; }
p.noindent, p.bq.first { text-indent: 0; }
p.bq { margin-left: 1.5em; margin-right: 0; font-size: .93em; }
p.bq.first { margin-top: .7em; }
p.bq + p.noindent, div.lines + p.noindent, table + p.noindent, figure + p.noindent { margin-top: .7em; }
p.tl, p.note { text-indent: -3.05em; margin: .3em 0 .3em 3.05em; }
p.note.plain { text-indent: 0; }
p.rubric { text-indent: 0; margin: .3em 0 .3em 3.05em; }
p.note, p.hang { font-size: .93em; }
p.hang { text-indent: -1.3em; margin: .35em 0 .35em 1.3em; }
span.ln { display: inline-block; min-width: 3.6em; text-align: right; text-indent: 0; font-size: .78em; font-weight: bold; white-space: nowrap; }
span.sc { font-size: .82em; letter-spacing: .04em; }
span.pg { white-space: nowrap; }
div.lines { margin: .7em 0 .7em 1.5em; }
div.lines p { padding-left: 1.5em; text-indent: -1.5em; }
div.lines p.c { padding-left: 0; text-indent: 0; }
div.lines p.st { margin-top: .65em; }
div.lines.small { font-size: .93em; }
div.lines p.c { text-align: center; }
""" + "\n".join(f"div.lines p.in{k} {{ margin-left: {k * 0.55:.2f}em; }}" for k in range(1, 13)) + """
div.titlepage { text-align: center; }
figure { margin: 1.2em 0; text-align: center; page-break-inside: avoid; break-inside: avoid; }
figure img { max-width: 100%; height: auto; }
figure img + img { margin-top: .6em; }
img.sign { height: 1.15em; width: auto; vertical-align: -0.2em; }
figcaption { font-size: .9em; font-weight: bold; margin-top: .5em; text-align: center; }
table { border-collapse: collapse; margin: .8em 0; font-size: .93em; width: 100%; }
th, td { text-align: left; vertical-align: top; padding: .2em .5em .2em 0; font-weight: normal; }
dl.grp { margin: .6em 0; font-size: .93em; }
dl.grp div { margin: .15em 0; }
dl.grp div::after { content: ""; display: block; clear: both; }
dl.grp dt { float: left; width: 5em; margin: 0; }
dl.grp dt.cont { font-style: italic; }
dl.grp dd { margin: 0 0 0 5.2em; }
tr.sep td { border-top: 1px solid; padding-top: .5em; }
table.sources { font-size: .8em; }
table.chron th, table.index thead th, table.catalogue thead th, table.sources thead th { font-style: italic; border-bottom: 1px solid; }
aside.fn { font-size: .9em; margin: .5em 0; }
aside.fn p { text-indent: 0; }
section.notes { margin-top: 2em; border-top: 1px solid; padding-top: .8em; }
nav ol { list-style: none; padding-left: 1.2em; }
nav > ol { padding-left: 0; }
nav li { margin: .3em 0; }
div.cover { text-align: center; margin: 0; }
div.cover img { max-width: 100%; max-height: 100%; }
"""

TITLE = "The Literature of Ancient Sumer"
AUTHORS = ["Jeremy Black", "Graham Cunningham", "Eleanor Robson", "Gábor Zólyomi"]
HEAD = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en-GB" xml:lang="en-GB">
<head><meta charset="utf-8"/><title>{title}</title><link rel="stylesheet" type="text/css" href="{css}"/></head>
"""
docs = {}
SEM_FILE = {}
def glossary_dl(h):
    """Glossary entries become a definition list: the bold headword is the term."""
    def entry(m):
        inner = m.group(1)
        mm = re.match(r'((?:<span epub:type="pagebreak".*?</span>)*)<b>(.*?)</b>\s*(.*)$', inner, re.S)
        if not mm: return f'<div class="gl"><dd>{inner}</dd></div>'
        return f'<div class="gl"><dt>{mm.group(1)}<dfn>{mm.group(2)}</dfn></dt> <dd>{mm.group(3)}</dd></div>'
    out = re.sub(r'<p class="hang">(.*?)</p>', entry, h, flags=re.S)
    first = out.find('<div class="gl">'); last = out.rfind("</div>")
    if first < 0: return h
    return out[:first] + '<dl class="glossary">\n' + out[first:last + 6] + "\n</dl>" + out[last + 6:]
for f in FILES:
    USED_FN = set()
    parts = [render_block(b) for b in f["blocks"]]
    notes = ""
    if USED_FN:
        ns = ['<section class="notes" epub:type="footnotes" role="doc-endnotes" aria-label="Footnotes">']
        for n in sorted(USED_FN, key=int):
            ns.append(f'<aside class="fn" id="fn-{n}" epub:type="footnote" role="doc-footnote"><p><a href="#fnref-{n}" role="doc-backlink" aria-label="Back to footnote reference {n}">{n}</a>. {render_runs(FOOT[n])}</p></aside>')
        ns.append("</section>"); notes = "\n".join(ns)
    tl = f["title"].lower()
    hb = next((b for b in f["blocks"] if b["t"] == "h"), None)
    if f is FILES[0]: sem = ("titlepage", None)
    elif tl.startswith("acknowledg"): sem = ("acknowledgments", "doc-acknowledgments")
    elif tl.startswith("list of illustrations"): sem = ("loi", None)
    elif tl.startswith("how to use"): sem = ("preface", "doc-preface")
    elif tl.startswith("introduction"): sem = ("introduction", "doc-introduction")
    elif re.match(r"^[a-j]\. ", tl): sem = ("part", "doc-part")
    elif tl.startswith("glossary"): sem = ("glossary", "doc-glossary")
    elif tl.startswith("index of"): sem = ("index", "doc-index")
    elif tl.startswith("other thematic"): sem = ("appendix", "doc-appendix")
    elif hb is not None and hb["kind"] == "comp": sem = ("chapter", "doc-chapter")
    else: sem = (None, None)
    attrs = (f' epub:type="{sem[0]}"' if sem[0] else "") + (f' role="{sem[1]}"' if sem[1] else "")
    attrs += f' aria-labelledby="{hb["id"]}"' if hb is not None else f' aria-label="{html.escape(f["title"], quote=True)}"'
    if f is FILES[0]: attrs += ' class="titlepage"'
    body_html = "\n".join(parts)
    if sem[0] == "glossary": body_html = glossary_dl(body_html)
    SEM_FILE[sem[0]] = f["name"]
    docs[f["name"]] = HEAD.format(title=esc(f["title"]), css="../style.css") + f'<body>\n<section{attrs}>\n' + body_html + "\n</section>\n" + notes + "\n</body>\n</html>\n"
    for m in re.finditer(r'id="page-([^"]+)"', docs[f["name"]]): PAGE_FILE[m.group(1)] = f["name"]
unused = set(FOOT) - {n for d in docs.values() for n in re.findall(r'id="fn-(\d+)"', d)}
if unused: log("FOOTNOTES NEVER REFERENCED:", sorted(unused, key=int))

# navigation tree
toc = []  # (level, title, href)
for f in FILES:
    for b in f["blocks"]:
        if b["t"] != "h": continue
        if b["kind"] == "h1": toc.append((1, b["title"], f"{f['name']}#{b['id']}"))
        elif b["kind"] == "comp" or (b["kind"] == "sc" and not b.get("demote")): toc.append((2, b["title"], f"{f['name']}#{b['id']}"))
def nav_html(prefix):
    out = ["<ol>"]; level = 1; open_li = False
    for lv, title, href in toc:
        if lv > level: out.append("<ol>"); level = lv
        else:
            if open_li: out.append("</li>")
            while level > lv: out.append("</ol></li>"); level -= 1
        out.append(f'<li><a href="{prefix}{href}">{esc(title)}</a>'); open_li = True
    if open_li: out.append("</li>")
    while level > 1: out.append("</ol></li>"); level -= 1
    out.append("</ol>")
    return "\n".join(out)
seen = []
for p in PAGE_IDS:
    if p not in seen: seen.append(p)
pagelist = "\n".join(f'<li><a href="text/{PAGE_FILE[p]}#page-{p}">{p}</a></li>' for p in seen if p in PAGE_FILE)
first_text = FILES[0]["name"]
NAV = HEAD.format(title="Contents", css="style.css") + f"""<body>
<nav epub:type="toc" role="doc-toc" id="toc"><h1>Contents</h1>
{nav_html("text/")}
</nav>
<nav epub:type="page-list" role="doc-pagelist" id="page-list" hidden="hidden"><h2>Pages of the print edition</h2><ol>
{pagelist}
</ol></nav>
<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h2>Guide</h2><ol>
<li><a epub:type="cover" href="text/cover.xhtml">Cover</a></li>
<li><a epub:type="toc" href="nav.xhtml#toc">Contents</a></li>
<li><a epub:type="loi" href="text/{SEM_FILE["loi"]}">List of illustrations</a></li>
<li><a epub:type="glossary" href="text/{SEM_FILE["glossary"]}">Glossary</a></li>
<li><a epub:type="index" href="text/{SEM_FILE["index"]}">Index of compositions</a></li>
<li><a epub:type="bodymatter" href="text/{next(f['name'] for f in FILES if f['title'].lower().startswith('introduction'))}">Start of text</a></li>
</ol></nav>
</body></html>
"""
COVER = HEAD.format(title="Cover", css="../style.css") + f'<body><div class="cover" epub:type="cover"><img src="../images/cover.jpg" alt="{COVER_ALT}" width="{COVER_SIZE[0]}" height="{COVER_SIZE[1]}"/></div></body></html>\n'

now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
man = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
       '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
       '<item id="css" href="style.css" media-type="text/css"/>',
       '<item id="cover" href="text/cover.xhtml" media-type="application/xhtml+xml"/>']
for fn in IMG:
    mt = "image/jpeg" if fn.endswith(".jpg") else "image/png"
    prop = ' properties="cover-image"' if fn == "cover.jpg" else ""
    man.append(f'<item id="img-{fn.replace(".", "-")}" href="images/{fn}" media-type="{mt}"{prop}/>')
spine = ['<itemref idref="cover"/>']
for n, f in enumerate(FILES):
    man.append(f'<item id="{f["name"][:-6]}" href="text/{f["name"]}" media-type="application/xhtml+xml"/>')
    spine.append(f'<itemref idref="{f["name"][:-6]}"/>')
    if n == 1: pass
# put the contents page after the title/copyright file
spine.insert(2, '<itemref idref="nav"/>')
import uuid
BOOK_ID = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:isbn:0199263116#reflowable-conversion"))
def file_as(a):
    parts = a.split(" "); return parts[-1] + ", " + " ".join(parts[:-1])
creators = "\n".join(f'<dc:creator id="cr{i}">{esc(a)}</dc:creator>\n<meta refines="#cr{i}" property="role" scheme="marc:relators">trl</meta>\n<meta refines="#cr{i}" property="file-as">{esc(file_as(a))}</meta>\n<meta refines="#cr{i}" property="display-seq">{i + 1}</meta>' for i, a in enumerate(AUTHORS))
OPF = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en-GB" prefix="ibooks: http://vocabulary.itunes.apple.com/rdf/ibooks/vocabulary-extensions-1.0/">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{BOOK_ID}</dc:identifier>
<dc:title id="t1">{TITLE}</dc:title>
<meta refines="#t1" property="title-type">main</meta>
<meta refines="#t1" property="file-as">Literature of Ancient Sumer, The</meta>
<dc:subject>Sumerian literature</dc:subject>
<dc:subject>Sumerian literature — Translations into English</dc:subject>
<dc:type>Text</dc:type>
{creators}
<dc:language>en-GB</dc:language>
<dc:publisher>Oxford University Press</dc:publisher>
<dc:date>2004</dc:date>
<dc:source id="src">urn:isbn:0199263116</dc:source>
<meta property="dcterms:modified">{now}</meta>
<meta property="pageBreakSource">urn:isbn:0199263116</meta>
<meta property="ibooks:specified-fonts">true</meta>
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual,visual</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">tableOfContents</meta>
<meta property="schema:accessibilityFeature">readingOrder</meta>
<meta property="schema:accessibilityFeature">alternativeText</meta>
<meta property="schema:accessibilityFeature">pageBreakMarkers</meta>
<meta property="schema:accessibilityFeature">pageNavigation</meta>
<meta property="schema:accessibilityFeature">displayTransformability</meta>
<meta property="schema:accessibilityFeature">ARIA</meta>
<meta property="schema:accessibilityFeature">index</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Reflowable text with heading navigation, print page markers, linked footnotes, table markup and captions for all illustrations. The illustrations are photographs, drawings and two maps; each has a caption and the maps list their place names in the alternative text.</meta>
<meta name="cover" content="img-cover-jpg"/>
</metadata>
<manifest>
{chr(10).join(man)}
</manifest>
<spine toc="ncx">
{chr(10).join(spine)}
</spine>
</package>
"""
ncx_pts = []; order = 0
def ncx_tree():
    global order
    out = []; level = 1; open_pt = 0
    for lv, title, href in toc:
        if lv <= level:
            for _ in range(level - lv + 1):
                if open_pt: out.append("</navPoint>"); open_pt -= 1
        order += 1
        out.append(f'<navPoint id="np{order}" playOrder="{order}"><navLabel><text>{esc(title)}</text></navLabel><content src="text/{href}"/>')
        open_pt += 1; level = lv
    out.extend(["</navPoint>"] * open_pt)
    return "\n".join(out)
NCX = f"""<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="en-GB">
<head><meta name="dtb:uid" content="{BOOK_ID}"/><meta name="dtb:depth" content="2"/><meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>
<docTitle><text>{TITLE}</text></docTitle>
<navMap>
{ncx_tree()}
</navMap>
</ncx>
"""
with zipfile.ZipFile(OUT, "w") as z:
    z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
    def w(name, data):
        z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    w("META-INF/container.xml", '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>\n')
    w("OEBPS/content.opf", OPF); w("OEBPS/nav.xhtml", NAV); w("OEBPS/toc.ncx", NCX); w("OEBPS/style.css", CSS)
    w("OEBPS/text/cover.xhtml", COVER)
    for name, d in docs.items(): w("OEBPS/text/" + name, d)
    for fn, data in IMG.items(): z.writestr("OEBPS/images/" + fn, data, compress_type=zipfile.ZIP_STORED)

# ---------------------------------------------------------------- report
kinds = collections.Counter(b["t"] + ":" + str(b.get("cls", b.get("kind", ""))) for b in BLOCKS)
log("BLOCK KINDS", dict(kinds))
log("TEXT OBJECTS WITH LETTERS OUT OF ORDER", ORDER_BAD[0])
log("FIGURES WITHOUT A WRITTEN DESCRIPTION", MISSING_ALT)
log("LANGUAGE TAGS", len(LANGLOG), collections.Counter(x[0] for x in LANGLOG)); [log("   ", x) for x in LANGLOG]
log("COMPOSITION LINKS MISSED", len(MISSED_LINKS), sorted(set(MISSED_LINKS)))
log("FILES", len(FILES), "FOOTNOTES", len(FOOT), "IMAGES", len(IMG))
log("HYPHEN RULE COUNTS", collections.Counter((r, k) for (r, k, a, b), n in HYLOG.items() for _ in range(n)))
for (r, k, a, b), n in sorted(HYLOG.items()):
    if r >= 3: log(f"  HY rule{r} {'keep' if k else 'join'}: {a}-|{b} x{n}")
leads = collections.Counter(re.sub(r"\d", "9", b["lead"]) for b in BLOCKS if b["t"] == "num")
log("LEAD PATTERNS", dict(leads))
LOG.close()
print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "wrote", OUT, os.path.getsize(OUT), "bytes;", len(FILES), "sections,", len(IMG), "images,", len(FOOT), "footnotes")
print(dict(kinds))
