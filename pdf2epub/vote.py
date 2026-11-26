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
"""Automatic proof-reading of OCR output, with no model in the loop.

Two engines read every page. Where they agree the word is accepted. Where they differ, rules pick a reading from
the book's own vocabulary and an English word list, and anything the rules cannot settle is flagged for a person.
"""
import re, difflib, collections

LIG = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}
MARKS = r"|\\_~«»§¢£¥©®°¬"
NOISE = re.compile(r"^[" + re.escape(MARKS) + r"‘’'`.,:;\-—]*[" + re.escape(MARKS) + r"][" + re.escape(MARKS) + r"‘’'`.,:;\-—]*$")
LETTERS = re.compile(r"[^\W\d_]+")

def norm(t):
    for a, b in LIG.items(): t = t.replace(a, b)
    t = re.sub(r"[—–-]+", "-", t); t = re.sub(r"[‘’'`′]", "'", t); return re.sub(r"[“”\"]", '"', t)
def tidy(t):
    for a, b in LIG.items(): t = t.replace(a, b)
    t = t.replace("'", "’"); t = re.sub(r"(?<=\d)-(?=\d)", "–", t); t = re.sub(r"(?<=\w)-{2,}(?=\w)", "—", t)
    return t

class Voter:
    def __init__(s, in_english):
        s.en = in_english; s.vocab = collections.Counter(); s.forms = collections.Counter(); s.flags = []; s.stats = collections.Counter(); s.prev_hyphen = False

    def learn(s, A_lines, B_lines):
        """Words both engines read the same way become the book's vocabulary."""
        a = [norm(w["t"]) for l in A_lines for w in l["words"]]; b = [norm(w["t"]) for l in B_lines for w in l["words"]]
        if not b:
            for t in a:
                for p in LETTERS.findall(t): s.vocab[p.lower()] += 0.5; s.forms[p] += 0.5
            return
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal":
                for t in a[i1:i2]:
                    for p in LETTERS.findall(t): s.vocab[p.lower()] += 1; s.forms[p] += 1

    def known(s, p):
        if len(p) == 1: return p in "aAI" or p.isupper()
        return s.vocab[p.lower()] >= 2 or s.en(p)
    def score(s, text):
        """Share of the letters that sit in known words, less a penalty for marks that do not belong in a word."""
        ps = LETTERS.findall(text); n = sum(len(p) for p in ps)
        if not n: return 1.0 if re.fullmatch(r"[\d\s.,;:()\-–—’'*]+", text) else 0.5
        v = sum(len(p) for p in ps if s.known(p)) / n
        if re.search(r"[^\W\d_]\d|\d[^\W\d_](?!h\b|t\b|d\b)", re.sub(r"\d+(st|nd|rd|th)s?\b", "", text)): v -= 0.5
        if re.search(r"[a-z][A-Z]", text): v -= 0.3
        if re.search(r"[^\W\d_][^\w\s\-—–’'.,;:!?()*\"“”‘][^\W\d_]", text): v -= 0.5
        return v

    def flag(s, prio, why, page, w, a, b, chosen):
        s.flags.append(dict(prio=prio, why=why, page=page, x=w["x"], y=w["y"], w=w["w"], h=w["h"], a=a, b=b, chosen=chosen)); s.stats[why] += 1

    def page(s, i, A_lines, B_lines):
        """Returns A_lines with readings settled. Adds flags for a person to look at."""
        A = [w for l in A_lines for w in l["words"]]
        for l in A_lines:
            ws = l["words"]
            for k, w in enumerate(ws):       # a bar inside a line is the letter I; at the edge it is the page shadow
                if w["t"] == "|" and 0 < k < len(ws) - 1: w["t"] = "I"; s.stats["bar read as I"] += 1
        if B_lines:
            B = [w for l in B_lines for w in l["words"]]
            a = [norm(w["t"]) for w in A]; b = [norm(w["t"]) for w in B]
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
                if tag == "equal":
                    for w in A[i1:i2]: w["agreed"] = True
                    continue
                ta, tb = " ".join(a[i1:i2]), " ".join(b[j1:j2])
                if ta == tb: continue
                if i1 == i2:
                    if re.search(r"\w{3}", tb) and min(w["c"] for w in B[j1:j2]) >= 90: s.flag(2, "second engine saw an extra word", i, B[j1], "", tb, "")
                    continue
                first = A[i1]
                if j1 == j2:
                    if all(NOISE.match(w["t"]) or not re.search(r"\w", w["t"]) for w in A[i1:i2]) and max(w["c"] for w in A[i1:i2]) < 80:
                        for w in A[i1:i2]: w["drop"] = True
                        s.stats["stray mark dropped"] += 1
                    elif min(w["c"] for w in A[i1:i2]) < 70: s.flag(2, "word seen by one engine only", i, first, ta, "", ta)
                    continue
                ca, cb = re.sub(r"\W", "", ta), re.sub(r"\W", "", tb)
                sa, sb = s.score(" ".join(w["t"] for w in A[i1:i2])), s.score(" ".join(w["t"] for w in B[j1:j2]))
                take_b = False
                if ta.replace(" ", "") == tb.replace(" ", ""):                       # same letters, different spacing
                    take_b = sb > sa; why = "word spacing"
                    if max(sa, sb) < 1: s.flag(2, "spacing unclear", i, first, ta, tb, tb if take_b else ta)
                elif ca == cb:                                                     # punctuation only
                    why = "punctuation"
                    star = "*" in ta or "*" in tb
                    if "*" in tb and "*" not in ta: take_b = True
                    if re.search(r"[^\W\d_]['\"][^\W\d_s]", tb) and not re.search(r"[^\W\d_]['\"][^\W\d_]", ta): s.flag(2, "possible accent mark", i, first, ta, tb, ta)
                    elif not star and re.sub(r"['\"\- ]", "", ta) != re.sub(r"['\"\- ]", "", tb): s.flag(2, "punctuation differs", i, first, ta, tb, ta)
                elif ca.lower() == cb.lower():                                     # capitals only
                    why = "capitals"
                    fa, fb = s.forms[ca], s.forms[cb]
                    if fb > fa or (fa == fb and cb.isupper() and len(cb) <= 3 and not ca.isupper()): take_b = True
                    if fa == fb and not take_b: s.flag(3, "capitals differ", i, first, ta, tb, ta)
                else:                                                              # different letters
                    why = "letters"; take_b = sb > sa + 0.01
                    conf_a, conf_b = min(w["c"] for w in A[i1:i2]), min(w["c"] for w in B[j1:j2])
                    if take_b and (re.search(r"['’] \w\b", " ".join(w["t"] for w in B[j1:j2])) or (conf_a >= 90 and conf_b < conf_a - 10)):
                        take_b = False; s.flag(2, "second engine has a dictionary word, first engine is surer", i, first, ta, tb, ta)
                    if not take_b and ta[:1] == "l" and tb[:1] == "I" and ta[1:] == tb[1:] and not s.known(ca): take_b = True
                    if abs(sa - sb) <= 0.01 or max(sa, sb) < 1: s.flag(1, "engines disagree, no clear winner", i, first, ta, tb, tb if take_b else ta)
                s.stats["settled: " + why + (" (second engine)" if take_b else " (first engine)")] += 1
                if take_b:
                    first["t"] = " ".join(w["t"] for w in B[j1:j2])
                    for w in A[i1 + 1:i2]: w["drop"] = True
        out = []
        for l in A_lines:
            ws = [w for w in l["words"] if not w.get("drop")]
            ws = [w for k, w in enumerate(ws) if not (NOISE.match(w["t"]) and (k == 0 or k == len(ws) - 1 or w["c"] < 60))]
            for k, w in enumerate(ws):
                t = tidy(w["t"])
                if re.fullmatch(r"\W*[a-z]{4,}\W*", t) and not t.rstrip().endswith("-") and not (k == 0 and s.prev_hyphen) and not s.known(re.sub(r"\W", "", t)):
                    s.flag(2, "word not in the dictionary or elsewhere in the book", i, w, t, "", t)
                t = re.sub(r"^(\d)[oO](th|ths)\b", r"\g<1>0\2", t)
                m = re.match(r"^(\W*)l([a-z]+)(.*)$", t)                           # lower-case l read for capital I
                if m and not s.known("l" + m.group(2)) and (s.forms["I" + m.group(2)] >= 1): t = m.group(1) + "I" + m.group(2) + m.group(3); s.stats["l read as I"] += 1
                w["t"] = t
                if not w.get("agreed") and w["c"] < 75 and s.score(t) < 1 and re.search(r"\w", t): s.flag(2, "low confidence, unknown word", i, w, t, "", t)
                if re.search(r"[" + re.escape(MARKS) + r"]", t): s.flag(1, "odd character", i, w, t, "", t)
                elif re.search(r"[a-z][A-Z][a-z]|[A-Z][a-z][A-Z]", t) and s.score(t) < 1: s.flag(1, "mixed capitals", i, w, t, "", t)
            if ws:
                s.prev_hyphen = ws[-1]["t"].rstrip().endswith("-")
                l = dict(l); l["words"] = ws; l["x0"] = ws[0]["x"]; l["x1"] = ws[-1]["x"] + ws[-1]["w"]; out.append(l)
        return out
