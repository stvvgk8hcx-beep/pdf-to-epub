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
"""Pre-scan: how hard will this PDF be to convert well? 0 is easy, 100 is very hard. Every point is explained."""
import os, re, statistics, collections, tempfile, datetime
import pymupdf
from . import ocr

def scan(pdf, sample=10, log=print):
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(pdf); n = len(doc)
    from . import glyphnames
    glyphnames.apply(doc)                                   # the converter reads Greek from the font's glyph names; count the same way
    idx = sorted(set(int(k * (n - 1) / max(1, sample - 1)) for k in range(sample))) if n > 1 else [0]
    idx = [i for i in idx if 0 < i < n - 1] or idx          # covers tell us little
    parts = []                                              # (points, what, detail)
    texts = {i: doc[i].get_text() for i in idx}
    with_text = [i for i in idx if len(texts[i].strip()) > 80]
    scanned = len(with_text) * 2 <= len(idx)
    if scanned:
        parts.append((30, "no text layer", "the pages are pictures, so every word has to come from OCR"))
        widths = []
        for i in idx:
            ims = doc[i].get_images()
            if ims:
                e = doc.extract_image(ims[0][0]); widths.append(e["width"] / max(1e-6, doc[i].rect.width / 72))
        dpi = statistics.median(widths) if widths else 0
        # a PDF made from photos often records a wrong page size, so judge by pixels across the page as well
        px = statistics.median([doc.extract_image(doc[i].get_images()[0][0])["width"] for i in idx if doc[i].get_images()] or [0])
        if px and px < 900: parts.append((15, "low resolution", f"about {px:.0f} pixels across a page; 1500 or more reads much better"))
        elif px and px < 1400: parts.append((7, "modest resolution", f"about {px:.0f} pixels across a page"))
        if ocr.have_tesseract():
            from .core import Hyphenator
            from . import vote
            H = Hyphenator(); confs = []; dis = tot = unknown = words = 0; legacy = ocr.legacy_dir(); short = 0
            with tempfile.TemporaryDirectory() as td:
                for i in idx:
                    png = os.path.join(td, f"{i}.png"); ocr.render(doc, i, png); ocr.recognise(png, os.path.join(td, str(i)), "eng", legacy)
                    A = ocr.read_tsv(os.path.join(td, f"{i}.tsv"), i); B = ocr.read_hocr(os.path.join(td, f"{i}.legacy.hocr"), i) if legacy else []
                    ws = [w for l in A for w in l["words"]]; confs += [w["c"] for w in ws]
                    for w in ws:
                        for p in re.findall(r"[^\W\d_]{4,}", w["t"]):
                            words += 1; unknown += not H.in_en(p)
                    if B:
                        import difflib
                        a = [vote.norm(w["t"]) for w in ws]; b = [vote.norm(w["t"]) for l in B for w in l["words"]]
                        m = sum(x.size for x in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()); tot += len(a); dis += len(a) - m
                    if A:
                        R = max(l["x1"] for l in A); L = min(l["x0"] for l in A)
                        short += sum(1 for l in A if l["x1"] - l["x0"] < 0.6 * (R - L)) / len(A)
            conf = statistics.mean(confs) if confs else 0
            parts.append((round(min(25, max(0, (96 - conf) * 2.5))), "OCR confidence", f"mean word confidence {conf:.0f} of 100 on {len(idx)} sample pages"))
            if tot: parts.append((round(min(15, dis / tot * 300)), "OCR engines disagree", f"two engines differ on {dis / tot * 100:.1f}% of words"))
            else: parts.append((5, "one OCR engine only", "no legacy model installed, so there is no second reading to compare"))
            if words: parts.append((round(min(10, max(0, unknown / words - 0.08) * 60)), "unusual words", f"{unknown / words * 100:.0f}% of longer words are not in the English word list (names, other languages, or misreadings)"))
            parts.append((round(min(8, short / len(idx) * 12)), "short lines", f"{short / len(idx) * 100:.0f}% of lines are much shorter than the page (verse, lists, tables or notes)"))
        else: parts.append((20, "Tesseract not installed", "cannot read this PDF at all until it is installed"))
    else:
        chars = "".join(texts.values())
        # broken font characters are counted over the whole book, the same way the converter counts them, not on the sample pages only
        from .core import is_unmapped
        from . import fontmap
        bad = seen = bad_pages = known = 0
        for p in doc:
            k = 0
            for blk in p.get_text("dict")["blocks"]:
                for l in blk.get("lines", []):
                    for sp in l["spans"]:
                        for c in sp["text"]:
                            if c.isspace(): continue
                            seen += 1
                            if is_unmapped(c):
                                if fontmap.fix(c, sp["font"]): known += 1      # old-style digits and small capitals of an expert font: the converter has their table
                                else: k += 1
            bad += k; bad_pages += k > 0
        r = bad / max(1, seen)
        if r > 0.002: parts.append((50, "characters with no meaning", f"{bad} characters ({r * 100:.2f}%) on {bad_pages} of {n} pages have no real character in the PDF; the converter will fail this book until its fonts have a mapping table"))
        elif bad: parts.append((round(min(20, 10 + bad_pages / n * 60)), "characters with no meaning", f"{bad} characters on {bad_pages} of {n} pages have no real character in the PDF (broken fonts); they will be shown as a marker and the pages listed"))
        if known: parts.append((min(6, 2 + known // 4000), "expert fonts", f"{known} old-style digits and small capitals are stored as private characters; the converter gives them their real letters from the published table"))
        fonts = collections.Counter(); sizes = collections.Counter(); spaces = letters = 0; multi = 0; short = 0; small = 0; lines_n = 0; imgs = 0
        for i in idx:
            d = doc[i].get_text("dict"); xs = []
            for b in d["blocks"]:
                if b["type"] == 1: imgs += 1
                for l in b.get("lines", []):
                    t = "".join(s["text"] for s in l["spans"])
                    if not t.strip(): continue
                    lines_n += 1; xs.append((l["bbox"][0], l["bbox"][2]))
                    for s in l["spans"]: fonts[s["font"]] += len(s["text"]); sizes[round(s["size"])] += len(s["text"])
            t = texts[i]; spaces += t.count(" "); letters += sum(c.isalpha() for c in t)
            if xs:
                L = min(a for a, b in xs); R = max(b for a, b in xs); mid = (L + R) / 2
                left = sum(1 for a, b in xs if b < mid); right = sum(1 for a, b in xs if a > mid)
                if left > 8 and right > 8: multi += 1
                short += sum(1 for a, b in xs if b - a < 0.6 * (R - L)) / len(xs)
        from .core import Hyphenator
        H = Hyphenator(); lw = re.findall(r"[^\W\d_]{4,}", chars); unk = sum(1 for w in lw if not H.in_en(w)) / max(1, len(lw))
        if unk > 0.08: parts.append((round(min(15, (unk - 0.08) * 80)), "unusual words", f"{unk * 100:.0f}% of longer words are not in the English word list (names, other languages, run-together or broken words)"))
        body = sizes.most_common(1)[0][0] if sizes else 10
        small = sum(v for k, v in sizes.items() if k <= body - 2) / max(1, sum(sizes.values()))
        if letters and spaces / letters < 0.12: parts.append((15, "missing spaces", "words run together in the text layer; spaces must be rebuilt from letter positions"))
        if letters and spaces / letters > 0.30: parts.append((10, "extra spaces", "the text layer has spaces inside words"))
        if multi: parts.append((round(min(15, multi / len(idx) * 30)), "columns", f"{multi} of {len(idx)} sample pages have text in two columns"))
        parts.append((round(min(10, short / len(idx) * 14)), "short lines", f"{short / len(idx) * 100:.0f}% of lines are much shorter than the page (verse, lists, tables or notes)"))
        if small > 0.03: parts.append((round(min(8, small * 40)), "small type", f"{small * 100:.0f}% of the text is in small type (footnotes or captions to link)"))
        if len(fonts) > 8: parts.append((min(8, len(fonts) - 8), "many fonts", f"{len(fonts)} fonts on the sample pages"))
        if imgs: parts.append((min(6, imgs), "pictures", f"{imgs} pictures on the sample pages need descriptions"))
        if not doc.get_toc(): parts.append((4, "no outline", "chapters must be found from the page layout"))
    parts = [p for p in parts if p[0] > 0]
    score = min(100, sum(p[0] for p in parts))
    band = "easy" if score < 25 else "moderate" if score < 50 else "hard" if score < 75 else "very hard"
    advice = {"easy": "Convert and spot-check a few pages.", "moderate": "Convert, then read the review report.", "hard": "Convert, read the whole review report, and compare several pages with the PDF.",
              "very hard": "Expect errors. Check every flagged word and read the EPUB against the PDF before relying on it."}[band]
    if not scanned: advice = {"easy": "Convert and compare a few pages with the PDF.", "moderate": "Convert, then compare a few pages of each kind (verse, notes, tables) with the PDF.",
                              "hard": "Convert, then compare many pages with the PDF. Expect layout faults.", "very hard": "Expect faults. Read the EPUB against the PDF before relying on it."}[band]
    log(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} difficulty {score}/100 ({band}) for {os.path.basename(pdf)}: {n} pages, {'scanned' if scanned else 'text layer'}")
    for pts, what, detail in sorted(parts, reverse=True): log(f"    +{pts:<3} {what}: {detail}")
    log(f"    {advice}")
    return dict(score=score, band=band, scanned=scanned, pages=n, parts=parts, advice=advice)
