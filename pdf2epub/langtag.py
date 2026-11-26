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
"""Mark non-English titles (in italics or in quotation marks) with their language, for text-to-speech."""
import re
from lingua import Language, LanguageDetectorBuilder
_LANGS = {Language.ENGLISH: "en", Language.GERMAN: "de", Language.FRENCH: "fr", Language.ITALIAN: "it", Language.DUTCH: "nl", Language.SPANISH: "es", Language.LATIN: "la"}
_DET = LanguageDetectorBuilder.from_languages(*_LANGS).build()
LOG = []
_EN_ONLY = {"the", "of", "and", "from", "with", "to", "by", "its", "their", "this", "that"}
_STOP = {"de": {"der", "die", "das", "und", "des", "dem", "den", "zu", "zur", "zum", "von", "für", "aus", "ihre", "ihrem", "im", "auf", "seines", "seinem", "samt", "eine", "einer"},
         "fr": {"le", "la", "les", "des", "du", "de", "et", "à", "dans", "sur", "aux", "une", "un", "quelques", "avant", "notre"},
         "it": {"il", "la", "le", "di", "del", "della", "e", "nel", "nella", "dei", "delle"}, "es": {"el", "la", "los", "las", "del", "de", "y", "en"},
         "nl": {"het", "van", "een", "en", "de", "der"}, "la": set()}

def detect(text):
    """ISO code of a clearly non-English passage, else None. Conservative: needs 3+ words and high confidence."""
    words = re.findall(r"[^\W\d_]{2,}", text)
    if len(words) < 3: return None
    conf = {_LANGS[c.language]: c.value for c in _DET.compute_language_confidence_values(text)}
    best = max(conf, key=conf.get)
    if best == "en" or conf[best] < 0.9 or conf.get("en", 0) > 0.05: return None
    low = [w.lower() for w in re.findall(r"[^\W\d_]+", text)]
    if any(w in _EN_ONLY for w in low): return None            # names can look foreign; English function words settle it
    has_stop = any(w in _STOP.get(best, ()) for w in low)
    if not (has_stop or (conf[best] >= 0.98 and best in ("de", "fr")) or (conf[best] >= 0.99 and best == "la" and len(words) >= 4)): return None
    LOG.append((best, round(conf[best], 2), text[:70]))
    return best

_QUOTE = re.compile(r"(“[^”]{12,}”|‘[^’]{12,}’(?![^\W\d_]))")
def tag_runs(runs):
    """runs: [[text, styleset], ...] -> same, with 'lang:xx' added to styles of foreign titles."""
    out = []
    k = 0
    runs = [list(r) for r in runs]
    while k < len(runs):
        t, st = runs[k]
        st = frozenset(st)
        if st & {"pb", "img", "fn"}: out.append([t, st]); k += 1; continue
        if "i" in st:
            lg = detect(t)
            out.append([t, frozenset(st | {"lang:" + lg})] if lg else [t, st]); k += 1; continue
        pos = 0
        for m in _QUOTE.finditer(t):
            lg = detect(m.group(0)[1:-1])
            if not lg: continue
            if m.start() > pos: out.append([t[pos:m.start()], st])
            out.append([m.group(0), frozenset(st | {"lang:" + lg})]); pos = m.end()
        if pos < len(t): out.append([t[pos:], st])
        k += 1
    return out
