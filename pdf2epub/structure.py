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
"""Structure passes that run after the blocks are built: link notes to their numbers, and test the result against the book's own contents page.

Each pass returns checks: (level, text) where level is "ok", "warn" or "fail". They are the tool's own opinion of its work.
"""
import re

def fold(s): return re.sub(r"[\W_]", "", s.lower())
def text_of(runs): return "".join(t for t, st in runs if "pb" not in st and "ln" not in st)

def each_run_list(ch):
    for b in ch["blocks"]:
        if b.kind == "verse":
            for ln in b.lines: yield b, ln
        elif b.kind == "list":
            stack = [b]
            while stack:                                       # lists inside lists too
                lb = stack.pop()
                for it in lb.items: yield b, it
                for inner in getattr(lb, "subs", {}).values(): stack += inner
        elif b.kind == "table":
            if b.caption: yield b, b.caption
            for row in b.rows:
                for cell in row: yield b, cell
        elif b.kind == "figure": yield b, b.caption
        else: yield b, b.runs

PART_KINDS = {   # folded title -> (epub:type, ARIA role, landmark label)
    "preface": ("preface", "doc-preface", "Preface"), "foreword": ("foreword", "doc-foreword", "Foreword"), "introduction": ("introduction", "doc-introduction", None),
    "acknowledgments": ("acknowledgments", "doc-acknowledgments", "Acknowledgments"), "acknowledgements": ("acknowledgments", "doc-acknowledgments", "Acknowledgments"),
    "bibliography": ("bibliography", "doc-bibliography", "Bibliography"), "references": ("bibliography", "doc-bibliography", "Bibliography"), "workscited": ("bibliography", "doc-bibliography", "Bibliography"),
    "index": ("index", "doc-index", "Index"), "glossary": ("glossary", "doc-glossary", "Glossary"), "afterword": ("afterword", "doc-afterword", None), "epilogue": ("epilogue", "doc-epilogue", None),
    "prologue": ("prologue", "doc-prologue", None), "conclusion": ("conclusion", "doc-conclusion", None), "dedication": ("dedication", "doc-dedication", "Dedication"),
}
def part_kind(ch):
    """What a part of the book is, from how it was recognised or from its title: (epub:type, ARIA role or None, landmark label or None)."""
    t = ch.get("type")
    if t == "titlepage": return ("titlepage", None, "Title page")
    if t == "copyright-page": return ("copyright-page", None, "Copyright")
    if t == "dedication": return ("dedication", "doc-dedication", "Dedication")
    f = fold(ch["title"])
    if f in PART_KINDS: return PART_KINDS[f]
    if is_notes(ch): return ("endnotes", "doc-endnotes", "Notes")
    if re.fullmatch(r"appendix[ivxlc\d]{0,4}|appendi(x|ces).{0,40}", f) and f.startswith("append"): return ("appendix", "doc-appendix", None)
    return ("chapter", "doc-chapter", None)

COPYRIGHT_SIGNS = (r"©|\bcopyright\b", r"all rights reserved", r"\bisbn\b", r"library of congress|cataloguing in publication|cataloging-in-publication|cataloging in publication|british library",
                   r"\bprinted in\b", r"first published|published by|first edition")
def front_matter(pages, title_page=None, first=16):
    """Recognise the title page, the copyright page and a dedication among the first pages. Returns {page index: kind}.

    The copyright page is the first early page with two or more of the usual signs (the © sign or the word, "all rights
    reserved", an ISBN, a library's cataloguing note, where it was printed, who published it). A dedication is a page of a
    few words soon after it that opens "For", "To", "In memory of" or "Dedicated to".
    """
    out = {}; order = sorted(pages)[:first]
    if title_page is not None: out[title_page] = "titlepage"
    cp = None
    for i in order:
        t = " ".join(" ".join(w["t"] for w in l["words"]) for l in pages[i][0]).lower()
        if i != title_page and sum(1 for sign in COPYRIGHT_SIGNS if re.search(sign, t)) >= 2: cp = i; out[i] = "copyright-page"; break
    for i in order:
        if i in out or (title_page is not None and i <= title_page) or (cp is not None and i < cp): continue
        lines = pages[i][0]; t = " ".join(" ".join(w["t"] for w in l["words"]) for l in lines).strip()
        if 1 <= len(lines) <= 5 and 2 <= len(t.split()) <= 30 and re.match(r"(for|to|in memory of|in memoriam|dedicated to)\b", t, re.I) and not re.search(r"contents", t, re.I): out[i] = "dedication"; break
    return out

def is_notes(ch): return fold(ch["title"]) in ("notes", "endnotes", "notestothetext") or fold(ch["title"]).startswith("notes")

def sequences(values, look=8):
    """Split a stream of numbers into runs that count 1, 2, 3 ... and ignore numbers that do not belong.

    A number that breaks the count is skipped when the count resumes within the next few numbers.
    A 1 starts a new run only when the old run does not resume. Returns lists of positions.
    """
    groups = []; cur = []; last = 0; strays = 0
    for p, n in enumerate(values):
        if cur and n == last + 1: cur.append(p); last = n; continue
        if cur and n == last: cur.append(p); continue                      # the same note cited twice
        ahead = values[p + 1:p + 1 + look]
        resumes = cur and (last + 1) in ahead and not (n == 1 and 2 in ahead[:2] and last + 1 != 2)
        if resumes: strays += 1; continue
        if n == 1:
            if cur: groups.append(cur)
            cur = [p]; last = 1
        elif cur and 0 < n - last <= 2: cur.append(p); last = n            # one or two numbers were missed
        else: strays += 1
    if cur: groups.append(cur)
    return [g for g in groups if len(g) >= 3], strays

def _pair(A, B):
    """Pair two lists of sequence lengths in order, letting either side have a sequence the other lacks."""
    INF = 1e9; cost = [[INF] * (len(B) + 1) for _ in range(len(A) + 1)]; back = {}
    cost[0][0] = 0
    for i in range(len(A) + 1):
        for j in range(len(B) + 1):
            if cost[i][j] >= INF: continue
            if i < len(A) and j < len(B):
                d = abs(A[i] - B[j]) / max(A[i], B[j])
                if d <= 0.12 and cost[i][j] + d < cost[i + 1][j + 1]: cost[i + 1][j + 1] = cost[i][j] + d; back[(i + 1, j + 1)] = (i, j, "m")
            if i < len(A) and cost[i][j] + 0.5 < cost[i + 1][j]: cost[i + 1][j] = cost[i][j] + 0.5; back[(i + 1, j)] = (i, j, "a")
            if j < len(B) and cost[i][j] + 0.5 < cost[i][j + 1]: cost[i][j + 1] = cost[i][j] + 0.5; back[(i, j + 1)] = (i, j, "b")
    pairs = []; i, j = len(A), len(B)
    while (i, j) in back:
        pi, pj, kind = back[(i, j)]
        if kind == "m": pairs.append((pi, pj))
        i, j = pi, pj
    return pairs[::-1]

def _link(groups, seqs, prefix):
    """groups: [[(n, chapter, run)]] in the text. seqs: [[(n, chapter, block)]] of notes. Returns (linked, pairs, exact)."""
    A = [g[-1][0] for g in groups]; B = [q[-1][0] for q in seqs]
    pairs = _pair(A, B); linked = 0; exact = 0
    for gi, qj in pairs:
        notes = {}
        for n, c, b in seqs[qj]: notes.setdefault(n, (c, b))
        seen = set()
        for n, c, r in groups[gi]:
            if n not in notes: continue
            nc, nb = notes[n]; nid = f"{prefix}{qj + 1}-{n}"; rid = f"{prefix}r{qj + 1}-{n}"
            st = set(r[1]) | {f"nr:part{nc + 1:03d}.xhtml#{nid}"}
            if n not in seen: st.add(f"id:{rid}"); seen.add(n); nb.note = (nid, f"part{c + 1:03d}.xhtml#{rid}")
            r[1] = frozenset(st); linked += 1
        for n, (nc, nb) in notes.items():
            if not getattr(nb, "note", None): nb.note = (f"{prefix}{qj + 1}-{n}", "")
        exact += A[gi] == B[qj]
    return linked, pairs, exact

def _sups(chapters, only=None):
    out = []
    for c, ch in enumerate(chapters):
        if is_notes(ch) or (only is not None and c != only): continue
        for b, runs in each_run_list(ch):
            for r in runs:
                if "sup" in r[1] and r[0].isdigit() and not any(x.startswith("nr:") for x in r[1]): out.append((int(r[0]), c, r))
    return out

def link_notes(chapters, report):
    """Raised numbers in the text are matched, run by run, to numbered notes: first notes at the foot of pages, then a notes section at the back."""
    checks = []; total_refs = len(_sups(chapters))
    # 1. footnotes: notes printed at the foot of the page, kept at the end of their own part
    f_linked = f_groups = f_pairs = 0
    for c, ch in enumerate(chapters):
        cand = [(b.fn, c, b) for lab, b in ch["notes"] if getattr(b, "fn", None) is not None]
        if len(cand) < 3: continue
        idx, _ = sequences([x[0] for x in cand]); seqs = [[cand[p] for p in g] for g in idx]
        sups = _sups(chapters, only=c); idx, _ = sequences([x[0] for x in sups]); groups = [[sups[p] for p in g] for g in idx]
        if not seqs or not groups: continue
        linked, pairs, exact = _link(groups, seqs, f"f{c + 1}-")
        f_linked += linked; f_groups += len(groups); f_pairs += len(pairs)
    # 2. endnotes: a notes section, with numbering that restarts for each chapter
    cand = []
    for c, ch in enumerate(chapters):
        if not is_notes(ch): continue
        for b in ch["blocks"]:
            if b.kind != "p": continue
            m = re.match(r"\s*(\d{1,3})\.?\s", text_of(b.runs))
            if m: cand.append((int(m.group(1)), c, b))
    idx, _ = sequences([x[0] for x in cand]); seqs = [[cand[p] for p in g] for g in idx]
    sups = _sups(chapters); idx, strays = sequences([x[0] for x in sups]); groups = [[sups[p] for p in g] for g in idx]
    report["stray_raised_numbers"] = strays
    e_linked = 0; pairs = []; exact = 0
    if seqs and groups: e_linked, pairs, exact = _link(groups, seqs, "n")
    linked = f_linked + e_linked; report["notes_linked"] = linked
    in_runs = sum(len(g) for g in groups) - e_linked            # numbers in a counted run that still have no note
    if total_refs == 0 and not seqs: return checks
    if linked == 0 and total_refs < 3 and not seqs: return checks        # a stray raised number or two is not a notes system
    if linked == 0:
        checks.append(("warn", f"notes: {total_refs} raised numbers found, but no matching numbered notes (at the foot of pages or in a notes section), so none are linked"))
        return checks
    lvl = "ok" if in_runs == 0 and (not seqs or (len(pairs) == len(seqs) and exact == len(pairs))) else "warn"
    parts = []
    if f_linked: parts.append(f"{f_linked} to notes at the foot of pages ({f_pairs} of {f_groups} runs matched)")
    if e_linked: parts.append(f"{e_linked} to the notes section ({len(pairs)} of {len(seqs)} runs matched, {exact} with exactly equal counts)")
    checks.append((lvl, f"notes: {linked} of {total_refs} raised numbers linked: " + "; ".join(parts) + (f". {in_runs} numbers in counted runs have no note" if in_runs else "")))
    matched = {p[0] for p in pairs}
    for gi, g in enumerate(groups):
        if gi not in matched and seqs: checks.append(("warn", f"notes: a run of {g[-1][0]} numbers starting in '{chapters[g[0][1]]['title'][:40]}' has no matching notes"))
    return checks

def check_contents(chapters):
    """Does every entry on the book's contents page correspond to a heading the converter found, on the page the book says?"""
    cont = next((ch for ch in chapters if fold(ch["title"]) in ("contents", "tableofcontents")), None)
    if cont is None: return [("warn", "contents: the book has no contents page that could be found, so the headings cannot be checked against it")]
    entries = []
    for b, runs in each_run_list(cont):
        if b.kind in ("h1", "h2"): continue
        t = text_of(runs).strip()
        m = re.match(r"^(.*?)[\s.·]*\b(\d{1,4}|[ivxlc]{1,7})$", t)
        if m and len(fold(m.group(1))) >= 3: entries.append((m.group(1).strip(), m.group(2).lower()))
    if len(entries) < 3: return [("warn", f"contents: a contents page was found but only {len(entries)} entries with page numbers could be read from it, too few to check the headings against")]
    heads = []
    for ch in chapters:
        page = None
        for b, runs in each_run_list(ch):
            for t, st in runs:
                if "pb" in st and t.strip("[] "): page = t.strip("[] ").lower()
            if b.kind in ("h1", "h2"): heads.append((fold(text_of(runs)), page, b.kind))
    found = 0; right_page = 0; missing = []
    for title, pg in entries:
        f = fold(title); f2 = re.sub(r"^(chapter|part|tablet|book)?[ivxlc\d]+", "", f) if len(f) > 12 else f
        hit = [h for h in heads if len(h[0]) >= 3 and (f in h[0] or h[0] in f or (len(f2) >= 6 and f2 in h[0]))]
        if hit:
            found += 1; right_page += any(h[1] == pg for h in hit)
        else: missing.append(title[:50])
    lvl = "ok" if found == len(entries) and right_page >= 0.9 * found else ("warn" if found >= 0.8 * len(entries) else "fail")
    out = [(lvl, f"contents: {found} of {len(entries)} entries on the contents page match a heading that was found; {right_page} of those on the page the book gives")]
    for t in missing[:12]: out.append(("warn", f"contents: no heading found for the entry '{t}'"))
    return out


SMALL_WORDS = {"a", "an", "the", "of", "and", "in", "on", "to", "for", "with", "or", "by", "from"}
NOT_A_NAME = SMALL_WORDS | {"new", "edition", "second", "third", "revised", "translated", "translation", "edited", "introduction", "notes", "volume", "complete",
                            "press", "university", "classics", "library", "series", "books", "publishing", "company", "poems", "works", "essays", "selected"}

def title_case(t):
    """Titles are often stored all in capitals or all in lower case. Give them ordinary capitals."""
    letters = re.sub(r"[^A-Za-z]", "", t)
    if not letters or not (letters.isupper() or letters.islower()): return t
    ws = t.lower().split()
    return " ".join(w if (w in SMALL_WORDS and k) else w[:1].upper() + w[1:] for k, w in enumerate(ws))

def guess_title(pages, first=8):
    """Read the title and, when it is clear, the author from the title page. Returns (title, author, page index) or (None, None, None).

    The title page is the early page with the largest type and few lines. If a half-title page before it carries a
    line or two that also appear on the title page, those words are the title; otherwise the largest type is.
    An author is only reported when a short line of name-like words stands out in large type.
    """
    early = []
    for i in sorted(pages)[:first]:
        lines = [l for l in pages[i][0] if len(re.sub(r"[^A-Za-z]", "", "".join(w["t"] for w in l["words"]))) >= 3]
        lines = [l for l in lines if not re.search(r"intentionally", " ".join(w["t"] for w in l["words"]), re.I)]
        if lines: early.append((i, lines))
    if not early: return None, None, None
    sizes = sorted(l["h"] for lines, dim in pages.values() for l in lines for _ in l["words"])
    body = sizes[len(sizes) // 2] if sizes else 10
    cands = [(max(l["h"] for l in lines), i, lines) for i, lines in early if len(lines) <= 16 and max(l["h"] for l in lines) >= 1.3 * body]
    if not cands: return None, None, None
    big, ti, lines = max(cands, key=lambda c: (round(c[0]), -c[1] if False else len(c[2])))
    text = lambda l: " ".join(w["t"] for w in l["words"]).strip()
    lines = sorted(lines, key=lambda l: l["yb"])
    title_lines = None
    for i, hl in early:                                        # a half-title page: a page of one to three lines, all found on the title page
        if i >= ti or len(hl) > 3: continue
        want = [fold(text(l)) for l in hl]
        hit = [l for l in lines if fold(text(l)) in want]
        if len(hit) == len(hl): title_lines = hit; break
    if title_lines is None: title_lines = [l for l in lines if l["h"] >= 0.92 * big]
    title = title_case(" ".join(text(l) for l in title_lines))
    used = {id(l) for l in title_lines}; author = None; groups = []
    for l in lines:
        if id(l) in used or l["h"] < 1.3 * body: continue
        if groups and abs(groups[-1][-1]["h"] - l["h"]) < 0.5 and l["yb"] - groups[-1][-1]["yb"] < 2.2 * l["h"]: groups[-1].append(l)
        else: groups.append([l])
    best = None
    for g in groups:
        ws = " ".join(text(l) for l in g).split()
        if 1 <= len(ws) <= 4 and all(re.fullmatch(r"[A-Za-z][A-Za-z.’'\-]*", w) for w in ws) and not any(w.lower().strip(".") in NOT_A_NAME for w in ws):
            if best is None or g[0]["h"] > best[0]: best = (g[0]["h"], " ".join(ws))
    if best: author = title_case(best[1])
    if len(fold(title)) < 3: return None, None, None
    return title, author, ti
