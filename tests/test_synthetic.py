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
"""End-to-end tests on made-up PDFs whose right answer is known (see synth.py). No real book is involved.
Run:  python tests/test_synthetic.py     (or: python -m pytest tests)"""
import os, re, sys, html, zipfile, tempfile, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import synth
from pdf2epub import auto

_cache = {}
def convert(name):
    if name not in _cache:
        d = tempfile.mkdtemp(prefix="pdf2epub-test-"); pdf = os.path.join(d, name + ".pdf")
        truth = getattr(synth, name + "_book")(pdf); out = os.path.join(d, name + ".epub")
        res = auto.convert(pdf, out, os.path.join(d, "work"), log=lambda *a: None, verify=(name == "simple"))
        z = zipfile.ZipFile(out); nav = z.read("OEBPS/nav.xhtml").decode()
        toc = re.findall(r'<a href="text/([^"]+)">([^<]*)</a>', nav.split('id="toc"')[1].split("</nav>")[0])
        pages = re.findall(r'#pg[^"]*">([^<]*)<', nav.split('id="page-list"')[1])
        bodies = {f: z.read("OEBPS/text/" + f).decode().split("<body", 1)[1] for f, t in toc}
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", b)) for b in bodies.values())
        opf = z.read("OEBPS/content.opf").decode()
        _cache[name] = dict(truth=truth, res=res, title=re.search(r"<dc:title[^>]*>([^<]*)", opf).group(1), author=re.search(r"<dc:creator[^>]*>([^<]*)", opf).group(1), toc=toc, pages=pages, bodies=bodies, text=text)
    return _cache[name]

def test_simple_chapters_are_found_with_their_titles():
    r = convert("simple"); titles = [t for f, t in r["toc"]]
    for want in r["truth"]["chapters"]: assert want in titles, (want, titles)

def test_simple_page_numbers_match_the_print():
    r = convert("simple"); want = [p for p in r["truth"]["pages"] if p]
    assert r["pages"] == want, (r["pages"], want)

def test_simple_running_heads_and_page_numbers_are_not_in_the_text():
    r = convert("simple")
    for f, b in r["bodies"].items():
        paras = [html.unescape(re.sub(r"<[^>]+>", "", p)).strip() for p in re.findall(r"<p[^>]*>(.*?)</p>", b, re.S)]
        assert not any(re.fullmatch(r"\d{1,3}", p) for p in paras), "a bare page number became a paragraph"
        assert sum(1 for p in paras if p in r["truth"]["chapters"]) == 0, "a running head became a paragraph"

def test_simple_paragraphs_are_whole_and_in_order():
    r = convert("simple"); found = re.findall(r"\bm\d{3}\b", r["text"])
    assert found == r["truth"]["markers"], "paragraph order or count differs"
    starts = sum(len(re.findall(r"<p[^>]*>(?:<span[^>]*></span>)?m\d{3}\b", b)) for b in r["bodies"].values())
    assert starts == len(r["truth"]["markers"]), (starts, len(r["truth"]["markers"]))     # each paragraph starts its own <p>

def test_simple_verse_keeps_its_lines():
    r = convert("simple"); lines = sum(b.count('class="vl"') for b in r["bodies"].values())
    assert lines == r["truth"]["verse_lines"], (lines, r["truth"]["verse_lines"])

def test_simple_contents_check_passes():
    r = convert("simple"); c = [x for x in r["res"]["checks"] if x[1].startswith("contents")]
    assert c and c[0][0] == "ok", c

def test_notes_footnotes_are_linked_both_ways():
    r = convert("notes"); b = " ".join(r["bodies"].values())
    refs = re.findall(r'<a class="nr"[^>]*href="[^"#]*#(f[^"]+)"', b); ids = set(re.findall(r'<p id="(f[^"]+)"', b))
    assert len(refs) == r["truth"]["footnotes"], (len(refs), r["truth"]["footnotes"])
    assert set(refs) <= ids and b.count('role="doc-backlink"') >= len(refs)

def test_notes_endnotes_are_linked_both_ways():
    r = convert("notes"); b = " ".join(r["bodies"].values())
    refs = re.findall(r'<a class="nr"[^>]*href="[^"#]*#(n\d[^"]*)"', b); ids = set(re.findall(r'<p id="(n\d[^"]*)"', b))
    assert len(refs) == r["truth"]["endnotes"], (len(refs), r["truth"]["endnotes"])
    assert set(refs) <= ids

def test_notes_two_columns_are_read_left_column_first():
    r = convert("notes"); found = re.findall(r"\bcol\d{2}\b", r["text"])
    assert found == [m for m in r["truth"]["markers"] if m.startswith("col")], found

def test_title_and_author_are_read_from_the_title_page():
    r = convert("simple")                                     # the PDF has no title inside it and a meaningless file name
    assert r["title"] == "A Made-up Book", r["title"]
    assert r["author"] == "Nora Example", r["author"]

def test_second_reading_agrees_on_a_clean_pdf():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return                       # nothing to test without Tesseract
    c = [x for x in convert("simple")["res"]["checks"] if x[1].startswith("second reading")]
    assert c and c[0][0] == "ok", c

def test_locked_pdf_is_refused_with_a_clear_message():
    import pymupdf
    d = tempfile.mkdtemp(); p = os.path.join(d, "locked.pdf"); doc = pymupdf.open(); doc.new_page().insert_text((72, 72), "made up words")
    doc.save(p, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    try: auto.convert(p, os.path.join(d, "x.epub"), os.path.join(d, "w"), log=lambda *a: None); assert False, "a locked PDF was converted"
    except SystemExit as e: assert "locked" in str(e)

def test_every_synthetic_book_loses_nothing():
    for name in ("simple", "notes"): assert convert(name)["res"]["lines_lost"] == 0

if __name__ == "__main__":
    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]; failed = 0
    for k, f in fns:
        try: f(); print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ok  ", k)
        except AssertionError as e: failed += 1; print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "FAIL", k, "::", str(e)[:200])
    print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), f"{len(fns) - failed} of {len(fns)} synthetic tests passed")
    sys.exit(1 if failed else 0)
