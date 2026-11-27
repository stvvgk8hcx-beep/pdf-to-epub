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
"""Review report: every word the automatic rules could not settle, with a picture of it, for a person to check."""
import io, base64, html, os, csv

def write(flags, pngs, out_html, out_csv, res):
    from PIL import Image
    rows = []; cache = {}
    for n, f in enumerate(sorted((f for f in flags if f["prio"] <= 2), key=lambda f: (f["prio"], f["page"], f["y"], f["x"]))):
        p = f["page"]
        if p not in cache: cache.clear(); cache[p] = Image.open(pngs[p])
        im = cache[p]; pad = 260
        c = im.crop((max(0, f["x"] - pad), max(0, f["y"] - 14), min(im.width, f["x"] + f["w"] + pad), min(im.height, f["y"] + f["h"] + 14)))
        if c.width > 900: c = c.resize((900, max(1, int(c.height * 900 / c.width))))
        b = io.BytesIO(); c.save(b, "PNG"); src = base64.b64encode(b.getvalue()).decode()
        e = lambda s: html.escape(s or "—")
        rows.append(f'<tr><td>{n + 1}</td><td>{p + 1}</td><td>{"HIGH" if f["prio"] == 1 else "check"}</td><td>{html.escape(f["why"])}</td><td><img alt="picture of the word on the page" src="data:image/png;base64,{src}"/></td><td>{e(f["a"])}</td><td>{e(f["b"])}</td><td><b>{e(f["chosen"])}</b></td></tr>')
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"/><title>Review report</title>
<style>body{{font-family:sans-serif;margin:1em}}table{{border-collapse:collapse}}td,th{{border:1px solid #999;padding:4px 8px;vertical-align:middle}}img{{max-width:520px}}</style></head><body>
<h1>Review report</h1>
<p>Made {res['when']} from {html.escape(res['pdf'])}. {res['words']} words, {len(rows)} to check.</p>
<p>Each row is a word the two OCR readings disagreed on, or that looked wrong. <b>Used</b> is what went into the EPUB. If it is wrong, add a line to
<code>corrections.csv</code> (page, find, replace) and run the conversion again with <code>--corrections corrections.csv</code>. Use <code>*</code> as the page to fix a word everywhere.</p>
<table><tr><th>#</th><th>PDF page</th><th>Priority</th><th>Why</th><th>On the page</th><th>Reading 1</th><th>Reading 2</th><th>Used</th></tr>
{chr(10).join(rows)}
</table></body></html>"""
    open(out_html, "w", encoding="utf8").write(page)
    if not os.path.exists(out_csv):
        with open(out_csv, "w", encoding="utf8", newline="") as fh: csv.writer(fh).writerow(["page", "find", "replace"])

def write_pages(doc, res, differ, out_html, limit=200):
    """Review report for a PDF with a text layer: the tool's checks, then every page it wants looked at, with a small picture
    of the page, the reasons, and the words on which the PDF's text and a fresh reading of the picture disagree."""
    import pymupdf
    todo = sorted(res.get("pages_to_check", []), key=lambda r: (-len(r["reasons"]), r["pdf_page"]))[:limit]; rows = []
    for r in sorted(todo, key=lambda r: r["pdf_page"]):
        i = r["pdf_page"] - 1
        try:
            pm = doc[i].get_pixmap(dpi=56, colorspace=pymupdf.csGRAY); src = base64.b64encode(pm.tobytes("jpeg", jpg_quality=60)).decode()
            img = f'<img alt="picture of PDF page {i + 1}" src="data:image/jpeg;base64,{src}"/>'
        except Exception: img = "(no picture could be made)"
        words = ""
        if i in differ:
            a, b = differ[i]
            words = f"<p>Only in the PDF's text: {html.escape(', '.join(a)) or '—'}</p><p>Only in the reading of the picture: {html.escape(', '.join(b)) or '—'}</p>"
        rows.append(f'<tr><td>{i + 1}</td><td>{html.escape(str(r.get("printed_page") or ""))}</td><td><ul>{"".join("<li>" + html.escape(x) + "</li>" for x in r["reasons"])}</ul>{words}</td><td>{img}</td></tr>')
    name = dict(ok="OK", warn="WARN", fail="FAIL")
    checks = "".join(f'<li class="{lvl}"><b>{name[lvl]}</b> {html.escape(text)}</li>' for lvl, text in res.get("checks", []))
    more = f" The {limit} with the most reasons are shown; all are in pages-to-check.csv." if len(res.get("pages_to_check", [])) > limit else ""
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"/><title>Review report</title>
<style>body{{font-family:sans-serif;margin:1em;max-width:70em}}table{{border-collapse:collapse}}td,th{{border:1px solid #999;padding:4px 8px;vertical-align:top}}img{{width:260px;border:1px solid #ccc}}
li.warn b{{color:#8a5a00}}li.fail b{{color:#a00000}}li.ok b{{color:#1a6b1a}}</style></head><body>
<h1>Review report</h1>
<p>Made {res['when']} from {html.escape(res['pdf'])}. {res['pages']} pages, {res['words']} words. {res.get('failed_checks', 0)} checks failed, {res.get('warned_checks', 0)} gave warnings.</p>
<h2>What the tool checked</h2>
<ul>{checks}</ul>
<h2>Pages to look at: {len(res.get('pages_to_check', []))}</h2>
<p>Compare each page below with the same page of the EPUB. The picture is small on purpose: open the PDF at that page to read it.{more}</p>
<table><tr><th>PDF page</th><th>Printed page</th><th>Why</th><th>The page</th></tr>
{chr(10).join(rows)}
</table></body></html>"""
    open(out_html, "w", encoding="utf8").write(page)

