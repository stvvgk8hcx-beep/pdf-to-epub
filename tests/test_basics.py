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
"""Small tests on made-up text. No book content is used anywhere in this repo.
Run:  python tests/test_basics.py     (or: python -m pytest tests)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pdf2epub"))
from typo import typo
from crosscheck import fold
from core import Ch, insert_by_x, tidy, rtext
from lint import roman_val

def ch(c, x0, x1): return Ch(c, (x0, 0, x1, 10), (x0, 8), 10, "Test-Regular")

def test_typo_keeps_ellipsis_together():
    assert typo("a . . . b") == "a . . . b"
    assert typo("x . . . . . . y") == "x . . . . . . y"          # a dot leader is left alone

def test_typo_keeps_reference_together():
    assert typo("see l. 12 and p. 4") == "see l. 12 and p. 4"
    assert typo("the cell. 12 men") == "the cell. 12 men"          # an ordinary word ending in l is not an abbreviation

def test_fold_ignores_case_accents_and_spacing():
    assert fold("Šir-namĝala, Ḫ 12!") == "sirnamgalah"
    assert fold("oﬀice") == "office"                           # ligature

def test_insert_never_reorders_letters():
    # a zero-width letter sitting to the right of the letter after it must stay where the PDF put it
    line = [ch("a", 0, 5), ch("f", 5, 12), ch("t", 12, 12), ch("e", 11.8, 16), ch("r", 16, 20)]
    merged = insert_by_x(line, [ch("!", 21, 23)])
    assert "".join(c.c for c in merged) == "after!"

def test_tidy_collapses_spaces():
    assert rtext(tidy([["a  ", frozenset()], [" b", frozenset()]])) == "a b"

def test_roman():
    assert roman_val("xiv") == 14 and roman_val("lxiii") == 63

# ---- automatic proof-reading rules (made-up words only) ----
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pdf2epub.vote import Voter, norm, tidy as vtidy
from pdf2epub.auto import key_of, ROMAN

def W(t, x, c=95): return dict(t=t, x=x, y=0, w=40, h=20, c=c)
def L(*ws): return dict(words=list(ws), x0=0, x1=500, y=0, yb=20, h=20, page=0)
EN = {"in", "a", "the", "garden", "river", "modern", "house", "is", "old"}
def voter(): return Voter(lambda w: w.lower() in EN)

def test_vote_prefers_the_reading_made_of_real_words():
    v = voter(); out = v.page(0, [L(W("the", 0), W("ina", 50), W("garden", 100))], [L(W("the", 0), W("in", 50), W("a", 70), W("garden", 100))])
    assert " ".join(w["t"] for w in out[0]["words"]) == "the in a garden"

def test_vote_flags_what_it_cannot_settle():
    v = voter(); v.page(0, [L(W("the", 0), W("Zorvak", 50), W("house", 100))], [L(W("the", 0), W("Zarvok", 50), W("house", 100))])
    assert any(f["prio"] == 1 for f in v.flags)

def test_vote_keeps_numbers_against_lookalike_words():
    v = voter(); out = v.page(0, [L(W("the", 0), W("200", 50), W("house", 100))], [L(W("the", 0), W("old", 50), W("house", 100))])
    assert out[0]["words"][1]["t"] == "200" or any(f["prio"] <= 2 for f in v.flags)

def test_bar_inside_a_line_is_the_letter_i():
    v = voter(); out = v.page(0, [L(W("the", 0), W("|", 50, 40), W("garden", 100))], [])
    assert out[0]["words"][1]["t"] == "I"

def test_tidy_makes_number_ranges_and_ligatures():
    assert vtidy("12-15") == "12–15" and vtidy("ﬁre") == "fire" and norm("‘a’") == "'a'"

def test_running_head_key_ignores_page_numbers():
    assert key_of("Chapter Title 14") == key_of("Chapter Title 127") and ROMAN.match("xiv") and not ROMAN.match("mix-up")

def test_missing_page_numbers_are_filled_from_neighbours():
    from pdf2epub.auto import infer_labels, heading_case
    got = infer_labels({3: "iii", 10: "4", 11: "5", 13: "7"}, list(range(1, 15)))
    assert got.pop("_inferred")
    assert got[12] == "6" and got[14] == "8" and got[7] == "1" and got[4] == "iv"
    assert heading_case("tablet iv") == "Tablet IV" and heading_case("a poem for the ages") == "A Poem for the Ages" and heading_case("Mixed Case") == "Mixed Case"

def test_note_numbers_are_grouped_into_runs_and_strays_ignored():
    from pdf2epub.structure import sequences
    groups, strays = sequences([1, 1, 2, 3, 4, 5, 1, 1, 6, 7, 8, 2, 9, 10, 1, 2, 3, 4])
    assert [len(g) for g in groups] == [11, 4] and strays == 3

# ---- 0.5: lists, tables, captions, front matter (made-up words only) ----
def LN(text, x, y, h=10, gap=None):
    """A line of words laid out left to right from x. A word that starts with '|' opens the next column, gap further right."""
    ws = []; cx = x; col = 0
    for t in text.split():
        if t.startswith("|"): col += 1; cx = x + col * (gap or 100); t = t[1:]
        ws.append(dict(t=t, x=cx, y=y, w=5 * len(t), h=h)); cx += 5 * len(t) + 3
    return dict(words=ws, x0=ws[0]["x"], x1=ws[-1]["x"] + ws[-1]["w"], y=y, yb=y + 8, h=h, page=0, lineno=None)

def test_unmapped_characters_are_counted_the_same_everywhere():
    from pdf2epub.core import is_unmapped, is_control
    assert [is_unmapped(c) for c in "a\x01\ue000\ufffd \n\x1f"] == [False, True, True, True, False, False, False]
    assert is_control("\x01") and not is_control("\ue000")

def test_bullets_need_two_items_and_numbers_three_from_one():
    from pdf2epub.auto import find_lists
    no_heads = lambda k: False
    two = [LN("\u2022 garden river", 50, 100), LN("\u2022 modern house", 50, 114), LN("the old river is in the garden today", 36, 128)]
    assert [r[0] if r else None for r in find_lists(two, 10, no_heads)] == ["s", "s", None]
    one = [LN("\u2022 garden river", 50, 100), LN("the old river is in the garden today", 36, 114)]
    assert find_lists(one, 10, no_heads) == [None, None]
    nums = [LN("1. garden", 50, 100), LN("2. river", 50, 114), LN("3. house", 50, 128)]
    assert [r[2] for r in find_lists(nums, 10, no_heads)] == ["ol", "ol", "ol"]
    assert find_lists(nums[:2], 10, no_heads) == [None, None]                       # two numbers are not yet a list
    late = [LN("4. garden", 50, 100), LN("5. river", 50, 114), LN("6. house", 50, 128)]
    assert find_lists(late, 10, no_heads) == [None, None, None]                     # a count that does not start at 1
    assert all(find_lists(late, 10, no_heads, carry=("ol", 3)))                     # unless it carries on the list from the page before

def test_list_item_takes_the_lines_hung_under_its_text():
    from pdf2epub.auto import find_lists
    lines = [LN("\u2022 garden river modern", 50, 100), LN("house is old", 58, 114), LN("\u2022 the river", 50, 128), LN("in a garden the house is old", 36, 142)]
    assert [r[0] if r else None for r in find_lists(lines, 10, lambda k: False)] == ["s", "c", "s", None]

def test_table_needs_more_than_alignment():
    from pdf2epub import layout
    class NoRules:                                            # a page with nothing drawn on it
        def get_drawings(self): return []
    rows = ["garden |river |house", "modern |12 |340", "old |7 |19", "river |88 |5", "house |41 |600"]
    lines = [LN(t, 40, 100 + 14 * k, gap=100) for k, t in enumerate(rows)]
    tabs, unsure = layout.find_tables(NoRules(), lines + [LN("the old river is in the garden today and the house is modern", 40, 190), LN("a garden is in the modern house", 40, 204), LN("The river is old.", 40, 218)], 10)
    assert len(tabs) == 1 and tabs[0]["cols"] == 3 and len(tabs[0]["rows"]) == 5 and tabs[0]["header"] and not unsure
    words = ["garden |river", "modern |house", "old |river", "river |garden", "house |old"]
    tabs, unsure = layout.find_tables(NoRules(), [LN(t, 40, 100 + 14 * k, gap=100) for k, t in enumerate(words)], 10)
    assert not tabs and len(unsure) == 1                      # two columns of words: maybe a table, so it is reported, not built
    dots = [LN(". |.", 40, 100 + 14 * k, gap=100) for k in range(5)]
    assert layout.find_tables(NoRules(), dots, 10) == ([], [])

def test_caption_pattern():
    from pdf2epub.layout import CAPTION
    for t in ("Figure 3. A garden", "Fig. 12 The river", "FIGURE 2", "Plate IV", "Table 1. Houses", "Map 2"): assert CAPTION.match(t), t
    for t in ("Figures of speech", "Platefuls of garden", "Table manners", "The figure 3"): assert not CAPTION.match(t), t

def test_front_matter_pages_are_recognised():
    from pdf2epub.structure import front_matter, part_kind
    pg = lambda *ts: ([LN(t, 40, 100 + 14 * k) for k, t in enumerate(ts)], (400, 600))
    pages = {0: pg("A GARDEN BOOK"), 1: pg("Copyright \u00a9 2026 Nobody", "All rights reserved.", "ISBN 000-0"), 2: pg("For the old river"), 3: pg("The garden is old and the river is modern.")}
    assert front_matter(pages, title_page=0) == {0: "titlepage", 1: "copyright-page", 2: "dedication"}
    assert front_matter({0: pg("The garden is old."), 1: pg("To the river the house is modern and old and in a garden, " * 3)}) == {}
    assert part_kind(dict(title="Bibliography"))[:2] == ("bibliography", "doc-bibliography") and part_kind(dict(title="Notes to the Garden"))[0] == "endnotes"
    assert part_kind(dict(title="The Garden"))[:2] == ("chapter", "doc-chapter") and part_kind(dict(title="Anything", type="copyright-page"))[0] == "copyright-page"

# ---- 0.6: expert fonts, lists inside lists, tables in pieces (made-up words only) ----
def test_expert_font_characters_get_their_published_letters():
    from pdf2epub import fontmap
    assert fontmap.fix("", "GardenExp-Regular") == ("0", "") and fontmap.fix("", "GardenExp-Regular") == ("9", "")
    assert fontmap.fix("", "RiverExpMT") == ("a", "sc") and fontmap.fix("", "River-SC") == ("z", "sc")       # small capitals come back as lower-case letters
    assert fontmap.fix("", "GardenExpert") == ("é", "sc") and fontmap.fix("", "GardenExp") == ("š", "sc")
    assert all(v[0] == v[0].lower() for v in fontmap.ADOBE.values() if v[1] == "sc")
    assert fontmap.fix("", "Garden-Regular") is None        # not an expert font: the character could mean anything
    assert fontmap.fix("", "GardenExp-Regular") is None     # not in the published table
    assert not fontmap.is_expert("ExpandedHouse") and not fontmap.is_expert("ModernScript") and fontmap.is_expert("House-OsF")

def test_small_capitals_are_lower_case_text_shown_by_the_stylesheet():
    from pdf2epub.auto import line_runs, runs_html, CSS
    ws = [dict(t="the", x=0, y=0, w=15, h=10), dict(t="garden", x=20, y=0, w=30, h=10, sc=True), dict(t="river", x=55, y=0, w=25, h=10, sc=True), dict(t="is", x=85, y=0, w=10, h=10)]
    out = runs_html(line_runs(dict(words=ws)), dict(pages=[], seen=set(), file=""))
    assert out == 'the <span class="sc">garden river</span> is', out          # the letters are lower case: a screen reader says them as words
    assert "span.sc { font-variant: small-caps;" in CSS and "font-size: 0.82em" not in CSS

def test_a_list_under_an_item_is_marked_one_level_down():
    from pdf2epub.auto import find_lists
    lines = [LN("1. garden river", 50, 100), LN("• old house", 64, 114), LN("• modern house", 64, 128), LN("2. the river", 50, 142), LN("3. a garden", 50, 156),
             LN("in a garden the house is old and modern", 36, 170)]
    role = find_lists(lines, 10, lambda k: False)
    assert [(r[0], r[-1]) if r else None for r in role] == [("s", 0), ("s", 1), ("s", 1), ("s", 0), ("s", 0), None], role
    assert role[1][2] == "ul" and role[0][2] == "ol" and role[1][1] != role[0][1]

def test_table_rows_are_placed_by_the_columns_already_known():
    from pdf2epub import layout
    class NoRules:
        def get_drawings(self): return []
    rows = ["garden |river |house", "modern |12 |340", "old |7 |19", "river |88 |5"]
    lines = [LN(t, 40, 100 + 14 * k, gap=100) for k, t in enumerate(rows)]
    lines.append(LN("the old river and a garden", 90, 156))                         # a sub-heading set across the table
    lines += [LN(t, 40, 170 + 14 * k, gap=100) for k, t in enumerate(["house |41 |600", "garden |3 |77", "river |9 |12", "old |14 |8"])]
    lines += [LN("the old river is in the garden today and the house is modern", 40, 240 + 14 * k) for k in range(8)]
    tabs, unsure = layout.find_tables(NoRules(), lines, 10)
    assert len(tabs) == 1 and not unsure, (len(tabs), unsure)
    assert [len(r) for r in tabs[0]["rows"]] == [3, 3, 3, 3, 1, 3, 3, 3, 3] and tabs[0]["header"] and not tabs[0]["partial"]
    bands = layout._bands(tabs[0]["rows"], 3)
    assert layout.by_bands(LN("house", 140, 300), bands, 3, 10, tabs[0]["rows"])[1]                         # a word standing in the second column goes there
    assert layout.by_bands(LN("the old river and a garden", 90, 300), bands, 3, 10, tabs[0]["rows"]) is None   # a line across the columns is not a row

def test_small_capital_titles_a_little_over_body_size_are_second_level_headings():
    import collections
    from pdf2epub import auto
    body = "the old river is in the garden today and the house is modern again"
    def SC(text, y, h=11.7):
        l = LN(text, 40, y, h=h)
        for w in l["words"]: w["sc"] = True
        return l
    def page(spec):                                    # (kind, text, space above): lines set down the page
        out = []; y = 60
        for kind, t, above in spec:
            y += above
            out.append(LN(t, 40, y) if kind == "p" else SC(t, y, 10 if kind == "sc-body" else 11.7) if kind.startswith("sc") else LN(t, 40, y, h=11.7))
        return out
    first = [("p", body, 14)] * 4 + [("sc", "garden and river", 30), ("p", body, 20)] + [("p", body, 14)] * 3           + [("sc", "other houses of the old", 30), ("sc", "river and garden", 12), ("p", body, 20)] + [("p", body, 14)] * 3           + [("sc-body", "modern house", 30), ("p", body, 20)] + [("p", body, 14)] * 2 + [("sc", "old garden", 14), ("p", body, 14)] + [("p", body, 14)] * 2           + [("big", "River today", 30), ("p", body, 20)] + [("p", body, 14)] * 3
    second = [("sc", "house and garden", 14), ("p", body, 20)] + [("p", body, 14)] * 6
    third = page([("p", body, 14)] * 5)                # an entry that runs on, set in from the margin, with a title straight after it
    y = third[-1]["y"]; third += [LN(body, 62, y + 14), LN("river", 62, y + 28), SC("old river", y + 58), LN(body, 40, y + 78)] + [LN(body, 40, y + 92 + 14 * k) for k in range(4)]
    pages = {0: (page(first), (400, 700)), 1: (page(second), (400, 700)), 2: (third, (400, 700))}
    chapters, bh = auto.build_blocks(pages, {}, auto.Hyphenator(), collections.Counter())
    text = lambda b: "".join(t for t, st in b.runs if "pb" not in st)
    blocks = [b for c in chapters for b in c["blocks"]]
    heads = [text(b) for b in blocks if b.kind == "h2"]
    assert heads == ["Garden and River", "Other Houses of the Old River and Garden", "House and Garden", "Old River"], heads     # a title over two lines is one heading
    assert len(chapters) == 1 and not [b for b in blocks if b.kind == "h1"], [c["title"] for c in chapters]         # a title first on its page does not open a new part
    paras = " ".join(text(b) for b in blocks if b.kind == "p")
    assert "modern house" in paras                     # small capitals at body size: not a title
    assert "old garden" in paras                       # no space round it: not a title
    assert "River today" in paras                      # the size test for ordinary type is where it was
    assert all("sc" in st for b in blocks if b.kind == "h2" for t, st in b.runs if t.strip() and "pb" not in st)
    runon = [b for b in blocks if b.kind == "verse"]
    assert len(runon) == 1 and len(runon[0].lines) == 1, [len(b.lines) for b in runon]      # the title at the margin shows the second line is set in: it runs on from the first
    top = auto.runs_html([b for b in blocks if b.kind == "h2"][2].runs, dict(pages=[], seen=set(), file=""))
    assert top == '<span epub:type="pagebreak" role="doc-pagebreak" id="pg2" aria-label=" Page 2. "></span><span class="sc">House and Garden</span>', top   # the page marker stays empty
    ln = auto.runs_html([["12", frozenset({"ln"})], ["river", frozenset({"sc"})], [" ", frozenset()], ["garden", frozenset({"sc"})]], dict(pages=[], seen=set(), file=""))
    assert ln == ' <span class="ln">12</span><span class="sc">river garden</span>', ln

def test_a_false_space_after_a_ligature_whose_second_letter_has_no_width_is_removed():
    import collections
    from pdf2epub import auto
    chars = []; x = [40.0]
    def put(c, w, dx=0.0):
        x[0] += dx; chars.append(dict(c=c, bbox=(x[0], 100, x[0] + w, 110), origin=(x[0], 108))); x[0] += w
    def word(t, dx=0.0):
        x[0] += dx
        for c in t: put(c, 5)
    def lig(a, b): put(a, 8); put(b, 0)                       # one glyph for both letters: the first carries its width, the second has none
    word("dri"); lig("f", "t"); put(" ", 2.5); word("ing", dx=-3.5)        # a space is stored, but the next letter stands against the ligature
    put(" ", 2.5); word("lo"); lig("f", "t"); put(" ", 2.5); word("und")   # a real space after the same pair
    put(" ", 2.5); word("ka"); put("´", 0, dx=-3); x[0] += 3; put(" ", 0.5); word("mo")   # an accent with no width is not a ligature: its space stays
    class Page:
        def get_text(self, kind): return dict(blocks=[dict(lines=[dict(dir=(1, 0), spans=[dict(size=10, font="Test-Regular", chars=chars)])])])
    stats = collections.Counter()
    lines = auto.text_layer_lines(Page(), 0, stats)
    got = [w["t"] for w in lines[0]["words"]]
    assert got == ["drifting", "loft", "und", "ka´", "mo"], got
    assert stats["phantom_spaces_removed"] == 1, stats

def test_a_word_broken_at_the_right_margin_does_not_end_its_paragraph():
    import collections
    from pdf2epub import auto
    body = "the old river is in the garden today and the house is modern again"
    lead = "the old river is in the garden today and the house is modern"
    rest = "and the old river is in the garden today and the house"
    spec = [(40, body, 14), (40, lead + " gar-", 14), (52, "den " + rest, 14), (40, body, 14),            # set in, but the line above stops inside a word: same paragraph
            (40, "the old river is in the hou-", 14), (52, "ses " + rest, 14), (40, body, 14),              # the line above is short: a new paragraph, as before
            (40, lead + " mod-", 14), (52, "Ern " + rest, 14), (40, body, 14),                              # a capital: new
            (40, lead + " riv-", 14), (52, "er " + rest, 44), (40, body, 14),                               # a blank line between: new
            (40, lead + " tod-", 14), (52, "ay " + rest, 14), (40, body, 14), (40, body, 14)]
    first = []; y = 60
    for n, (x, t, above) in enumerate(spec):
        y += above; first.append(LN(t, x, y, h=8 if n == 14 else 10))                                       # the last pair: the second line is in smaller type: new
    hung = [(40, body), (55, body), (55, body), (40, body), (55, body), (55, body),
            (40, body + " gar-"), (40, "den " + rest + " is modern"), (55, body), (55, body),               # two lines at the margin of a page of hanging entries: one entry
            (40, body), (55, body), (55, "river")]
    second = [LN(t, x, 74 + 14 * n) for n, (x, t) in enumerate(hung)]
    report = collections.Counter()
    chapters, bh = auto.build_blocks({0: (first, (400, 700)), 1: (second, (400, 700))}, {}, auto.Hyphenator(), report)
    text = lambda b: "".join(t for t, st in b.runs if "pb" not in st)
    paras = [text(b) for c in chapters for b in c["blocks"] if b.kind == "p"]
    assert [b.kind for c in chapters for b in c["blocks"]] == ["p"] * len(paras)
    assert sum("modern garden and the old" in p for p in paras) == 1, paras
    assert sum("again garden and the old" in p for p in paras) == 1, paras
    for start in ("ses and", "Ern and", "er and", "ay and"): assert any(p.startswith(start) for p in paras), (start, paras)
    for end in ("hou-", "mod-", "riv-", "tod-"): assert any(p.endswith(end) for p in paras), (end, paras)
    assert len(paras) == 5 + 4, len(paras)
    assert report["paragraphs_kept_whole_at_a_broken_word"] == 2, report

def test_a_gap_after_a_ligature_glyph_is_a_space_even_when_none_is_stored():
    import collections
    from pdf2epub import auto
    chars = []; x = [40.0]
    def put(c, w, dx=0.0):
        x[0] += dx; chars.append(dict(c=c, bbox=(x[0], 100, x[0] + w, 110), origin=(x[0], 108))); x[0] += w
    def word(t, dx=0.0):
        x[0] += dx
        for c in t: put(c, 5)
    word("sto"); put("ﬀ", 6); word("und", dx=2.5)             # no space is stored, but the next word stands a word space away
    put(" ", 2.5); word("sta"); put("ﬀ", 6); word("en")       # the same glyph inside a word: nothing between
    put(" ", 2.5); word("mu"); put("ﬀ", 6); word("er", dx=1.0)   # a little air after the glyph is not a space
    put(" ", 2.5); word("kam"); word("ora", dx=2.5)                # an ordinary letter, then the same gap: left as it was
    put(" ", 2.5); word("lo"); put("ﬁ", 5); put(" ", 2.5); word("rin")   # a stored space after a ligature is still one space
    class Page:
        def get_text(self, kind): return dict(blocks=[dict(lines=[dict(dir=(1, 0), spans=[dict(size=10, font="Test-Regular", chars=chars)])])])
    stats = collections.Counter()
    lines = auto.text_layer_lines(Page(), 0, stats)
    got = [w["t"] for w in lines[0]["words"]]
    assert got == ["stoff", "und", "staffen", "muffer", "kamora", "lofi", "rin"], got
    assert stats["spaces_restored_after_a_ligature"] == 1, stats
    assert stats["phantom_spaces_removed"] == 0, stats

def test_a_glyph_name_becomes_a_letter_only_when_all_of_it_is_understood():
    from pdf2epub import glyphnames as g
    assert g.char("epsilonlenisacute") == "ἔ" and g.char("etaasperiota") == "ᾑ" and g.char("omegaiota") == "ῳ"
    assert g.char("omicrongrave") == "ὸ" and g.char("Alphalenis") == "Ἀ" and g.char("iotaasperacute") == "ἵ"
    assert g.char("sigmaalt") == "ς" and g.char("lenis") == "᾿" and g.char("asperacute") == "῞"
    for name in ("tau", "Alpha", "period", "Zorblax", "subarch", "epsiloniota", "alphaLenis", "alphalenisx", "xalphalenis", "ALPHALENIS", "lenisiota", ""):
        assert g.char(name) is None, name                       # a plain letter is the PDF library's to read; the rest are not understood, or are no letter
    assert g.mapped_codes("1 begincodespacerange\n<00><ff>\nendcodespacerange\n2 beginbfrange\n<04><06><03b1>\n<10><10>[<03c7>]\nendbfrange\n1 beginbfchar\n<20> <0020>\nendbfchar") == {4, 5, 6, 16, 32}
    assert g.mapped_codes("1 beginbfchar\n<0020> <0020>\nendbfchar") is None      # two-byte codes: not a font this is for

def test_a_breathing_with_no_width_joins_the_letter_it_is_set_on():
    import collections
    from pdf2epub import auto, glyphnames as g
    A, E, T, CAP = "α", "ε", "τ", "Α"; LEN, ASPAC = g.char("lenis"), g.char("asperacute")
    chars = []; x = [40.0]
    def put(c, w=5.0, back=0.0):
        chars.append(dict(c=c, bbox=(x[0] - back, 100, x[0] - back + w, 110), origin=(x[0] - back, 108))); x[0] += w
    put(A); put(LEN, 0, back=2); put(T); put(" ", 2.5)            # after its letter, inside the letter's box
    put(LEN, 0); put(CAP); put(T); put(" ", 2.5)                  # before a capital, at the capital's left edge
    put(E); put(ASPAC, 0); put(T); put(" ", 2.5)                  # two marks in one glyph
    put(T); put(LEN, 0); put(T); put(" ", 2.5)                    # on a consonant: no such letter, so it stays a mark of its own
    put(A); put(LEN, 3); put(T)                                   # a breathing with a width of its own is not moved
    class Page:
        def get_text(self, kind): return dict(blocks=[dict(lines=[dict(dir=(1, 0), spans=[dict(size=10, font="Test-Greek", chars=chars)])])])
    stats = collections.Counter(); stats["_glyph_names"] = {"Test-Greek": {LEN, ASPAC}}
    got = [w["t"] for w in auto.text_layer_lines(Page(), 0, stats)[0]["words"]]
    assert got == ["ἀ" + T, "Ἀ" + T, "ἕ" + T, T + LEN + T, A + LEN + T], [ascii(w) for w in got]
    assert stats["characters_read_from_glyph_names"] == 5, stats
    stats = collections.Counter()                                 # the same glyphs in a font whose names were not used: nothing is joined
    got = [w["t"] for w in auto.text_layer_lines(Page(), 0, stats)[0]["words"]]
    assert got[0] == A + LEN + T and stats["characters_read_from_glyph_names"] == 0, [ascii(w) for w in got]

def test_the_benchmark_counts_paragraph_breaks_against_the_trusted_copy():
    import os, tempfile, zipfile
    from pdf2epub import bench
    def book(path, body):
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("OEBPS/content.opf", '<package><manifest><item id="nav" href="nav.xhtml"/><item id="c1" href="c1.xhtml"/></manifest><spine><itemref idref="nav"/><itemref idref="c1"/></spine></package>')
            z.writestr("OEBPS/nav.xhtml", "<html><body><p>nav words here</p><p>that must not count</p></body></html>")
            z.writestr("OEBPS/c1.xhtml", "<html><head><title>x</title></head><body>" + body + "</body></html>")
    with tempfile.TemporaryDirectory() as d:
        a, g = os.path.join(d, "a.epub"), os.path.join(d, "g.epub")
        book(a, '<h1>Vorna Tisk</h1>'
                '<p>morv taln esk pudo</p>'                                         # the copy runs on here: a false break
                '<p class="hang">rilm sote whab <i>kendu</i><sup><a href="#n3">3</a></sup></p>'      # a raised number at a break is not a word of the break
                '<p>cray lumo dest gant ilo fesh urb nolt</p>'                      # the copy breaks after "ilo": a missed break
                '<p>harn zzep</p>'                                                  # the copy has another word here: counted as neither
                '<p><span role="doc-pagebreak" id="p2"></span>quil amsto verd</p>')
        book(g, '<h1>Vorna Tisk</h1>'
                '<p>morv taln esk pudo rilm sote whab kendu<sup>7</sup></p>'
                '<div>cray lumo dest gant ilo</div>'
                '<p>fesh urb<br/>nolt</p>'                                          # a line break is not a paragraph break
                '<p>harn zzop quil amsto verd</p>')
        assert [len(b) for b in bench.blocks(a)] == [2, 4, 4, 8, 2, 3], bench.blocks(a)
        assert bench.blocks(g)[3] == ["fesh", "urb", "nolt"], bench.blocks(g)
        said = []; r = bench.compare(a, g, log=said.append)
        assert (r["breaks_auto"], r["breaks_gold"], r["breaks_same"], r["breaks_false"], r["breaks_missed"]) == (5, 4, 2, 1, 1), r
        assert r["auto_words"] == 24 and r["gold_words"] == 24 and r["matched"] == 22, r        # the word count is as before: raised numbers are words there
        assert len(said) == 2 and "1 false" in said[1] and "1 missed" in said[1], said
        r = bench.compare(a, a, log=lambda *x: None)
        assert (r["breaks_same"], r["breaks_false"], r["breaks_missed"]) == (5, 0, 0), r

if __name__ == "__main__":
    import datetime
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), f"{len(fns)} tests passed")
