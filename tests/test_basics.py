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

if __name__ == "__main__":
    import datetime
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), f"{len(fns)} tests passed")
