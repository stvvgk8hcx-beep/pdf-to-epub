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
"""Safe typographic refinements applied to text as it is written out. Nothing here changes a letter or a word."""
import re
NBSP = " "
_ELL = re.compile(r"(?<![. ] )(?<![. ])\.(?: \.){2,3}(?! \.)(?!\.)")       # a 3- or 4-dot lacuna/ellipsis, not a dot leader
_ABBR = re.compile(r"\b(ll?|pp?|nos?|vols?|chaps?|figs?|cols?|nn?|c|ca|cf|ed|eds)\. (?=[\divxlc])", re.I)
def typo(t):
    t = _ELL.sub(lambda m: m.group(0).replace(" ", NBSP), t)      # keep the dots of an ellipsis on one line
    t = _ABBR.sub(lambda m: m.group(0)[:-1] + NBSP, t)            # keep "l. 138", "p. 47", "no. 5" together
    return t
