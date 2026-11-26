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
"""Scanned pages: render, run Tesseract (two engines when the legacy model is installed), read words with positions."""
import os, re, csv, html, subprocess, shutil, statistics
import pymupdf

def tesseract_cmd():
    """Tesseract on PATH, or in the folders the Windows installer uses (it does not add itself to PATH)."""
    p = shutil.which("tesseract")
    if p: return p
    for d in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if d and os.path.exists(os.path.join(d, "Tesseract-OCR", "tesseract.exe")): return os.path.join(d, "Tesseract-OCR", "tesseract.exe")
    return None

def have_tesseract(): return tesseract_cmd() is not None

def legacy_dir():
    """Folder holding an eng.traineddata that still contains the legacy engine (from the tessdata repository), or None."""
    for d in (os.environ.get("PDF2EPUB_LEGACY_TESSDATA"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "tessdata-legacy")):
        if d and os.path.exists(os.path.join(d, "eng.traineddata")): return d
    return None

def render(doc, i, out_png, target_width=2000):
    """Page as a grey image about 2000 px wide. A page that is one scanned picture is taken at its own resolution and enlarged."""
    from PIL import Image
    import io
    page = doc[i]; ims = page.get_images()
    if len(ims) == 1 and not page.get_text().strip():
        e = doc.extract_image(ims[0][0]); im = Image.open(io.BytesIO(e["image"])).convert("L"); src_w = im.width
    else:
        pm = page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY); im = Image.frombytes("L", (pm.width, pm.height), pm.samples); src_w = pm.width
    k = max(1, round(target_width / im.width))
    if k > 1: im = im.resize((im.width * k, im.height * k), Image.LANCZOS)
    im.save(out_png)
    return dict(scale=k, source_width=src_w, width=im.width, height=im.height, inches=page.rect.width / 72)

def _run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode

def recognise(png, base, lang="eng", legacy=None):
    """Writes base.tsv (LSTM engine) and, when a legacy model is given, base.legacy.hocr. Skips work already done."""
    if not os.path.exists(base + ".tsv"):
        _run([tesseract_cmd(), png, base, "--psm", "4", "--dpi", "450", "-l", lang, "-c", "tessedit_create_tsv=1"])
    if legacy and not os.path.exists(base + ".legacy.hocr"):
        _run([tesseract_cmd(), png, base + ".legacy", "--psm", "4", "--dpi", "450", "--oem", "0", "--tessdata-dir", legacy, "-l", lang, "-c", "tessedit_create_hocr=1"])

def _line(ws, page):
    ws.sort(key=lambda w: w["x"]); bs = sorted(w["y"] + w["h"] for w in ws); hs = sorted(w["h"] for w in ws)
    return dict(words=ws, x0=ws[0]["x"], x1=ws[-1]["x"] + ws[-1]["w"], y=min(w["y"] for w in ws), yb=bs[len(bs) // 2], h=hs[len(hs) // 2], page=page)

def read_tsv(path, page):
    lines = {}
    if not os.path.exists(path): return []
    for r in csv.DictReader(open(path, encoding="utf8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] != "5" or not r["text"].strip(): continue
        k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
        lines.setdefault(k, []).append(dict(t=r["text"], x=int(r["left"]), y=int(r["top"]), w=int(r["width"]), h=int(r["height"]), c=float(r["conf"])))
    return sorted((_line(ws, page) for ws in lines.values()), key=lambda l: l["yb"])

def read_hocr(path, page):
    if not os.path.exists(path): return []
    s = open(path, encoding="utf8").read(); out = []
    for m in re.finditer(r"<span class='ocr_(?:line|header|textfloat|caption)'[^>]*>(.*?)\n\s*</span>", s, re.S):
        ws = []
        for w in re.finditer(r"<span class='ocrx_word'[^>]*title='bbox (\d+) (\d+) (\d+) (\d+); x_wconf (\d+)[^']*'[^>]*>(.*?)</span>", m.group(1), re.S):
            t = html.unescape(re.sub(r"<[^>]+>", "", w.group(6)))
            if t.strip(): ws.append(dict(t=t, x=int(w.group(1)), y=int(w.group(2)), w=int(w.group(3)) - int(w.group(1)), h=int(w.group(4)) - int(w.group(2)), c=float(w.group(5))))
        if ws: out.append(_line(ws, page))
    return sorted(out, key=lambda l: l["yb"])

_arr = {}
def slant(png, w):
    """Lean of a word's strokes: about 0 for upright type, 0.15 to 0.35 for italic. None when the word is too small to tell."""
    import numpy as np
    from PIL import Image
    if png not in _arr:
        _arr.clear(); _arr[png] = np.asarray(Image.open(png).convert("L"), dtype=np.float32)
    a = _arr[png]; pad = int(w["h"] * 0.5)
    c = a[max(0, w["y"]):w["y"] + w["h"], max(0, w["x"] - pad):min(a.shape[1], w["x"] + w["w"] + pad)]
    if c.size == 0 or c.shape[0] < 12: return None
    ink = (c < (c.min() + c.max()) / 2).astype(np.float32)
    if ink.sum() < 40: return None
    Hh, W = ink.shape; ys = np.arange(Hh)[:, None]; xs = np.arange(W)[None, :]; best = (None, -1)
    for k in range(-2, 9):
        s = k * 0.05; sh = np.round(xs + (ys - Hh / 2) * s).astype(int); ok = (sh >= 0) & (sh < W)
        prof = np.zeros(W, dtype=np.float32)
        np.add.at(prof, sh[ok], ink[np.broadcast_to(ys, sh.shape)[ok], np.broadcast_to(xs, sh.shape)[ok]])
        v = float((prof ** 2).sum())
        if v > best[1]: best = (s, v)
    return best[0]

def mark_italics(line, png):
    ws = line["words"]; it = []
    for w in ws:
        w["sl"] = slant(png, w); core = re.sub(r"[\W\d_]", "", w["t"])
        it.append(None if (w["sl"] is None or len(core) < 3) else (0.15 <= w["sl"] <= 0.35))
    for k, w in enumerate(ws):       # short words follow their neighbours
        if it[k] is None:
            core = re.sub(r"[\W_]", "", w["t"]); s = w["sl"] or 0
            nb = [it[j] for j in (k - 1, k + 1) if 0 <= j < len(ws) and it[j] is not None]
            it[k] = bool(core) and not core.isdigit() and ((bool(nb) and all(nb) and s >= 0.1) or (any(nb) and 0.15 <= s <= 0.35))
    for w, v in zip(ws, it): w["italic"] = bool(v)
