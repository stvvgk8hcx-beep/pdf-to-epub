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
        names = z_names = zipfile.ZipFile(out).namelist()
        z = zipfile.ZipFile(out); nav = z.read("OEBPS/nav.xhtml").decode()
        toc = re.findall(r'<a href="text/([^"]+)">([^<]*)</a>', nav.split('id="toc"')[1].split("</nav>")[0])
        pages = re.findall(r'#pg[^"]*">([^<]*)<', nav.split('id="page-list"')[1])
        bodies = {f: z.read("OEBPS/text/" + f).decode().split("<body", 1)[1] for f, t in toc}
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", b)) for b in bodies.values())
        opf = z.read("OEBPS/content.opf").decode()
        _cache[name] = dict(truth=truth, res=res, pdf=pdf, out=out, work=os.path.join(d, "work"), nav=nav, opf=opf, names=names, title=re.search(r"<dc:title[^>]*>([^<]*)", opf).group(1), author=re.search(r"<dc:creator[^>]*>([^<]*)", opf).group(1), toc=toc, pages=pages, bodies=bodies, text=text)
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
    for name in ("simple", "notes", "features", "tables", "broken_font", "glyph_names", "margin", "index", "turnover", "deep"): assert convert(name)["res"]["lines_lost"] == 0

def test_glyph_names_greek_letters_are_read_from_the_names_the_font_gives_them():
    r = convert("glyph_names"); t = r["truth"]; body = " ".join(r["bodies"].values())
    words = [w for w in r["text"].split() if any("Ͱ" <= c <= "Ͽ" or "ἀ" <= c <= "῿" for c in w)]
    assert words == t["greek"] * t["greek_lines"], words
    assert "�" not in body and "\x03" not in body
    assert r["res"]["characters_read_from_glyph_names"] == t["from_names"], r["res"]["characters_read_from_glyph_names"]
    assert not r["res"].get("unmapped_characters") and not check_of(r, "characters:")
    c = check_of(r, "fonts:")
    assert c and c[0][0] == "ok" and str(t["from_names"]) in c[0][1] and "names" in c[0][1], c
    assert all(m in r["text"] for m in t["markers"])

def test_glyph_names_an_unknown_name_and_a_code_the_font_maps_itself_are_left_alone():
    r = convert("glyph_names"); t = r["truth"]
    assert r["text"].count("Hῳ") == t["greek_lines"]            # "Zorblax" is no letter: its code stays what the PDF gives
    assert r["text"].count("Qς") == t["greek_lines"]            # code 66 has a character in that font's own map: kept, though its name is known

def test_difficulty_score_reads_glyph_names_like_the_converter():
    from pdf2epub import scan
    sc = scan.scan(convert("glyph_names")["pdf"], log=lambda *a: None)
    assert not [p for p in sc["parts"] if p[1] == "characters with no meaning"], sc["parts"]

def strip(x): return html.unescape(re.sub(r"<[^>]+>", "", x)).strip()
def check_of(r, start): return [x for x in r["res"]["checks"] if x[1].startswith(start)]

def paragraphs_of(r): return [strip(p) for b in r["bodies"].values() for p in re.findall(r"<p[^>]*>(.*?)</p>", b, re.S)]

def test_margin_text_at_the_margin_beside_a_passage_set_in_is_whole_paragraphs():
    r = convert("margin"); t = r["truth"]; paras = paragraphs_of(r)
    for first, last in t["margin_paras"]:
        mine = [p for p in paras if re.match(first + r"\b", p)]
        assert len(mine) == 1 and last in mine[0], (first, [p[:12] for p in paras])         # one paragraph, from its first word to its last
        assert len(re.findall(r"\bh\d\d\b", mine[0])) == 1, mine[0][:40]                    # and the next paragraph is not inside it
    assert r["res"].get("paragraphs_kept_whole_at_the_outer_margin", 0) == t["margin_joins"], (r["res"].get("paragraphs_kept_whole_at_the_outer_margin", 0), t["margin_joins"])

def test_margin_entries_with_hanging_indents_stay_apart():
    r = convert("margin"); t = r["truth"]; paras = paragraphs_of(r)
    for tag in t["entries"]:
        mine = [p for p in paras if re.search(r"\b" + tag + r"\b", p)]
        assert len(mine) == 1 and len(re.findall(r"\br\d\d\b", mine[0])) == 1, (tag, [p[:14] for p in paras])
    assert r["res"]["hanging_indent_pages"] == 2, r["res"]["hanging_indent_pages"]          # both pages are judged hanging: the rule has to tell them apart

def test_index_each_entry_is_its_own_paragraph():
    r = convert("index"); t = r["truth"]; paras = paragraphs_of(r)
    for tag in t["index_entries"]:
        mine = [p for p in paras if re.search(r"\b" + tag + r"\b", p)]
        assert len(mine) == 1 and len(re.findall(r"\bx\d\d\b", mine[0])) == 1, (tag, [p[:14] for p in paras])       # one entry, one paragraph
        assert mine[0].endswith(t["index_ends"][tag]), (tag, mine[0][-20:])                                           # with its turnover lines
    assert r["res"].get("pages_of_entries_found_by_shape", 0) == t["index_pages"], r["res"].get("pages_of_entries_found_by_shape", 0)

def test_index_a_turnover_at_the_top_of_a_page_and_an_entry_after_a_full_line():
    r = convert("index"); t = r["truth"]; body = " ".join(r["bodies"].values())
    blocks = re.findall(r"<p[^>]*>.*?</p>", body, re.S)
    over = [x for x in blocks if re.search(r"\b" + t["index_straddle"] + r"\b", strip(x))]
    assert len(over) == 1 and "doc-pagebreak" in over[0] and strip(over[0]).endswith(t["index_ends"][t["index_straddle"]]), [x[:60] for x in over]
    after = [strip(x) for x in blocks if re.search(r"\b" + t["index_after_full"] + r"\b", strip(x))]
    assert len(after) == 1 and after[0].startswith("van "), after                                                    # lower case after a full line: still an entry
    assert sum(1 for x in blocks if re.search(r"\bx\d\d\b", strip(x)) and 'class="hang"' not in x.split(">", 1)[0]) == 0

def test_index_verse_with_turnovers_and_prose_beside_long_lines_are_not_entries():
    r = convert("index"); t = r["truth"]; paras = paragraphs_of(r)
    for title, want in t["verse_pages"].items():
        verse = [r["bodies"][f] for f, name in r["toc"] if name == title]
        assert len(verse) == 1 and verse[0].count('class="vl"') == want and 'class="hang"' not in verse[0], (title, len(verse), verse and verse[0].count('class="vl"'), want)
    for first, last in t["plain_paras"]:
        mine = [p for p in paras if re.match(first + r"\b", p)]
        assert len(mine) == 1 and mine[0].endswith(last) and len(re.findall(r"\bg\d\d\b", mine[0])) == 1, (first, [p[:12] for p in paras])

def test_index_text_in_body_type_above_a_list_in_smaller_type_stays_one_paragraph():
    r = convert("index"); t = r["truth"]; body = " ".join(r["bodies"].values())
    blocks = re.findall(r"<p[^>]*>.*?</p>", body, re.S)
    for first, last in t["mixed_prose"] + [t["mixed_tail"]]:
        mine = [x for x in blocks if re.search(first + "|" + last, strip(x))]
        assert len(mine) == 1 and first in strip(mine[0]) and strip(mine[0]).endswith(last), (first, [strip(x)[:16] for x in mine])       # whole, and it stops where the list starts
        assert not re.search("k[0-9][0-9]", strip(mine[0])) and 'class="hang"' not in mine[0].split(">", 1)[0], mine[0][:60]
    for tag in t["mixed_entries"]:
        mine = [x for x in blocks if tag in strip(x)]
        assert len(mine) == 1 and len(re.findall("k[0-9][0-9]", strip(mine[0]))) == 1 and strip(mine[0]).endswith(t["mixed_ends"][tag]), (tag, [strip(x)[:16] for x in mine])
        assert 'class="hang"' in mine[0].split(">", 1)[0], mine[0][:60]

TAG = r"\bt\d\d\b"
def turn_blocks(r, title):
    body = [r["bodies"][f] for f, name in r["toc"] if name == title]; assert len(body) == 1, (title, [name for f, name in r["toc"]])
    return [(m.group(1), strip(m.group(2))) for m in re.finditer(r'<p(?: class="([^"]*)")?[^>]*>(.*?)</p>', body[0], re.S)]

def test_turnover_the_rest_of_a_long_verse_line_in_a_narrow_measure_joins_its_line():
    r = convert("turnover"); t = r["truth"]
    for title in ("Narrow Lines", "Quoted Lines"):
        blocks = turn_blocks(r, title); mine = [x for c, x in blocks if re.search(TAG, x)]
        assert [re.findall(TAG, x) for x in mine] == [[g] for g in t["turn_tags"][title]], (title, [x[-12:] for x in mine])      # one line, one block, in order
        assert all(x.endswith(g) for x, g in zip(mine, t["turn_tags"][title])), (title, [x[-12:] for x in mine])
        assert sum(1 for c, x in blocks if c == "vl" and not re.search(TAG, x)) == 0, (title, [x[:20] for c, x in blocks if c == "vl"])   # no first half left alone
    assert r["res"].get("verse_turnovers_joined_in_a_narrow_measure", 0) == t["turn_joined"], (r["res"].get("verse_turnovers_joined_in_a_narrow_measure", 0), t["turn_joined"])

def test_turnover_second_lines_set_in_after_a_line_with_room_stay_lines_of_their_own():
    r = convert("turnover"); t = r["truth"]; blocks = turn_blocks(r, "Second Lines"); mine = [x for c, x in blocks if re.search(TAG, x)]
    assert [re.findall(TAG, x) for x in mine] == [[g] for g in t["turn_tags"]["Second Lines"]], [x[-12:] for x in mine]
    left = sum(1 for c, x in blocks if c == "vl" and not re.search(TAG, x))
    assert left == t["turn_left_in_two"]["Second Lines"], left          # the one true turnover on that page is not guessed at

def test_turnover_a_line_set_in_after_a_stop_or_with_a_capital_or_after_a_gap_or_in_other_type_or_centred_is_not_joined():
    r = convert("turnover"); t = r["truth"]
    for title in ("Other Lines", "Quoted Lines", "Centred Lines"):
        blocks = turn_blocks(r, title); mine = [x for c, x in blocks if re.search(TAG, x)]
        assert [re.findall(TAG, x) for x in mine] == [[g] for g in t["turn_tags"][title]], (title, [x[-12:] for x in mine])
        assert sum(1 for c, x in blocks if c == "vl" and not re.search(TAG, x)) == t["turn_left_in_two"][title], title

def deep_blocks(r):
    return [strip(x) for b in r["bodies"].values() for x in re.findall(r"<p[^>]*>(.*?)</p>", b, re.S)]

def test_deep_the_last_words_of_a_full_line_set_far_in_under_it_stay_in_its_paragraph():
    r = convert("deep"); t = r["truth"]; blocks = deep_blocks(r)
    for a, z in t["deep_joined"]:
        mine = [x for x in blocks if re.search(a + "|" + z, x)]
        assert len(mine) == 1 and re.findall("d[0-9][0-9]", mine[0]) == [a, z] and mine[0].endswith(z), (a, z, [x[:24] for x in mine])     # one paragraph, and only these two lines
    assert r["res"].get("paragraphs_kept_whole_at_a_line_set_far_in", 0) == len(t["deep_joined"]), r["res"].get("paragraphs_kept_whole_at_a_line_set_far_in", 0)

def test_deep_a_line_set_far_in_after_a_stop_or_with_a_capital_or_after_a_short_line_or_a_gap_or_in_other_type_starts_its_own_paragraph():
    r = convert("deep"); t = r["truth"]; blocks = deep_blocks(r)
    for a, z in t["deep_apart"]:
        assert len([x for x in blocks if a in x]) == 1 and len([x for x in blocks if z in x]) == 1, (a, z)
        assert not [x for x in blocks if a in x and z in x], (a, z)
    assert re.findall("d[0-9][0-9]", r["text"]) == [g for pair in t["deep_joined"] + t["deep_apart"] for g in pair]

def test_features_paragraphs_and_list_items_are_whole_and_in_order():
    r = convert("features"); found = re.findall(r"\b(?:[abcdn]\d{2}|w\d[ab])\b", r["text"])
    assert found == r["truth"]["markers"], (found, r["truth"]["markers"])

def test_features_running_heads_of_short_chapters_are_not_in_the_text():
    r = convert("features")                                   # each chapter is two or three pages, so a head is seen once or twice only
    for f, b in r["bodies"].items():
        if ">Contents</h1>" in b: continue
        for p in re.findall(r"<p[^>]*>(.*?)</p>", b, re.S):
            assert not re.search(r"(Lists|Tables|Pictures) of Things", strip(p)), strip(p)
    assert r["pages"] == [p for p in r["truth"]["pages"] if p], r["pages"]

def test_features_bulleted_list_is_a_real_list():
    r = convert("features"); b = " ".join(r["bodies"].values()); uls = re.findall(r"<ul>(.*?)</ul>", b, re.S)
    assert len(uls) == 1, len(uls)
    items = [strip(x) for x in re.findall(r"<li>(.*?)</li>", uls[0], re.S)]
    assert [i[:3] for i in items] == ["b01", "b02", "b03", "b04"], items          # the bullet itself is gone, each item is whole
    assert not any("\u2022" in i for i in items)

def test_features_numbered_list_is_a_real_list_and_keeps_its_numbers():
    r = convert("features"); b = " ".join(r["bodies"].values()); ols = re.findall(r"<ol[^>]*>(.*?)</ol>", b, re.S)
    assert len(ols) == 1, len(ols)
    items = [strip(x) for x in re.findall(r"<li>(.*?)</li>", ols[0], re.S)]
    assert [i[:6] for i in items] == [f"{k}. n0{k}" for k in range(1, 6)], items

def test_features_tables_have_rows_cells_and_header_cells():
    r = convert("features"); b = " ".join(r["bodies"].values()); tables = re.findall(r"<table>(.*?)</table>", b, re.S)
    assert len(tables) == len(r["truth"]["tables"]), len(tables)
    for t, want in zip(tables, r["truth"]["tables"]):
        head = [strip(x) for x in re.findall(r'<th scope="col">(.*?)</th>', t, re.S)]
        assert head == want["head"], (head, want["head"])
        rows = [[strip(c) for c in re.findall(r"<td>(.*?)</td>", row, re.S)] for row in re.findall(r"<tr>(.*?)</tr>", t.split("<tbody>")[1], re.S)]
        assert rows == want["cells"], (rows, want["cells"])
        if want["caption"]: assert strip(re.search(r"<caption>(.*?)</caption>", t, re.S).group(1)) == want["caption"]
    assert "Table 1." not in re.sub(r"<table>.*?</table>", "", b, flags=re.S), "the table caption is also in the running text"

def test_long_tables_come_out_whole():
    r = convert("tables"); b = " ".join(r["bodies"].values()); tables = re.findall(r"<table>(.*?)</table>", b, re.S); want = r["truth"]["tables"]
    assert len(tables) == len(want), (len(tables), len(want), [x for x in r["res"]["checks"] if x[1].startswith("tables")])
    for t, w in zip(tables, want):
        head = [strip(x) for x in re.findall(r'<th scope="col">(.*?)</th>', t, re.S)]
        assert head == w["head"], (head, w["head"])
        rows = [[strip(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)] for row in re.findall(r"<tr>(.*?)</tr>", t.split("<tbody>")[1], re.S)]
        assert rows == w["cells"], ([x for x in zip(rows, w["cells"]) if x[0] != x[1]][:3], len(rows), len(w["cells"]))
    assert re.search(r'<td colspan="3">(<i>)?ssub ', tables[0]), "the sub-heading is not a cell across the table"
    assert not check_of(r, "tables: text set out in columns") and not [x for x in r["res"]["checks"] if "cut short" in x[1]], r["res"]["checks"]
    assert r["res"]["tables_joined_over_a_page_break"] >= 1 and r["res"]["lines_lost"] == 0
    assert re.findall(r"\bg\d{2}\b", r["text"]) == [f"g{k:02d}" for k in range(1, 15)]

def test_a_list_inside_a_list_item_is_inside_it():
    r = convert("tables"); b = " ".join(r["bodies"].values()); want = r["truth"]["nested"]
    outer = re.search(r'<ol class="printed" role="list">\s*<li>1\. q1 .*?</ol>\s*(?=<p)', b, re.S)
    assert outer, "the numbered list was not found"
    t = outer.group(0)
    first = t.split("<li>2. q2")[0]; second = t.split("<li>2. q2")[1].split("<li>3. q3")[0]; third = t.split("<li>3. q3")[1]
    assert "<ul>" in first and [strip(x)[:3] for x in re.findall(r"<li>(.*?)</li>", first.split("<ul>")[1], re.S)] == want[0][2], first[:300]
    assert "•" not in first
    inner = re.search(r'<ol class="printed" role="list">(.*?)</ol>', second, re.S)
    assert inner and [strip(x)[:7] for x in re.findall(r"<li>(.*?)</li>", inner.group(1), re.S)] == ["(a) q2x", "(b) q2y"], second[:300]
    assert "<ul>" not in third and "<ol" not in third
    assert re.findall(r"\bq\d[xyz]?\b", r["text"]) == [m for m in r["truth"]["markers"] if m.startswith("q")]
    assert r["res"]["lists_inside_lists"] == 2 and r["res"]["lines_lost"] == 0

def test_scanned_pages_get_their_pictures_and_captions():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return                       # a scan cannot be read without Tesseract
    r = convert("scanned"); b = " ".join(r["bodies"][f] for f, t in r["toc"]); figs = re.findall(r"<figure[^>]*>(.*?)</figure>", b, re.S)
    assert r["res"]["source"] == "OCR"
    assert len(figs) == 4, len(figs)                          # three pictures and the drawing made of lines: on a scan a drawing is a picture too
    caps = [strip(re.search(r"<figcaption>(.*?)</figcaption>", f, re.S).group(1)) if "<figcaption>" in f else None for f in figs]
    assert [c[:3] if c else None for c in caps] == ["Fig", None, "Fig", "Fig"], caps
    for f in figs: assert "OEBPS/images/" + re.search(r'src="\.\./images/([^"]+)"', f).group(1) in r["names"]
    assert check_of(r, "pictures: figures 1 to 3") and "alternativeText" not in r["opf"]
    assert r["res"]["lines_lost"] == 0

def figures_of(r):
    b = " ".join(r["bodies"][f] for f, t in r["toc"]); return re.findall(r"<figure[^>]*>(.*?)</figure>", b, re.S), b

def test_figures_a_drawing_in_thin_lines_on_a_scan_is_one_picture_with_its_caption():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return
    r = convert("figures"); figs, b = figures_of(r)
    caps = [strip(re.search(r"<figcaption>(.*?)</figcaption>", f, re.S).group(1)) if "<figcaption>" in f else None for f in figs]
    assert len(figs) == len(r["truth"]["figures"]), caps
    assert all((c or "").upper().replace(" ", "").startswith(x.replace(" ", "")) for c, x in zip(caps, r["truth"]["figures"])), caps
    assert all(len((c or "").split()) >= 4 for c in caps), caps       # the line under the label, which says what the figure is, is in the caption
    plain = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<figure.*?</figure>", " ", b, flags=re.S)))
    assert "made-up states" not in plain and "close under" not in plain
    for f in figs: assert "OEBPS/images/" + re.search(r'src="\.\./images/([^"]+)"', f).group(1) in r["names"]

def test_figures_the_labels_inside_a_drawing_are_not_in_the_text():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return
    r = convert("figures"); figs, b = figures_of(r)
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<figure.*?</figure>", " ", b, flags=re.S))).split()
    assert not set(r["truth"]["labels"]) & set(text), set(r["truth"]["labels"]) & set(text)
    assert r["res"].get("words_kept_inside_whole_figures", 0) >= 4
    read = [re.sub(r"(.)\1+", r"\1", w[0] + w[1:].translate(str.maketrans("OolI", "0011"))) for w in text]      # the reading takes O for 0 and l for 1 at times, and once read one 0 twice
    ms = [w for w in read if w in r["truth"]["markers"]]
    assert ms == r["truth"]["markers"], (ms, r["truth"]["markers"])

def test_figures_a_reference_in_the_text_and_a_caption_with_nothing_above_it_stay_text():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return
    r = convert("figures"); figs, b = figures_of(r)
    plain = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<figure.*?</figure>", " ", b, flags=re.S)))
    assert "shows" in plain and r["truth"]["far_caption"].split()[1] in plain and r["truth"]["dash_caption"].split()[1] in plain

def test_figures_a_word_set_apart_above_a_figure_and_a_line_close_above_it_stay_text():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return
    import io
    from PIL import Image
    r = convert("figures"); figs, b = figures_of(r); z = zipfile.ZipFile(r["out"])
    plain = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<figure.*?</figure>", " ", b, flags=re.S)))
    assert "Remarks" in plain
    for f in figs[2:]:
        src = re.search(r'src="\.\./images/([^"]+)"', f).group(1)
        with Image.open(io.BytesIO(z.read("OEBPS/images/" + src))) as im: w, h = im.size
        assert h / w < 0.55, (src, w, h)

def test_scanned_pages_get_their_tables():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return
    r = convert("scanned"); b = " ".join(r["bodies"].values()); tables = re.findall(r"<table>(.*?)</table>", b, re.S); want = r["truth"]["tables"]
    assert len(tables) == len(want), (len(tables), [x for x in r["res"]["checks"] if x[1].startswith("tables")])
    for t, w in zip(tables, want):
        rows = re.findall(r"<tr>(.*?)</tr>", t, re.S)
        assert len(rows) == w["rows"] + 1, (len(rows), w["rows"])
        assert all(len(re.findall(r"<t[dh][ >]", x)) == w["cols"] for x in rows), [len(re.findall(r"<t[dh][ >]", x)) for x in rows]
        assert len(re.findall(r'<th scope="col">', rows[0])) == w["cols"]
    c = check_of(r, "EPUBCheck")
    if c and "was not run" not in c[0][1]: assert c[0][0] == "ok", c

def test_features_columns_that_may_be_a_table_are_kept_as_text_and_reported():
    r = convert("features"); c = check_of(r, "tables: text set out in columns")
    assert c and c[0][0] == "warn" and str(r["truth"]["unsure_pages"][0]) in c[0][1], c
    assert any(p["pdf_page"] == r["truth"]["unsure_pages"][0] for p in r["res"]["pages_to_check"])

def test_features_pictures_are_placed_with_their_captions():
    r = convert("features"); b = " ".join(r["bodies"].values()); figs = re.findall(r"<figure[^>]*>(.*?)</figure>", b, re.S)
    want = r["truth"]["pictures"]
    assert len(figs) == len(want), (len(figs), len(want))
    for f, w in zip(figs, want):
        src = re.search(r'src="\.\./images/([^"]+)"', f).group(1)
        assert "OEBPS/images/" + src in r["names"], src
        cap = re.search(r"<figcaption>(.*?)</figcaption>", f, re.S)
        assert (strip(cap.group(1)) if cap else None) == w["caption"], (cap, w["caption"])
    assert b.count("Figure 1.") == 1, "the caption is in the figure and also in the running text"

def test_features_each_picture_comes_after_the_marker_of_its_own_page():
    r = convert("features"); b = " ".join(r["bodies"][f] for f, t in r["toc"]); want = [p for p in r["truth"]["pictures"]]
    first_numbered = r["truth"]["pages"].index("1")           # PDF pages before this one carry no number
    got = []
    for m in re.finditer(r"<figure", b):
        marks = re.findall(r'aria-label=" Page ([^.]*)\.', b[:m.start()]); got.append(marks[-1] if marks else None)
    assert got == [str(p["page"] - first_numbered) for p in want], (got, [p["page"] for p in want])

def test_features_pictures_without_a_description_are_reported_not_invented():
    r = convert("features"); c = check_of(r, "pictures:")
    assert c and c[0][0] == "warn" and "no description" in c[0][1], c
    assert "alternativeText" not in r["opf"], "the book claims alternative text it does not have"
    import csv
    rows = list(csv.DictReader(open(os.path.join(r["work"], "pictures.csv"), encoding="utf-8")))
    assert len(rows) == len(r["truth"]["pictures"]) and all(not x["description"] for x in rows), rows
    assert any("Figure 1" in x["caption"] for x in rows)

def test_features_a_description_typed_by_a_person_becomes_the_alt_text():
    import csv
    r = convert("features"); path = os.path.join(r["work"], "pictures.csv"); rows = list(csv.DictReader(open(path, encoding="utf-8")))
    d = tempfile.mkdtemp(prefix="pdf2epub-test-"); mine = os.path.join(d, "pictures.csv")
    with open(mine, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader()
        for k, x in enumerate(rows): x["description"] = f"Bars of colour, picture {k + 1}"; w.writerow(x)
    out = os.path.join(d, "again.epub")
    res = auto.convert(r["pdf"], out, os.path.join(d, "work"), log=lambda *a: None, verify=False, pictures=mine)
    z = zipfile.ZipFile(out); b = " ".join(z.read(n).decode() for n in z.namelist() if "/text/part" in n)
    assert 'alt="Bars of colour, picture 1"' in b and 'alt="Bars of colour, picture 2"' in b
    c = [x for x in res["checks"] if x[1].startswith("pictures:") and "placed" in x[1]]
    assert c and c[0][0] == "ok", c
    assert "alternativeText" in z.read("OEBPS/content.opf").decode()

def test_features_a_caption_with_no_picture_is_reported():
    r = convert("features"); c = check_of(r, "pictures: captions with no picture")
    assert c and c[0][0] == "warn" and str(r["truth"]["lone_captions"][0]) in c[0][1], c
    assert r["text"].count("Figure 3.") == 1                  # and its words are still in the book

def test_features_figure_numbers_are_counted():
    r = convert("features"); c = check_of(r, "pictures: figures 1 to 3")
    assert c and c[0][0] == "ok", r["res"]["checks"]          # Figure 1, Fig. 2 and the caption of the drawing, Figure 3

def test_features_review_report_shows_each_page_to_check_with_its_picture():
    r = convert("features"); path = os.path.join(r["work"], "review.html")
    assert os.path.exists(path), "a text PDF got no review report"
    t = open(path, encoding="utf8").read(); want = [p["pdf_page"] for p in r["res"]["pages_to_check"]]
    assert len(want) >= 4 and t.count("<img ") == len(want), (t.count("<img "), want)
    for p in want: assert f"<tr><td>{p}</td>" in t, p
    assert "picture with no description" in t and "caption with no picture" in t and "may be a table" in t
    assert t.count('class="warn"') == r["res"]["warned_checks"] and "EPUBCheck" in t
    clean = convert("simple"); t2 = open(os.path.join(clean["work"], "review.html"), encoding="utf8").read()
    assert "Pages to look at: 0" in t2 and "<img " not in t2

def test_features_front_matter_is_recognised_with_landmarks():
    r = convert("features"); lm = r["nav"].split('id="landmarks"')[1]
    for kind in ("titlepage", "copyright-page", "dedication"): assert f'epub:type="{kind}"' in lm, (kind, lm)
    start = re.search(r'epub:type="bodymatter" href="text/([^"]+)"', lm).group(1)
    first_chapter = next(f for f, t in r["toc"] if t == r["truth"]["chapters"][0])
    assert start == first_chapter, (start, first_chapter)     # reading starts at the first chapter, not at the title page
    bodies = r["bodies"]; cp = next(b for b in bodies.values() if 'epub:type="copyright-page"' in b)
    assert "All rights reserved" in cp and "For Mira" not in cp
    assert any('epub:type="dedication"' in b and "For Mira and Tomas" in b for b in bodies.values())

def test_features_book_is_a_valid_epub():
    c = check_of(convert("features"), "EPUBCheck")
    if c and "was not run" not in c[0][1]: assert c[0][0] == "ok", c       # nothing to test without Java and the jar

def test_broken_font_characters_fail_the_conversion_and_name_the_pages():
    r = convert("broken_font"); c = check_of(r, "characters:")
    assert c and c[0][0] == "fail" and str(r["truth"]["broken"]) in c[0][1], c
    assert [p["pdf_page"] for p in r["res"]["pages_to_check"]] == [1, 2], r["res"]["pages_to_check"]
    assert "\ufffd" in r["text"] and "\x01" not in " ".join(r["bodies"].values())

def test_difficulty_score_counts_broken_font_characters_like_the_converter():
    from pdf2epub import scan
    r = convert("broken_font"); sc = scan.scan(r["pdf"], log=lambda *a: None)
    part = [p for p in sc["parts"] if p[1] == "characters with no meaning"]
    assert part and str(r["truth"]["broken"]) + " characters" in part[0][2], sc["parts"]
    assert r["res"]["unmapped_characters"] == r["truth"]["broken"]
    assert sc["band"] in ("hard", "very hard"), sc                # a book the converter fails must not be called easy
    clean = scan.scan(convert("simple")["pdf"], log=lambda *a: None)
    assert not [p for p in clean["parts"] if p[1] == "characters with no meaning"]

def test_second_reading_can_cover_every_page_and_reports_each_one():
    from pdf2epub import ocr
    if not ocr.have_tesseract(): return
    r = convert("features"); d = tempfile.mkdtemp(prefix="pdf2epub-test-")
    res = auto.convert(r["pdf"], os.path.join(d, "x.epub"), os.path.join(d, "work"), log=lambda *a: None, verify=True, verify_pages="all")
    c = [x for x in res["checks"] if x[1].startswith("second reading")]
    assert c and "on all" in c[0][1], c
    got = [p["pdf_page"] for p in res["second_reading_pages"]]
    assert len(got) >= 6 and got == sorted(got) and all(0 < p["agree"] <= 1 for p in res["second_reading_pages"]), res["second_reading_pages"]

def algo_divs(r):
    out = []
    for b in r["bodies"].values():
        for d in re.findall(r'<div class="algorithm">(.*?)</div>', b, re.S):
            out.append([(c, html.unescape(re.sub(r"<[^>]+>", "", x)).strip()) for c, x in re.findall(r'<p class="(al\d)">(.*?)</p>', d, re.S)])
    return out

def test_algo_a_procedure_in_numbered_steps_is_one_block_with_a_line_for_each_step_at_its_depth():
    r = convert("algo"); divs = algo_divs(r); want = r["truth"]["procs"]
    assert len(divs) == len(want), (len(divs), len(want))
    for got, items in zip(divs, want):
        assert len(got) == len(items), (got, items)
        for (c, x), (d, s_) in zip(got, items):
            tags = re.findall(r"[pqu]0\d", s_)
            assert re.findall(r"[pqu]0\d", x) == tags, (x, s_)                   # a step's further line is in the step, the page break is not a break
            assert c == f"al{d}", (c, d, x)
    assert r["res"].get("procedures_in_steps", 0) == len(want), r["res"].get("procedures_in_steps")

def test_algo_text_lists_and_verse_next_to_procedures_stay_text_lists_and_verse():
    r = convert("algo"); body = " ".join(r["bodies"].values()); inside = " ".join(x for d in algo_divs(r) for c, x in d)
    for m in ["m%02d" % q for q in range(1, 20)]: assert re.search(r"<p[^>]*>(?:<span[^>]*></span>)?" + m + r"\b", body), m
    for m in ("n01", "n02", "n03", "n04"): assert re.search(r"<li>[^<]*" + m, body), m
    assert '<div class="verse">' in body
    for m in ("r01", "r02", "r03", "s01", "s02", "v09"): assert m not in inside, m       # an equation over numbered lines, a procedure with one step, a line set in after one

def test_algo_last_lines_statements_under_a_label_and_mathematics_are_not_headings_but_real_headings_are():
    r = convert("algo"); body = " ".join(r["bodies"].values())
    heads = [html.unescape(re.sub(r"<[^>]+>", "", h)) for h in re.findall(r"<h[12][^>]*>(.*?)</h[12]>", body, re.S)]
    for m in r["truth"]["false_heads"]: assert not any(m in h.lower() for h in heads), (m, heads)        # a heading can be given capitals
    for h in r["truth"]["real_heads"]: assert h in heads, (h, heads)

if __name__ == "__main__":
    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]; failed = 0
    for k, f in fns:
        try: f(); print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ok  ", k)
        except AssertionError as e: failed += 1; print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "FAIL", k, "::", str(e)[:200])
    print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), f"{len(fns) - failed} of {len(fns)} synthetic tests passed")
    sys.exit(1 if failed else 0)
