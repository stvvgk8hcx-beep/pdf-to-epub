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
"""Convert the Yale 'Enheduana' PDF to a reflowable, accessible EPUB 3.
Profile for the 2023 Yale University Press edition (ISBN 978-0-300-26417-3).
Run through the command line:  python -m pdf2epub convert enheduana INPUT.pdf OUTPUT.epub
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import *
from PIL import Image
from langtag import tag_runs, LOG as LANGLOG
from typo import typo

SRC, OUT, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(WORK, exist_ok=True)
LOG = open(os.path.join(WORK, "enheduana.log"), "w")
def log(*a): print(*a, file=LOG)
pymupdf.TOOLS.mupdf_display_errors(False)
doc = pymupdf.open(SRC)
NP = doc.page_count
WIDTH, INDENT = 274.3, 14.0
HY = Hyphenator()

# ---------------------------------------------------------------- chapters from the PDF outline
KINDS = {"introduction": "prose", "poems": "part", "essays": "part", "chronology": "chron", "glossary": "gloss", "notes": "notes",
         "bibliography": "biblio", "acknowledgments": "prose", "index": "index"}
def slug(t): return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()).strip("-")
CHAP = {}   # start idx -> dict
part = None
for lvl, title, pno in doc.get_toc():
    if title in ("Cover", "Half Title", "Title Page", "Copyright Page", "Contents") or (lvl == 2 and len(title) == 1): continue
    kind = KINDS.get(title.lower())
    if kind is None: kind = "poem" if part == "poems" else "prose"
    if kind == "part": part = title.lower()
    elif lvl == 1: part = None
    disp = title.title() if title.isupper() else title
    CHAP[pno - 1] = dict(level=lvl, title=disp, kind=kind, key=slug(disp))
SKIP = {0, 1, 2, 3, 5, 6}

# ---------------------------------------------------------------- characters -> runs
def letter_gap(chars):
    """Typical gap between neighbouring letters of a line (negative when the type is set tight)."""
    gl = []; prev = None; spaced = False
    for c in chars:
        if not c.c.strip(): spaced = True; continue
        if prev is not None and not spaced: gl.append((c.x0 - prev.x1) / max(c.size, prev.size))
        prev = c; spaced = False
    return statistics.median(gl) if len(gl) > 3 else 0.0

def clean_chars(chars):
    """Drop the phantom spaces this PDF stores inside ligatures and letter-spaced words.
    A real space opens a visible gap, measured against the line's own letter spacing; a phantom one does not."""
    med = letter_gap(chars)
    out = []
    for i, c in enumerate(chars):
        if not c.c.strip():
            prev = next((d for d in reversed(chars[:i]) if d.c.strip()), None)
            nxt = next((d for d in chars[i + 1:] if d.c.strip()), None)
            if prev is not None and nxt is not None and (nxt.x0 - prev.x1) / max(prev.size, nxt.size) - med < 0.07: continue
        out.append(c)
    return out

def runs_of(chars, size, base):
    chars = clean_chars(chars)
    out = []; prev = None
    med = letter_gap(chars)
    thr = med + 0.16
    sg = []
    for i, c in enumerate(chars):
        if c.c.strip(): continue
        a = next((d for d in reversed(chars[:i]) if d.c.strip()), None); b = next((d for d in chars[i + 1:] if d.c.strip()), None)
        if a is not None and b is not None: sg.append((b.x0 - a.x1) / max(a.size, b.size) - med)
    if len(sg) >= 3: thr = med + min(0.16, max(0.07, 0.6 * min(sg)))
    for ch in chars:
        c = LIG.get(ch.c, ch.c)
        st = set()
        f = ch.font
        if "Italic" in f: st.add("i")
        if "SemiBold" in f or "Medium" in f: st.add("b")
        if ch.c.strip() and ch.size < size * 0.8:
            if ch.oy < base - 1.5: st.add("fn" if ch.c.isdigit() else "sup")
            elif ch.oy > base + 0.6: st.add("sub")
        if prev is not None and ch.c.strip() and prev.c.strip():
            gap = (ch.x0 - prev.x1) / max(ch.size, prev.size)
            closing = ch.c in ".,;:!?)’”]" and gap < 0.16 + max(med, 0)     # a small kern before closing punctuation is not a space
            if gap > thr and not closing and not (st & {"fn", "sup", "sub"}): out.append([" ", frozenset()])
        st = frozenset(st) if c.strip() else frozenset()
        if out and out[-1][1] == st: out[-1][0] += c
        else: out.append([c, st])
        if ch.c.strip(): prev = ch
    return tidy(out)

def smart_word(w, force=False):
    lw = w.lower()
    c1, c2 = lw.capitalize(), "-".join(p.capitalize() for p in lw.split("-"))
    cap, low, up = max(HY.freq_case[c1], HY.freq_case[c2]), HY.freq_case[lw], HY.freq_case[lw.upper()]
    if 1 < len(lw) <= 5 and up > 0 and up > low and up >= cap: return lw.upper()
    if cap >= 1 and cap > 2 * low: return c1 if HY.freq_case[c1] >= HY.freq_case[c2] else c2
    if force and low == 0 and cap == 0 and len(lw) > 2 and not HY.in_en(lw): return c1   # unknown word in a heading: a name
    return lw
def smart_case(text, force=False):
    out = WORD_RE.sub(lambda m: smart_word(m.group(0), force), text)
    out = re.sub(r"(^|[.!?] +)([^\W\d_])", lambda m: m.group(1) + m.group(2).upper(), out)
    m = re.search(r"[^\W\d_]", out)
    if m: out = out[:m.start()] + out[m.start()].upper() + out[m.start() + 1:]
    return out

# ---------------------------------------------------------------- pass 1
PAGES = {}
for i in range(NP):
    lines = [l for l in page_lines(doc[i]) if "Times" not in l.font and "Helvetica" not in l.font]
    body = [l for l in lines if 56 < l.base < 538]
    n59 = sum(1 for l in body if min(abs(l.x0 - 59), abs(l.x0 - 73)) < 0.9)
    n63 = sum(1 for l in body if min(abs(l.x0 - 63), abs(l.x0 - 77)) < 0.9)
    L = 59.0 if n59 >= n63 else 63.0
    PAGES[i] = (body, L)
    if i not in SKIP:
        for l in body: HY.feed(rtext(runs_of(l.chars, l.size, l.base)))

# ---------------------------------------------------------------- pass 2
BLOCKS = []
S = dict(cur=None, chap=None, pb=[], prev_base=None, prev_x1=None, prev_R=None, lead=False, note_key=None, note=None, sublevel=2, figs=[])
IMG = {}

def near(a, b, t=1.6): return abs(a - b) <= t
def flush():
    if S["cur"] is not None: BLOCKS.append(S["cur"]); S["cur"] = None
    if S["figs"]: BLOCKS.extend(S["figs"]); S["figs"] = []
def start(b): flush(); S["cur"] = b; return b
def take_pb():
    p = [[x, frozenset({"pb"})] for x in S["pb"]]; S["pb"] = []; return p
def add(par, runs):
    pbs = take_pb()
    if not par: par.extend(pbs); HY.append(par, runs) if par and any("pb" not in r[1] for r in par) else par.extend([list(r) for r in runs]); return
    HY.append(par, runs)
    if pbs:
        k = len(par) - len(runs); par[k:k] = pbs

def render_fig(page, rect, name):
    pm = page.get_pixmap(clip=rect, dpi=220); im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples).convert("L")
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=88, optimize=True); IMG[name] = buf.getvalue(); return name, im.size

def segment_modes(body, L, R, chap):
    """Mark each body-size line of a poem chapter as prose or verse, deciding stanza by stanza."""
    modes = {}
    segs = []; cur = []; prev = None
    for ln in body:
        is_body = 9.9 <= ln.size <= 10.6 and not is_subhead(ln, L, R) and not (ln.x0 > 310)
        if not is_body:
            if cur: segs.append(cur); cur = []
            prev = None; continue
        if prev is not None and ln.base - prev.base > 20:
            segs.append(cur); cur = []
        cur.append(ln); prev = ln
    if cur: segs.append(cur)
    nums = {round(l.base) for l in body if l.size < 8.3 and l.x0 > 310}
    body = [l for l in body if not (l.size < 8.3 and l.x0 > 310)]
    for seg in segs:
        n = len(seg); j = sum(1 for l in seg if l.x1 > R - 2.5)
        has_num = any(round(l.base) in nums or round(l.base) + 1 in nums or round(l.base) - 1 in nums for l in seg)
        if has_num: m = "verse"
        elif n >= 2 and (j >= n - 1 or j / n >= 0.6): m = "prose"
        elif n == 1 and j == 1: m = "prose"
        elif n == 1: m = "?"
        else: m = "verse"
        for l in seg: modes[id(l)] = m
    return modes

def is_subhead(ln, L, R):
    t = "".join(c.c for c in ln.chars)
    mid = (ln.x0 + ln.x1) / 2
    if not (9.9 <= ln.size <= 10.6) or not any(ch.isalpha() for ch in t) or any(ch.isupper() for ch in t): return False
    if abs(mid - (L + R) / 2) > 1.5: return False
    vis = [c for c in clean_chars(ln.chars) if c.c.strip()]
    gaps = [(b.x0 - a.x1) / ln.size for a, b in zip(vis, vis[1:]) if b.x0 - a.x1 < ln.size * 0.2]
    tracked = len(gaps) > 3 and statistics.median(gaps) > 0.04      # headings are letter-spaced small capitals
    return tracked or ln.x0 > L + 3

def process_page(idx):
    body, L = PAGES[idx]
    R = L + WIDTH
    page = doc[idx]
    lab = page.get_label()
    if re.fullmatch(r"\d+|[ivxlc]+", lab or ""): S["pb"].append(lab)
    if idx in CHAP:
        flush()
        ch = CHAP[idx]; S["chap"] = ch; S["note_key"] = None; S["note"] = None
        S["sublevel"] = ch["level"] + 1
        BLOCKS.append(dict(t="h", level=ch["level"], title=ch["title"], key=ch["key"], kind=ch["kind"], pbs=take_pb()))
        S["lead"] = ch["kind"] in ("prose", "poem")
        body = [l for l in body if l.size < 17]
    ch = S["chap"]
    kind = ch["kind"] if ch else "front"
    if kind == "part": return
    nums = {}
    rest = []
    for ln in body:
        t = "".join(c.c for c in ln.chars).strip()
        if ln.size < 8.3 and ln.x0 > 310 and re.fullmatch(r"\d+[′']?", t): nums[ln.base] = t
        else: rest.append(ln)
    body = rest
    # figures
    imgs = [pymupdf.Rect(b["bbox"]) for b in page.get_text("dict")["blocks"] if b["type"] == 1]
    fig = None
    if imgs and kind not in ("front",):
        r = imgs[0]
        for q in imgs[1:]: r |= q
        fn, size = render_fig(page, r, f"fig-{idx}.jpg")
        fig = dict(t="fig", img=fn, size=size, cap=[], y=r.y1, id=f"fig-{idx}")
    modes = segment_modes(body, L, R, ch) if kind == "poem" else {}
    if kind == "index":
        col1 = []; col2 = []
        for ln in body:
            a = [c for c in ln.chars if c.x0 < 195]; b = [c for c in ln.chars if c.x0 >= 195]
            if any(c.c.strip() for c in a): col1.append((ln.base, a, ln.size))
            if any(c.c.strip() for c in b): col2.append((ln.base, b, ln.size))
        for col, cl in ((col1, L), (col2, L + 143)):
            prev = None
            for base, chars, size in col:
                x0 = min(c.x0 for c in chars if c.c.strip())
                runs = runs_of(chars, size, base)
                cur = S["cur"]
                if x0 > cl + 8 and cur is not None and cur["t"] == "p" and cur["cls"].startswith("ix"):
                    add(cur["runs"], runs)
                else:
                    b = start(dict(t="p", cls="ix gap" if (prev is not None and base - prev > 20) else "ix", runs=[])); add(b["runs"], runs)
                prev = base
        return
    S["prev_base"] = None
    for ln in body:
        if fig is not None and ln.base > fig["y"] and fig.get("open", True):
            mid = (ln.x0 + ln.x1) / 2
            if ln.size < 9 and ln.x0 > L + 8 and abs(mid - (L + R) / 2) < 6:
                HY.append(fig["cap"], runs_of(ln.chars, ln.size, ln.base)); continue
            fig["open"] = False
            (BLOCKS.append(fig) if S["cur"] is None else S["figs"].append(fig))
        handle(ln, idx, L, R, kind, modes, nums)
        S["prev_base"], S["prev_x1"], S["prev_R"] = ln.base, ln.x1, R
    if fig is not None and fig.get("open", True):
        fig["open"] = False; (BLOCKS.append(fig) if S["cur"] is None else S["figs"].append(fig))

def num_for(nums, base):
    for b, t in nums.items():
        if abs(b - base) < 1.6: return t
    return None

def handle(ln, idx, L, R, kind, modes, nums):
    cur = S["cur"]
    gap = ln.base - S["prev_base"] if S["prev_base"] is not None else None
    runs = runs_of(ln.chars, ln.size, ln.base)
    text = rtext(runs)
    x0 = ln.x0; mid = (ln.x0 + ln.x1) / 2
    centered = x0 > L + 8 and abs(mid - (L + R) / 2) < 5 and ln.x1 < R - 8
    bodysz = 9.9 <= ln.size <= 10.6
    full_prev = S["prev_x1"] is not None and S["prev_R"] is not None and S["prev_x1"] > S["prev_R"] - 2.5
    # ---- headings inside chapters
    leadin_line = S["lead"] and near(x0, L) and ln.x1 > R - 3
    if bodysz and is_subhead(ln, L, R) and not leadin_line:
        if cur is not None and cur["t"] == "sub" and gap is not None and gap < 20:
            HY.append(cur["runs"], runs); return
        b = start(dict(t="sub", level=S["sublevel"], runs=[], pbs=take_pb(), notesec=(kind == "notes"))); b["runs"].extend(runs); S["lead"] = False; return
    if kind == "notes" and ln.size < 9 and centered and not any(c.isupper() for c in text):
        b = start(dict(t="sub", level=S["sublevel"], runs=list(runs), pbs=take_pb(), notesec=True)); return
    if cur is not None and cur["t"] == "sub":
        if cur.get("notesec"):
            t = rtext(cur["runs"]).lower().strip()
            match = [c for c in CHAP.values() if c["title"].lower() == t]
            S["note_key"] = match[0]["key"] if match else slug(t)
            cur["notekey"] = S["note_key"]; cur["target"] = match[0]["key"] if match else None
            if not match: log("NOTES SECTION WITHOUT CHAPTER:", t)
        flush(); cur = None
    # ---- front matter (copyright page): keep lines
    if kind == "front":
        if cur is None or cur["t"] != "lines": cur = start(dict(t="lines", cls="copy", lines=[]))
        cur["lines"].append(dict(runs=take_pb() + runs, indent=0, center=True, st=gap is not None and gap > 15, num=None)); return
    # ---- chronology
    if kind == "chron" and ln.size < 9:
        cells = split_cells(clean_chars(ln.chars), 9)
        if centered and len(cells) == 1 and x0 < 130:
            if cur is None or cur["t"] != "p" or cur["cls"] != "center small" or (gap or 0) > 20: cur = start(dict(t="p", cls="center small", runs=[]))
            add(cur["runs"], runs); return
        if len(cells) == 2 and min(c.x0 for c in cells[0]) < L + 3:
            b = start(dict(t="chron", date=rtext(runs_of(cells[0], ln.size, ln.base)), title=smart_case(rtext(runs_of(cells[1], ln.size, ln.base))), runs=[], pbs=take_pb())); return
        if cur is not None and cur["t"] == "chron": add(cur["runs"], runs); return
    # ---- notes
    if kind == "notes" and ln.size < 9:
        if centered and S["note"] is None and not near(x0, L + INDENT):
            if cur is None or cur["t"] != "p" or cur["cls"] != "center small": cur = start(dict(t="p", cls="center small", runs=[]))
            add(cur["runs"], runs); return
        if near(x0, L + INDENT):
            m = re.match(r"^(\d+)\. ", text)
            if m and runs and runs[0][0].startswith(m.group(0)):
                runs[0][0] = runs[0][0][len(m.group(0)):]
                b = start(dict(t="note", n=m.group(1), key=S["note_key"], paras=[[]], pbs=take_pb())); S["note"] = b
                HY.append(b["paras"][-1], tidy(runs)); return
            if cur is not None and cur["t"] == "note":
                cur["paras"].append([]); add(cur["paras"][-1], runs); return
        if near(x0, L) and cur is not None and cur["t"] == "note":
            add(cur["paras"][-1], runs); return
        log(f"NOTES: unplaced line idx {idx}: {text[:50]!r}")
    # ---- glossary / bibliography: hanging entries
    if kind in ("gloss", "biblio") and ln.size < 9:
        if centered and not near(x0, L + INDENT) and (cur is None or cur["t"] != "p" or cur["cls"] != "hang" or (gap or 0) > 20):
            if cur is None or cur["t"] != "p" or cur["cls"] != "center small": cur = start(dict(t="p", cls="center small", runs=[]))
            add(cur["runs"], runs); return
        if near(x0, L): b = start(dict(t="p", cls="hang", runs=[])); add(b["runs"], runs); return
        if cur is not None and cur["t"] == "p" and cur["cls"] == "hang": add(cur["runs"], runs); return
    # ---- quotations set in 9pt (verse or prose extracts)
    if 8.8 <= ln.size <= 9.3:
        base_x = L + INDENT
        if cur is not None and cur["t"] == "lines" and cur["cls"] == "quote" and (gap is None or gap < 20):
            if x0 > base_x + 8 and full_prev is False and cur["lines"] and gap is not None and S["prev_x1"] > R - 60:
                add(cur["lines"][-1]["runs"], runs); return
            cur["lines"].append(dict(runs=take_pb() + runs, indent=max(0, round((x0 - base_x) / 7)), center=False, st=False, num=None)); return
        if cur is not None and cur["t"] == "lines" and cur["cls"] == "quote":
            cur["lines"].append(dict(runs=take_pb() + runs, indent=max(0, round((x0 - base_x) / 7)), center=False, st=True, num=None)); return
        b = start(dict(t="lines", cls="quote", lines=[dict(runs=take_pb() + runs, indent=max(0, round((x0 - base_x) / 7)), center=False, st=False, num=None)])); return
    # ---- body text
    if bodysz:
        mode = modes.get(id(ln), "prose")
        if mode == "?":
            mode = "prose" if (cur is not None and cur["t"] == "p" and cur["cls"] in ("", "noindent") and full_prev and near(x0, L)) else "verse"
        if mode == "verse":
            num = num_for(nums, ln.base)
            if cur is None or cur["t"] != "lines" or cur["cls"] != "verse": cur = start(dict(t="lines", cls="verse", lines=[]))
            if near(x0, L + INDENT) and cur["lines"] and gap is not None and gap < 20:
                add(cur["lines"][-1]["runs"], runs)          # a long line that wrapped in print
                if num: cur["lines"][-1]["num"] = num
                return
            cur["lines"].append(dict(runs=take_pb() + runs, indent=max(0, round((x0 - L) / 7)), center=False, st=bool(cur["lines"]) and gap is not None and gap > 20, num=num))
            return
        if near(x0, L):
            if cur is not None and cur["t"] == "p" and cur["cls"] in ("", "noindent") and (gap is None or gap < 20 or full_prev):
                add(cur["runs"], runs); return
            is_lead = S["lead"] and not any(c.isupper() for c in text)
            if is_lead: runs = [[t, frozenset(st | {"lead"})] if t.strip() else [t, st] for t, st in runs]
            b = start(dict(t="p", cls="noindent", runs=[], lead=is_lead))
            S["lead"] = False; add(b["runs"], runs); return
        if near(x0, L + INDENT):
            S["lead"] = False
            b = start(dict(t="p", cls="", runs=[])); add(b["runs"], runs); return
    # ---- small text outside the special chapters (captions are handled by the caller)
    if ln.size < 9.9 and not centered:
        if near(x0, L) and cur is not None and cur["t"] == "p" and cur["cls"] in ("small", "small noindent"): add(cur["runs"], runs); return
        if near(x0, L) or near(x0, L + INDENT):
            b = start(dict(t="p", cls="small noindent" if near(x0, L) else "small", runs=[])); add(b["runs"], runs); return
    # ---- fallback: keep the line as a line
    cls = "plain" if bodysz else "plain small"
    if cur is None or cur["t"] != "lines" or cur["cls"] != cls or (gap is not None and gap > 30): cur = start(dict(t="lines", cls=cls, lines=[]))
    cur["lines"].append(dict(runs=take_pb() + runs, indent=0 if centered else max(0, round((x0 - L) / 7)), center=centered, st=bool(cur["lines"]) and gap is not None and gap > 20, num=None))
    log(f"FALLBACK LINE idx {idx} x{x0:.0f} sz{ln.size}: {text[:50]!r}")

for i in range(NP):
    if i in SKIP: continue
    process_page(i)
flush()

# ---------------------------------------------------------------- post-process
def lead_word(w, italic):
    c1 = w.capitalize(); c2 = "-".join(q.capitalize() for q in w.split("-"))
    cap, low, up = max(HY.freq_case[c1], HY.freq_case[c2]), HY.freq_case[w], HY.freq_case[w.upper()]
    best = c1 if HY.freq_case[c1] >= HY.freq_case[c2] else c2
    if w == "i": return "I"
    if 1 < len(w) <= 5 and up > 0 and up > 2 * low and up >= cap: return w.upper()
    if italic and cap >= 1 and cap >= low: return best            # an italic title word
    stems = [w] + [w[:-len(x)] for x in ("s", "es", "ed", "d", "ing", "ly") if w.endswith(x) and len(w) - len(x) >= 3] + ([w[:-3] + "y"] if w.endswith(("ies", "ied")) else []) + ([w[:-3] + "e"] if w.endswith("ing") else [])
    if any(x in HY.ENC for x in stems): return w                    # an ordinary dictionary word
    return best if (cap >= 1 and cap > 2 * low) else w             # a name
def fix_leadin(b):
    """The first line of each chapter is set in small capitals and stored in lower case: restore capitals."""
    runs = b["runs"]; first = True
    for k, (t, st) in enumerate(runs):
        if "lead" not in st: continue
        fixed = WORD_RE.sub(lambda mm: lead_word(mm.group(0), "i" in st), t)
        fixed = re.sub(r"([.!?] +)([^\W\d_])", lambda mm: mm.group(1) + mm.group(2).upper(), fixed)
        if first:
            mm = re.search(r"[^\W\d_]", fixed)
            if mm: fixed = fixed[:mm.start()] + fixed[mm.start()].upper() + fixed[mm.start() + 1:]; first = False
        nxt = next((r for r in runs[k + 1:] if "pb" not in r[1]), None)
        m = re.search(r"[^\W\d_]+$", fixed)
        if m and nxt is not None and "lead" not in nxt[1]:
            m2 = re.match(r"[^\W\d_]+", nxt[0])
            if m2: fixed = fixed[:m.start()] + lead_word(t[len(t) - len(m.group(0)):].lower() + m2.group(0), False)[:len(m.group(0))]
        runs[k][0] = fixed

for b in BLOCKS:
    if b["t"] == "p" and b.get("lead"): fix_leadin(b)
    if b["t"] == "sub":
        raw = re.sub(r"\s+", " ", rtext(b["runs"])).strip()
        b["title"] = smart_case(raw, True)
        if b.get("target"): b["title"] = next(c["title"] for c in CHAP.values() if c["key"] == b["target"])
        b["runs"] = [[b["title"], frozenset()]]

# mark non-English titles in the bibliography and notes
chap_kind = None
for b in BLOCKS:
    if b["t"] == "h": chap_kind = b["kind"]
    if b["t"] == "p" and b["cls"] == "hang" and chap_kind == "biblio": b["runs"] = tag_runs([[t, frozenset(st)] for t, st in b["runs"]])
    if b["t"] == "note": b["paras"] = [tag_runs([[t, frozenset(st)] for t, st in p]) for p in b["paras"]]
# glossary entries: the headword runs to the first full stop
def split_term(runs):
    term, rest, done = [], [], False
    for t, st in runs:
        if done or "pb" in st: (rest if done else term).append([t, st]); continue
        k = t.find(". ")
        if k < 0 and t.endswith("."): k = len(t) - 1
        if k < 0: term.append([t, st])
        else:
            term.append([t[:k + 1], st]); done = True
            if t[k + 1:].strip(): rest.append([t[k + 1:].lstrip(), st])
    return term, rest
# files: one per outline chapter (front matter first)
FILES = [dict(name="", title="Title page", key="front", blocks=[], level=1)]
for b in BLOCKS:
    if b["t"] == "h":
        FILES.append(dict(name="", title=b["title"], key=b["key"], blocks=[], level=b["level"]))
    FILES[-1]["blocks"].append(b)
for n, f in enumerate(FILES): f["name"] = f"c{n:02d}-{f['key']}.xhtml"
FILE_OF = {f["key"]: f["name"] for f in FILES}
NOTES_FILE = FILE_OF.get("notes")
HAVE_NOTE = {(b["key"], b["n"]) for b in BLOCKS if b["t"] == "note"}
REFS = collections.Counter()

TITLE = "Enheduana: The Complete Poems of the World’s First Author"
def R(runs, key=None):
    out = []
    for t, st in runs:
        if "pb" in st:
            out.append(f'<span epub:type="pagebreak" role="doc-pagebreak" id="page-{t}" aria-label="Page {t}."></span>'); continue
        s = esc(typo(t)) if "fn" not in st else esc(t)
        if "fn" in st:
            if key and (key, t) in HAVE_NOTE:
                REFS[(key, t)] += 1
                rid = f"r-{key}-{t}" + ("" if REFS[(key, t)] == 1 else f"-{REFS[(key, t)]}")
                out.append(f'<sup><a epub:type="noteref" role="doc-noteref" id="{rid}" href="{NOTES_FILE}#n-{key}-{t}">{s}</a></sup>')
            else:
                if key: log("REF WITHOUT NOTE", key, t)
                out.append(f"<sup>{s}</sup>")
            continue
        lg = next((x[5:] for x in st if x.startswith("lang:")), None)
        if lg and "i" not in st: s = f'<span lang="{lg}" xml:lang="{lg}">{s}</span>'
        if "sup" in st: s = f"<sup>{s}</sup>"
        if "sub" in st: s = f"<sub>{s}</sub>"
        if "i" in st: s = f'<i lang="{lg}" xml:lang="{lg}">{s}</i>' if lg else f"<i>{s}</i>"
        if "b" in st: s = f"<b>{s}</b>"
        if "lead" in st: s = f'<span class="leadin">{s}</span>'
        out.append(s)
    return "".join(out)

def render(b, key):
    t = b["t"]
    if t == "h":
        tag = f"h{b['level']}"
        return f'<{tag} id="top" class="chap">{R(b["pbs"])}{esc(b["title"])}</{tag}>'
    if t == "sub":
        tag = f"h{min(b['level'], 4)}"
        extra = f' id="sec-{b["notekey"]}"' if b.get("notekey") else ""
        inner = esc(b["title"])
        if b.get("target") and b["target"] in FILE_OF: inner = f'<a href="{FILE_OF[b["target"]]}#top">{inner}</a>'
        return f'<{tag} class="sub"{extra}>{R(b["pbs"])}{inner}</{tag}>'
    if t == "p" and b["cls"] == "hang" and key == "glossary":
        term, rest = split_term(b["runs"])
        pbs = [r for r in term if "pb" in r[1]]; term = [r for r in term if "pb" not in r[1]]
        return f'<div class="gl"><dt>{R(pbs)}<dfn>{R(term, key)}</dfn></dt> <dd>{R(rest, key)}</dd></div>'
    if t == "p":
        c = f' class="{b["cls"]}"' if b["cls"] else ""
        return f"<p{c}>{R(b['runs'], key)}</p>"
    if t == "lines":
        base = min([l["indent"] for l in b["lines"] if not l["center"]] or [0])
        o = [f'<div class="lines {b["cls"]}">']
        for l in b["lines"]:
            cls = ["c"] if l["center"] else ([f"in{min(l['indent'] - base, 6)}"] if l["indent"] - base else [])
            if l.get("st"): cls.append("st")
            ca = f' class="{" ".join(cls)}"' if cls else ""
            num = f' <span class="vn">{esc(l["num"])}</span>' if l.get("num") else ""
            o.append(f"<p{ca}>{R(l['runs'], key)}{num}</p>")
        o.append("</div>"); return "\n".join(o)
    if t == "chron":
        return f'<div class="chron">{R(b["pbs"])}<p class="chron-h"><span class="date">{esc(b["date"])}</span> <span class="period">{esc(b["title"])}</span></p><p class="noindent">{R(b["runs"], key)}</p></div>'
    if t == "note":
        back = FILE_OF.get(b["key"])
        lab = f'<a href="{back}#r-{b["key"]}-{b["n"]}" role="doc-backlink" aria-label="Note {b["n"]}, back to the text">{b["n"]}</a>' if back else b["n"]
        ps = [f'<p class="noindent">{R(b["pbs"])}{lab}. {R(b["paras"][0], key)}</p>'] + [f"<p>{R(p, key)}</p>" for p in b["paras"][1:]]
        return f'<div class="note" id="n-{b["key"]}-{b["n"]}" epub:type="endnote">' + "".join(ps) + "</div>"
    if t == "fig":
        w, h = b["size"]
        return f'<figure id="{b["id"]}"><img src="../images/{b["img"]}" alt="Black-and-white photograph of a round stone disk standing on its edge. A band of relief across its middle shows a line of robed figures walking towards a stepped structure at the left, where one of them pours a libation. The lower right of the disk is chipped and restored." width="{w}" height="{h}"/><figcaption>{R(b["cap"], key)}</figcaption></figure>'
    raise ValueError(t)

CSS = """
body { line-height: 1.5; margin: 0 4%; -webkit-hyphens: auto; hyphens: auto; orphans: 2; widows: 2; }
h1, h2, h3, h4 { -webkit-hyphens: none; hyphens: none; page-break-after: avoid; break-after: avoid; page-break-inside: avoid; break-inside: avoid; }
div.lines, p.ix, figcaption { -webkit-hyphens: none; hyphens: none; }
h1, h2.chap { font-size: 1.45em; font-weight: normal; text-align: center; text-transform: uppercase; letter-spacing: .12em; margin: 2em 0 1.6em; }
h2.sub, h3.sub, h4.sub { font-size: 1em; font-weight: normal; text-align: center; text-transform: uppercase; letter-spacing: .1em; margin: 1.8em 0 .9em; }
h2.sub a, h3.sub a { text-decoration: none; color: inherit; }
p, li, dd, dt, td, th, figcaption { text-align: left; }
p { margin: 0; text-indent: 1.3em; }
p.noindent, p.small.noindent { text-indent: 0; }
p.small, p.hang, p.ix, div.note, div.chron, div.lines.copy, div.lines.small { font-size: .9em; }
p.center { text-indent: 0; text-align: center; margin: .8em 0 1.4em; }
p.hang, p.ix { text-indent: -1.3em; margin: .25em 0 .25em 1.3em; }
p.ix.gap { margin-top: 1.2em; }
dl.glossary { margin: 0; font-size: .9em; }
dl.glossary div.gl { margin: .3em 0 .3em 1.3em; text-indent: -1.3em; }
dl.glossary dt, dl.glossary dd { display: inline; margin: 0; }
dl.glossary dfn { font-style: normal; }
span.leadin { font-variant: small-caps; letter-spacing: .04em; }
div.lines { margin: 1em 0; }
div.lines p { text-indent: -1.5em; padding-left: 1.5em; }
div.lines.verse p { position: relative; padding-right: 2.2em; }
div.lines.quote { margin-left: 1.3em; font-size: .93em; }
div.lines p.st { margin-top: .9em; }
div.lines p.c { text-indent: 0; padding-left: 0; text-align: center; }
div.lines p.in1 { margin-left: 1em; } div.lines p.in2 { margin-left: 2em; } div.lines p.in3 { margin-left: 3em; }
div.lines p.in4 { margin-left: 4em; } div.lines p.in5 { margin-left: 5em; } div.lines p.in6 { margin-left: 6em; }
span.vn { position: absolute; right: 0; bottom: 0; text-indent: 0; font-size: .75em; }
div.note { margin: .6em 0; }
div.chron { margin: 1em 0; }
p.chron-h { text-indent: 0; }
span.date { font-weight: bold; margin-right: .6em; }
span.period { text-transform: uppercase; letter-spacing: .08em; font-size: .92em; }
figure { margin: 1.2em 0; text-align: center; }
figure img { max-width: 100%; height: auto; }
figcaption { font-size: .9em; margin-top: .5em; }
div.titlepage { text-align: center; }
div.titlepage p { text-indent: 0; text-align: center; }
p.tp-sub { margin: 1em 0 2em; letter-spacing: .08em; text-transform: uppercase; }
p.tp-author { font-size: 1.2em; letter-spacing: .1em; text-transform: uppercase; margin-bottom: 3em; }
nav ol { list-style: none; padding-left: 1.2em; } nav > ol { padding-left: 0; } nav li { margin: .3em 0; }
div.cover { text-align: center; margin: 0; } div.cover img { max-width: 100%; max-height: 100%; }
"""

# cover and frontispiece
def page_image(idx, name, gray=False):
    pm = doc[idx].get_pixmap(dpi=200); im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
    if gray: im = im.convert("L")
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=88, optimize=True); IMG[name] = buf.getvalue(); return im.size
cw, chh = page_image(0, "cover.jpg")
fr = [pymupdf.Rect(b["bbox"]) for b in doc[2].get_text("dict")["blocks"] if b["type"] == 1]
front_html = ""
if fr:
    fn, (fw, fh) = render_fig(doc[2], fr[0], "frontispiece.jpg")
    front_html = f'<figure id="frontispiece"><img src="../images/{fn}" alt="Frontispiece: photograph of a rectangular clay tablet, densely covered with small cuneiform signs in two columns, with a crack running diagonally across its lower half. Its source is given on the copyright page that follows." width="{fw}" height="{fh}"/></figure>'

docs = []
for f in FILES:
    parts = [render(b, f["key"]) for b in f["blocks"]]
    if f["key"] == "front":
        tp = f'<div class="titlepage"><h1>Enheduana</h1><p class="tp-sub">The Complete Poems of the World’s First Author</p><p class="tp-author">Sophus Helle</p><p>Yale University Press</p><p>New Haven &amp; London</p></div>\n{front_html}\n'
        body = tp + "\n".join(parts)
    else: body = "\n".join(parts)
    kind = next((b["kind"] for b in f["blocks"] if b["t"] == "h"), "front")
    sem = {"front": ("titlepage", None), "part": ("part", "doc-part"), "poem": ("chapter", "doc-chapter"), "chron": ("appendix", "doc-appendix"),
           "gloss": ("glossary", "doc-glossary"), "notes": ("endnotes", "doc-endnotes"), "biblio": ("bibliography", "doc-bibliography"), "index": ("index", "doc-index")}.get(kind)
    if sem is None:
        sem = {"introduction": ("introduction", "doc-introduction"), "acknowledgments": ("acknowledgments", "doc-acknowledgments")}.get(f["key"], ("chapter", "doc-chapter"))
    if kind == "gloss":
        a, z = body.find('<div class="gl">'), body.rfind("</div>") + 6
        if a >= 0: body = body[:a] + '<dl class="glossary">\n' + body[a:z] + "\n</dl>" + body[z:]
    lab = ' aria-labelledby="top"' if kind != "front" else ' aria-label="Title page and copyright"'
    body = f'<section epub:type="{sem[0]}"' + (f' role="{sem[1]}"' if sem[1] else "") + lab + f'>\n{body}\n</section>'
    docs.append([f["name"], f["title"], XHEAD.format(title=esc(f["title"]), css="../style.css", lang="en-US") + f"<body>\n{body}\n</body>\n</html>\n"])

# page anchors, index links
PAGE_FILE = {}
for name, title, d in docs:
    for m in re.finditer(r'id="page-([^"]+)"', d): PAGE_FILE[m.group(1)] = name
def link_index(d):
    def para(m):
        def one(n):
            lab = n.group(1)
            if lab in PAGE_FILE: return f'<a href="{PAGE_FILE[lab]}#page-{lab}">{lab}</a>'
            return lab
        parts = re.split(r"(<[^>]+>)", m.group(0))
        for k in range(0, len(parts), 2):
            parts[k] = re.sub(r"(?<=[ ,–;])(\d{1,3}|[ivxl]{1,6})(?=(?:[–,;.n ]|$))", one, parts[k] + "\0").rstrip("\0") if False else re.sub(r"(?<=[ ,–;])(\d{1,3}|[ivxl]{1,6})(?=[–,;.n ]|$)", one, parts[k])
        return "".join(parts)
    return re.sub(r'<p class="ix[^"]*">.*?</p>', para, d, flags=re.S)
for dd in docs:
    if dd[0] == FILE_OF.get("index"): dd[2] = link_index(dd[2])

toc = []
for f in FILES:
    if f["key"] == "front": toc.append((1, "Title page", f["name"])); continue
    toc.append((f["level"], f["title"], f["name"] + "#top"))
pages = []
for name, title, d in docs:
    for m in re.finditer(r'id="page-([^"]+)"', d): pages.append((m.group(1), f"{name}#page-{m.group(1)}"))
import uuid
meta = dict(title=TITLE, title_sort="Enheduana: The Complete Poems of the World’s First Author", authors=[("Sophus Helle", "Helle, Sophus", "aut")], publisher="Yale University Press", date="2023",
            id="urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:isbn:9780300264173#reflowable-conversion")), source="urn:isbn:9780300264173", lang="en-US",
            subjects=["Enheduanna", "Sumerian poetry — Translations into English", "Hymns, Sumerian"],
            landmarks=[("glossary", FILE_OF["glossary"], "Glossary"), ("endnotes", FILE_OF["notes"], "Notes"), ("bibliography", FILE_OF["bibliography"], "Bibliography"), ("index", FILE_OF["index"], "Index")],
            cover_alt="Book cover. A necklace of gold leaf-shaped pendants strung on blue and red beads lies in a curve on a pale grey background, beside the words: the complete poems of Enheduana, the world’s first author. The author’s name, Sophus Helle, is at the lower right.")
summary = ("Reflowable text with heading navigation, print page markers, verse set line by line with the original line numbers, "
           "endnotes linked in both directions, and an index linked to the print page markers. One photograph and a frontispiece, both described in text.")
write_epub(OUT, meta, CSS, [tuple(d) for d in docs], IMG, toc, pages, ("cover.jpg", cw, chh), FILE_OF["introduction"], summary)

json.dump(BLOCKS, open(os.path.join(WORK, "enh_blocks.json"), "w"), ensure_ascii=False, default=lambda o: sorted(o) if isinstance(o, (set, frozenset)) else str(o))
kinds = collections.Counter(b["t"] + ":" + str(b.get("cls", "")) for b in BLOCKS)
log("BLOCKS", dict(kinds))
log("LANGUAGE TAGS", len(LANGLOG), collections.Counter(x[0] for x in LANGLOG)); [log("   ", x) for x in LANGLOG]
log("TEXT OBJECTS WITH LETTERS OUT OF ORDER", ORDER_BAD[0])
log("NOTES", len(HAVE_NOTE), "REFS LINKED", len(REFS), "notes never referenced:", sorted(HAVE_NOTE - set(REFS))[:40])
log("HYPHEN RULES", collections.Counter((r, k) for (r, k, a, b), n in HY.log.items() for _ in range(n)))
for (r, k, a, b), n in sorted(HY.log.items()):
    if r >= 3: log(f"  HY rule{r} {'keep' if k else 'join'}: {a}-|{b} x{n}")
LOG.close()
print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "wrote", OUT, os.path.getsize(OUT), "bytes;", len(FILES), "sections;", dict(kinds))
