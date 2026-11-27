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
"""Real letters for the private-use characters of "expert" fonts.

Old-style digits and small capitals used to be sold as a separate expert font. Adobe gave those glyphs fixed
private-use code points, and published them in the Adobe Glyph List (github.com/adobe-type-tools/agl-aglfn,
glyphlist.txt: "zerooldstyle;F730", "Asmall;F761" and so on). A PDF set in such a font hands out those code points
instead of letters. The table below is that published list, turned back into the letters it stands for.

It is only used for fonts whose names mark them as expert, small-capital or old-style-figure sets. In any other
font a private-use character is left alone and counted, because there it could mean anything.
"""
import re

EXPERT_NAME = re.compile(r"Exp(ert)?(?![a-z])|(?<=[a-z\-])SC(?=$|[-,+])|OsF|SmallCap|Smcp")

def _table():
    t = {}
    for k in range(10): t[0xF730 + k] = (str(k), "")                       # zerooldstyle .. nineoldstyle
    # Small capitals are kept as ordinary lower-case letters and marked "sc"; the EPUB shows them with CSS small caps.
    # Capital letters in the text would make a screen reader spell some of these words out letter by letter.
    for k in range(26): t[0xF761 + k] = (chr(97 + k), "sc")                # Asmall .. Zsmall
    for o in list(range(0xF7E0, 0xF7F7)) + list(range(0xF7F8, 0xF800)):    # Agravesmall .. Ydieresissmall (the Latin-1 letters, as small capitals)
        t[o] = (chr(o - 0xF700), "sc")
    t.update({0xF6F9: ("ł", "sc"), 0xF6FA: ("œ", "sc"), 0xF6FD: ("š", "sc"), 0xF6FF: ("ž", "sc"),      # Lslashsmall OEsmall Scaronsmall Zcaronsmall
              0xF721: ("!", ""), 0xF724: ("$", ""), 0xF726: ("&", ""), 0xF73F: ("?", ""), 0xF7A1: ("¡", ""), 0xF7A2: ("¢", ""), 0xF7BF: ("¿", ""),
              0xF6DC: ("1", ""), 0xF6DE: ("–", ""), 0xF6D9: ("©", ""), 0xF6DA: ("®", ""), 0xF6DB: ("™", ""), 0xF8E8: ("®", ""), 0xF8E9: ("©", ""), 0xF8EA: ("™", ""),
              0xF6BE: ("ȷ", ""), 0xF6BF: ("LL", ""), 0xF6C0: ("ll", ""),
              0xF6E2: (",", "sup"), 0xF6E8: (".", "sup"), 0xF6E6: ("-", "sup"), 0xF6E4: ("$", "sup"), 0xF6E0: ("¢", "sup")})
    for o, c in zip(range(0xF6E9, 0xF6F4), "abdeilmorst"): t[o] = (c, "sup")   # asuperior .. tsuperior
    return t
ADOBE = _table()

def is_expert(font): return bool(EXPERT_NAME.search(font or ""))

def fix(c, font):
    """(real text, kind) for a private-use character of an expert font, else None. kind is "", "sc" (small capital, given as a lower-case letter) or "sup" (raised)."""
    if len(c) != 1 or not (0xF6BE <= ord(c) <= 0xF8FF) or not is_expert(font): return None
    return ADOBE.get(ord(c))
