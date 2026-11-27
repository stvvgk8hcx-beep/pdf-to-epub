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
"""Convert a whole folder of PDFs, several at a time, and write one summary of how each came out."""
import os, csv, sys, time, datetime, concurrent.futures

def now(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def one(pdf, out, work, fast):
    """Runs in a worker process. Never raises: a book that fails is a row in the summary, not a crash."""
    from . import auto, scan
    t = time.perf_counter(); row = dict(file=os.path.basename(pdf), epub="", title="", result="", failed="", warnings="", difficulty="", pages="", words="", seconds="", problem="")
    try:
        sc = scan.scan(pdf, log=lambda *a: None)
        res = auto.convert(pdf, out, work, log=lambda *a: None, verify=not fast)
        bad = res["lines_lost"] > 0 or res.get("failed_checks", 0) > 0
        title = next((c[1].split("'")[1] for c in res.get("checks", []) if c[1].startswith("title: read") and "'" in c[1]), "")
        row.update(epub=os.path.basename(out), title=title, result="FAIL" if bad else ("WARNINGS" if res.get("warned_checks", 0) else "PASSED"), failed=res.get("failed_checks", 0),
                   warnings=res.get("warned_checks", 0), difficulty=sc["score"], pages=res["pages"], words=res["words"],
                   problem="; ".join(c[1][:90] for c in res.get("checks", []) if c[0] != "ok")[:400])
    except BaseException as e:                              # SystemExit carries the tool's own plain message (locked PDF, no Tesseract)
        row.update(result="NOT CONVERTED", problem=str(e)[:300] or type(e).__name__)
    row["seconds"] = round(time.perf_counter() - t)
    return row

def run(folder, out_folder, jobs=None, fast=False, log=print):
    pdfs = sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".pdf"))
    if not pdfs: log(f"{now()} no PDF files in {folder}"); return []
    os.makedirs(out_folder, exist_ok=True)
    jobs = max(1, min(jobs or max(1, (os.cpu_count() or 2) // 2), len(pdfs)))
    log(f"{now()} {len(pdfs)} PDFs, {jobs} at a time, into {out_folder}")
    t0 = time.perf_counter(); rows = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
        futs = {}
        for p in pdfs:
            stem = os.path.splitext(os.path.basename(p))[0].rstrip(". ") or "book"
            futs[pool.submit(one, p, os.path.join(out_folder, stem + ".epub"), os.path.join(out_folder, "work", stem), fast)] = p
        for f in concurrent.futures.as_completed(futs):
            r = f.result(); rows.append(r)
            log(f"{now()} {r['result']:13} {r['seconds']:>4}s  {r['file'][:44]:44} {('-> ' + r['title']) if r['title'] else ''}")
    rows.sort(key=lambda r: r["file"])
    path = os.path.join(out_folder, "batch-report.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    tally = {k: sum(1 for r in rows if r["result"] == k) for k in ("PASSED", "WARNINGS", "FAIL", "NOT CONVERTED")}
    log(f"{now()} done in {round(time.perf_counter() - t0)} seconds: {tally['PASSED']} passed, {tally['WARNINGS']} with warnings, {tally['FAIL']} failed, {tally['NOT CONVERTED']} not converted. Summary: {path}")
    return rows
