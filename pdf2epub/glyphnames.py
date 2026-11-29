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
"""Greek letters read from the names a font gives its own glyphs.

Some PDFs set Greek in a font whose map to Unicode leaves out the accented letters. The text then comes out as
control codes, stray spaces or wrong Latin characters. The font's encoding often still names every glyph:
"epsilonlenisacute" is epsilon with a smooth breathing and an acute, "etaasperiota" is eta with a rough breathing
and an iota subscript. A name built that way says exactly which letter it is, so no reading of the page is needed.

A name is only used when all of it is understood: a Greek letter, then "lenis" or "asper", then "acute" or
"grave", then "iota". The letter and the marks come from Python's Unicode tables, and the result must be one
character. Two more kinds are known: "sigmaalt" (the sigma that ends a word), and a breathing that is a glyph of
its own ("lenis", "asperacute"), which is joined to the letter it is set on. Any other name is left alone, and
the character stays as it was.

A code the PDF already maps is never changed. The PDF file is not written to: the fuller map is added to the
copy in memory.
"""
import re, unicodedata

LETTERS = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split()
NAME = re.compile(r"(%s)(lenis|asper)?(acute|grave)?(iota)?" % "|".join(LETTERS))
ALONE = re.compile(r"(lenis|asper)(acute|grave)?")
MARK = {k: unicodedata.lookup(v) for k, v in dict(lenis="COMBINING COMMA ABOVE", asper="COMBINING REVERSED COMMA ABOVE", acute="COMBINING ACUTE ACCENT",
                                                   grave="COMBINING GRAVE ACCENT", iota="COMBINING GREEK YPOGEGRAMMENI").items()}
ORDER = [MARK[k] for k in ("lenis", "asper", "acute", "grave", "iota")]          # the order Unicode wants them in after the letter
SPACING = dict(lenis="PSILI", asper="DASIA", acute="OXIA", grave="VARIA")

def char(name):
    """The character a glyph name stands for, or None when the name is not fully understood (or is a plain letter, which the PDF library reads by itself)."""
    if name == "sigmaalt": return unicodedata.lookup("GREEK SMALL LETTER FINAL SIGMA")
    m = ALONE.fullmatch(name)
    if m: return unicodedata.lookup("GREEK " + " AND ".join(SPACING[p] for p in m.groups() if p))      # a breathing set as a glyph of its own
    if not name or not name[1:].islower(): return None
    m = NAME.fullmatch(name[0].lower() + name[1:])
    if not m or not any(m.groups()[1:]): return None
    base = unicodedata.lookup(("GREEK CAPITAL LETTER " if name[0].isupper() else "GREEK SMALL LETTER ") + m.group(1).upper())
    s = unicodedata.normalize("NFC", base + "".join(MARK[p] for p in m.groups()[1:] if p))
    return s if len(s) == 1 else None

ACCENTS = {char(a + b): "".join(MARK[p] for p in (a, b) if p) for a in ("lenis", "asper") for b in ("", "acute", "grave")}    # the glyph alone: the marks it puts on a letter

def _greek(c): return len(c) == 1 and c.isalpha() and unicodedata.name(c, "").startswith("GREEK")

def settle(chars, fonts):
    """The text of each character of a word, in order. A breathing that is a glyph with no width is joined to the Greek letter it is set on:
    the letter before it when it stands within that letter's box, else the letter after it. With neither it stays a mark of its own."""
    out = [c.c for c in chars]
    for k, c in enumerate(chars):
        if c.c not in ACCENTS or c.c not in fonts.get(c.font, ()) or c.x1 - c.x0 > 0.01 * c.size: continue
        for j in (k - 1, k + 1):
            if not (0 <= j < len(chars)) or chars[j].font != c.font or not _greek(out[j]) or not (chars[j].x0 - 0.5 <= c.x0 <= chars[j].x1 + 0.5): continue
            d = unicodedata.normalize("NFD", out[j]); marks = set(d[1:]) | set(ACCENTS[c.c])
            if not marks <= set(ORDER): continue
            s = unicodedata.normalize("NFC", d[0] + "".join(m for m in ORDER if m in marks))
            if len(s) == 1: out[j] = s; out[k] = ""; break
    return out

def differences(doc, xref):
    """{code: glyph name} from a simple font's /Encoding /Differences."""
    kind, val = doc.xref_get_key(xref, "Encoding")
    if kind == "xref": val = doc.xref_object(int(val.split()[0]), compressed=True)
    m = re.search(r"/Differences\s*(?:(\d+) 0 R|\[(.*?)\])", val, re.S)
    if not m: return {}
    arr = m.group(2) if m.group(2) is not None else doc.xref_object(int(m.group(1)), compressed=True)
    names = {}; code = 0
    for tok in re.findall(r"/[^\s/\[\]<>()]+|\d+", arr):
        if tok[0] == "/": names[code] = tok[1:]; code += 1
        else: code = int(tok)
    return names

def mapped_codes(cmap):
    """The one-byte codes a ToUnicode map gives a character for. None when the map is of a kind not understood here."""
    have = set(); src = []
    if "usecmap" in cmap: return None
    for body in re.findall(r"beginbfchar(.*?)endbfchar", cmap, re.S):
        for a in re.findall(r"<([0-9A-Fa-f]+)>\s*<[0-9A-Fa-f]*>", body): src.append(a); have.add(int(a, 16))
    for body in re.findall(r"beginbfrange(.*?)endbfrange", cmap, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(?:<[0-9A-Fa-f]*>|\[[^\]]*\])", body): src += [a, b]; have.update(range(int(a, 16), int(b, 16) + 1))
    return None if any(len(a) != 2 for a in src) else have

def _entries(new):
    rows = ["<%02x> <%s>" % (c, u.encode("utf-16-be").hex()) for c, u in sorted(new.items())]
    return "".join("%d beginbfchar\n%s\nendbfchar\n" % (len(rows[k:k + 100]), "\n".join(rows[k:k + 100])) for k in range(0, len(rows), 100))

def _one(doc, xref):
    if doc.xref_get_key(xref, "Type")[1] != "/Font" or doc.xref_get_key(xref, "Subtype")[1] not in ("/Type1", "/MMType1", "/TrueType"): return None
    names = differences(doc, xref)
    if not names: return None
    kind, val = doc.xref_get_key(xref, "ToUnicode"); cmap = ""
    if kind == "xref": cmap = doc.xref_stream(int(val.split()[0])).decode("latin-1")
    have = mapped_codes(cmap)
    if have is None: return None
    new = {c: char(n) for c, n in names.items() if 0 <= c < 256 and c not in have and char(n)}
    if not new: return None
    if "endcmap" in cmap: k = cmap.rindex("endcmap"); cmap = cmap[:k] + _entries(new) + cmap[k:]
    else: cmap = ("/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
                  "1 begincodespacerange\n<00> <ff>\nendcodespacerange\n" + _entries(new) + "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n")
    nx = doc.get_new_xref(); doc.update_object(nx, "<<>>"); doc.update_stream(nx, cmap.encode("latin-1")); doc.xref_set_key(xref, "ToUnicode", "%d 0 R" % nx)
    name = doc.xref_get_key(xref, "BaseFont")[1].lstrip("/")
    return re.sub(r"^[A-Z]{6}\+", "", name), set(new.values())

def apply(doc):
    """Give every font that names Greek glyphs the PDF has no character for a fuller map, in memory. Call it before any page is read.
    Returns {font name: the characters added}, for counting."""
    fonts = {}
    for xref in range(1, doc.xref_length()):
        try: got = _one(doc, xref)
        except Exception: got = None                       # an object that is not a font, or a damaged one: nothing is changed
        if got: fonts.setdefault(got[0], set()).update(got[1])
    return fonts
