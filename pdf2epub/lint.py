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
"""Lint an EPUB the way a careful production house would: text hygiene, typography, structure, numbering.
Run through the command line:  python -m pdf2epub check PROFILE BOOK.pdf BOOK.epub
ERROR = must fix, WARN = look at it, INFO = recorded for the reader."""
import sys, re, zipfile, html, collections, datetime, unicodedata
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import Hyphenator
H = Hyphenator()

def text_nodes(x):
    """Text of a document: inline tags vanish, block boundaries become a separator."""
    body = x.split("<body", 1)[1]
    body = re.sub(r"</?(?:i|b|span|sup|sub|a|dfn|em|strong)\b[^>]*>", "", body)
    return html.unescape(re.sub(r"<[^>]+>", "\x00", body))

def roman_val(s):
    v = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}; t = 0
    for a, b in zip(s, s[1:] + " "): t += -v[a] if b in v and v[b] > v[a] else v[a]
    return t

def lint(path):
    z = zipfile.ZipFile(path); out = []
    def add(level, msg, items=None):
        out.append((level, msg, items or []))
    files = {n: z.read(n).decode() for n in z.namelist() if n.endswith(".xhtml")}
    content = {n: x for n, x in files.items() if "/text/" in n and "cover" not in n}
    alltext = "\x00".join(text_nodes(x) for x in content.values())
    spaced = re.sub(r"\x00+", " ", alltext)
    flow = re.sub(r"\x00+", "\n", alltext)
    # ---------------- text hygiene
    for name, pat in (("ligature characters", r"[ﬀ-ﬆ]"), ("private-use characters", r"[-]"), ("replacement characters", "�"),
                      ("control characters", r"[\x01-\x08\x0b\x0c\x0e-\x1f]"), ("soft hyphens", "­"), ("stray spacing accents", r"[ˇ¯˘˙](?=[^\W\d_])|(?<=[^\W\d_])[ˇ¯˘˙]")):
        hits = re.findall(pat, flow)
        add("ERROR" if hits else "OK", f"{name}: {len(hits)}")
    hits = re.findall(r"[^\x00]{0,12}  +[^\x00]{0,12}", alltext)
    add("WARN" if hits else "OK", f"double spaces inside a text run: {len(hits)}", hits[:5])
    hits = [h for h in re.findall(r"\w+ [,;:!?](?!\S*\))", flow)]
    add("WARN" if hits else "OK", f"space before , ; : ! ?: {len(hits)}", hits[:8])
    hits = re.findall(r"[a-z]{2,}[,;][a-z]{2,}", flow)
    add("WARN" if hits else "OK", f"missing space after comma or semicolon: {len(hits)}", hits[:8])
    hits = re.findall(r"[a-z]{3,}\.[A-Z][a-z]{2,}", flow)
    hits = [h for h in hits if not re.search(r"\.(Com|Org|Edu|Html)", h)]
    add("WARN" if hits else "OK", f"missing space after full stop: {len(hits)}", hits[:8])
    # ---------------- typography
    add("INFO", f"straight double quotes: {flow.count(chr(34))}; straight apostrophes: {len(re.findall(chr(39), flow))}")
    bal = [(n[-22:], x.count("“") - x.count("”")) for n, x in ((n, text_nodes(x)) for n, x in content.items())]
    bad = [b for b in bal if abs(b[1]) > 2]
    add("WARN" if bad else "OK", f"sections whose opening and closing double quotes differ by more than 2: {len(bad)}", bad[:6])
    hits = re.findall(r"(?<![.\u00a0] )(?<![.\u00a0])\.(?: \.){2,3}(?! \.)(?!\.)", flow)
    add("WARN" if hits else "OK", f"short ellipses that could break across lines: {len(hits)}")
    hits = re.findall(r"\b(?:ll?|pp?|no)\. \d", flow)
    add("WARN" if hits else "OK", f"abbreviation and number that could separate (l. 12, p. 4): {len(hits)}", hits[:5])
    # ---------------- words
    words = collections.Counter(re.findall(r"\b[a-z]{6,}\b", spaced))
    def splits(w):
        for i in range(2, len(w) - 1):
            a, b = w[:i], w[i:]
            if (H.in_en(a) or a in ("a", "i")) and len(a) >= 2 and len(b) >= 3 and (H.in_en(b) or any(H.in_en(b[:j]) and H.in_en(b[j:]) for j in range(2, len(b) - 1))): return True
        return False
    allw = collections.Counter(w.lower() for w in re.findall(r"[^\W\d_]+", spaced))
    hyph = collections.Counter(w.lower() for w in re.findall(r"\b[a-z]+-[a-z]+\b", spaced))
    susp = sorted(w for w, n in hyph.items() if n == 1 and allw[w.replace("-", "")] >= 2 and H.in_en(w.replace("-", "")))
    add("INFO", f"hyphenated once but written solid elsewhere (possible line-break hyphen kept): {len(susp)}", susp[:25])
    glued = sorted(w for w, n in words.items() if n <= 2 and not H.in_en(w) and splits(w) and len(w) >= 11)
    add("INFO", f"long rare words not in the dictionary that split into dictionary words (possible run-together): {len(glued)}", glued[:25])
    # ---------------- structure
    empties = sum(len(re.findall(r"<(p|i|b|h\d|li|dd|dt|figcaption)\b[^>]*>\s*</\1>", x)) for x in content.values())
    add("ERROR" if empties else "OK", f"empty elements: {empties}")
    imgs = [(n[-14:], m) for n, x in files.items() for m in re.findall(r"<img\b[^>]*>", x)]
    noalt = [i for i in imgs if not re.search(r'alt="[^"]{12,}"', i[1])]
    add("ERROR" if noalt else "OK", f"images: {len(imgs)}; without a real description: {len(noalt)}", [i[0] for i in noalt][:5])
    dup = []
    for n, x in files.items():
        c = collections.Counter(re.findall(r'\bid="([^"]+)"', x)); dup += [(n[-14:], k) for k, v in c.items() if v > 1]
    add("ERROR" if dup else "OK", f"duplicate ids: {len(dup)}", dup[:5])
    langless = [n for n, x in files.items() if not re.search(r'<html[^>]*\blang="', x)]
    add("ERROR" if langless else "OK", f"documents without a language: {len(langless)}")
    tables = [m for x in content.values() for m in re.findall(r"<table\b[^>]*>.*?</table>", x, flags=re.S)]
    nohead = [t for t in tables if "<th" not in t]
    add("ERROR" if nohead else "OK", f"tables: {len(tables)}; without header cells: {len(nohead)}")
    # ---------------- page markers
    nav = files[[n for n in files if n.endswith("nav.xhtml")][0]]
    pl = re.search(r'epub:type="page-list".*?</nav>', nav, re.S)
    labs = re.findall(r">([^<]+)</a>", pl.group(0)) if pl else []
    nums = [(roman_val(l), "r") if re.fullmatch(r"[ivxlc]+", l) else (int(l), "a") for l in labs if re.fullmatch(r"[ivxlc]+|\d+", l)]
    gaps = []; back = []
    for (a, ka), (b, kb), la, lb in zip(nums, nums[1:], labs, labs[1:]):
        if ka == kb and b <= a: back.append(f"{la}>{lb}")
        elif ka == kb and b != a + 1: gaps.append(f"{la}→{lb}")
    add("ERROR" if back else "OK", f"page markers: {len(labs)}; out of order: {len(back)}", back[:5])
    add("INFO", f"page-number gaps (blank or part-title pages, and pages replaced by the linked contents): {len(gaps)}", gaps[:20])
    # ---------------- notes
    groups = collections.defaultdict(list)
    for x in content.values():
        for m in re.finditer(r'id="(?:fn|n)-(?:([a-z0-9-]+?)-)?(\d+)"', x): groups[m.group(1) or "footnotes"].append(int(m.group(2)))
    badn = [k for k, v in groups.items() if sorted(v) != list(range(1, len(v) + 1))]
    add("ERROR" if badn else "OK", f"note groups: {len(groups)}, notes: {sum(map(len, groups.values()))}; groups not numbered 1..N without gaps: {len(badn)}", badn[:5])
    refs = collections.Counter(m for x in content.values() for m in re.findall(r'href="[^"#]*#((?:fn|n)-[^"]+)"', x) )
    ids = {m.group(0)[4:-1] for x in content.values() for m in re.finditer(r'id="(?:fn|n)-[^"]+"', x)}
    unref = sorted(i for i in ids if refs[i] == 0)
    add("ERROR" if unref else "OK", f"notes never referenced from the text: {len(unref)}", unref[:5])
    # ---------------- line numbering
    anomalies = []
    for n, x in sorted(content.items()):
        v = [int(m) for m in re.findall(r'<span class="vn">(\d+)[′\']?</span>', x)]
        seq = [(a, b) for a, b in zip(v, v[1:]) if b <= a and b > 5]
        anomalies += [f"{n[-28:-6]}: {a} then {b}" for a, b in seq]
    add("WARN" if anomalies else "OK", f"verse line numbers that go backwards within a poem: {len(anomalies)}", anomalies[:6])
    anomalies = []
    for n, x in sorted(content.items()):
        prev = None; seg = None
        for m in re.finditer(r'<p class="tl">(?:<span[^>]*></span>)*<span class="ln">([A-Z]?)(\d+)[a-z]?(?:–(\d+))?', x):
            a = int(m.group(2)); e = m.group(3)
            end = a if not e else (int(str(a)[:len(str(a)) - len(e)] + e) if len(e) < len(str(a)) else int(e))
            if prev is not None and m.group(1) == seg and (a <= prev or end < a): anomalies.append(f"{n[-10:-6]}: {m.group(0)[m.group(0).rfind('>') + 1:]} after {prev}")
            prev, seg = max(end, a), m.group(1)
    add("INFO", f"translation line labels that overlap or go backwards (as printed): {len(anomalies)}", anomalies[:8])
    # ---------------- metadata
    opf = z.read([n for n in z.namelist() if n.endswith(".opf")][0]).decode()
    need = ["dc:title", "dc:creator", "dc:language", "dc:identifier", "dcterms:modified", "schema:accessMode", "schema:accessModeSufficient", "schema:accessibilityFeature", "schema:accessibilityHazard", "schema:accessibilitySummary", "pageBreakSource"]
    missing = [k for k in need if k not in opf]
    add("ERROR" if missing else "OK", f"required and accessibility metadata missing: {len(missing)}", missing)
    return out

if __name__ == "__main__":
    res = lint(sys.argv[1])
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c = collections.Counter(l for l, m, i in res)
    lines = [f"{stamp} lint {sys.argv[1].split('/')[-1]}: {c['ERROR']} errors, {c['WARN']} warnings, {c['INFO']} notes, {c['OK']} checks passed"]
    for level, msg, items in res:
        if level != "OK": lines.append(f"  {level:5} {msg}" + (f"  e.g. {items}" if items else ""))
    print("\n".join(l[:330] for l in lines))
    if len(sys.argv) > 2: open(sys.argv[2], "w").write("\n".join(lines) + "\n" + "\n".join(f"  OK    {m}" for l, m, i in res if l == "OK") + "\n")
