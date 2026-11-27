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
"""Command line.

    python -m pdf2epub convert PROFILE BOOK.pdf BOOK.epub [--work DIR]
    python -m pdf2epub check   PROFILE BOOK.pdf BOOK.epub [--work DIR] [--epubcheck PATH/epubcheck.jar]
    python -m pdf2epub profiles
    python -m pdf2epub scan    BOOK.pdf                      difficulty score out of 100, with reasons
    python -m pdf2epub auto    BOOK.pdf BOOK.epub [--work DIR] [--title T] [--author A] [--corrections FILE] [--force-ocr]
                               [--fast | --verify-pages N | --verify-pages all] [--pictures FILE]
    python -m pdf2epub batch   FOLDER OUT_FOLDER [--jobs N] [--fast]    every PDF in a folder, several at a time
    python -m pdf2epub bench   AUTO.epub TRUSTED.epub        how close is an automatic result to a hand-checked one
"""
import sys, os, argparse, subprocess, shutil, json, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from . import __version__

PROFILES = {
    "sumer": dict(script="sumer.py", counts="sumer_counts.py", log="convert.log",
                  about="The Literature of Ancient Sumer (Oxford University Press, 2004)"),
    "enheduana": dict(script="enheduana.py", counts="enheduana_counts.py", log="enheduana.log",
                      about="Enheduana: The Complete Poems of the World's First Author (Yale University Press, 2023)"),
}
NOTICE = f"""pdf-to-epub {__version__}  Copyright (C) 2026 Calvin Pawluck
This program comes with ABSOLUTELY NO WARRANTY. It is free software, and you may
redistribute it under the terms of the GNU Affero General Public License, version 3
or later. See the LICENSE file. Use it only on files you have the right to convert."""

def now(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def run_script(name, args):
    """Run one of the profile scripts as its own Python process, so a failure there cannot corrupt this one."""
    return subprocess.run([sys.executable, os.path.join(HERE, "profiles", name)] + args).returncode

def cmd_convert(a):
    p = PROFILES[a.profile]
    os.makedirs(a.work, exist_ok=True)
    print(f"{now()} converting with profile '{a.profile}': {a.pdf}")
    rc = run_script(p["script"], [a.pdf, a.epub, a.work])
    print(f"{now()} " + ("done: " + a.epub if rc == 0 else f"FAILED (exit code {rc})"))
    return rc

def cmd_check(a):
    p = PROFILES[a.profile]; failed = []; skipped = []
    os.makedirs(a.work, exist_ok=True)
    print(f"{now()} ===== checks for {a.epub} (profile '{a.profile}') =====")
    # 1. counts
    if run_script(p["counts"], [a.pdf, a.epub]) != 0: failed.append("counts")
    # 2. letter order, recorded by the converter in its log
    logf = os.path.join(a.work, p["log"]); line = None
    if os.path.exists(logf):
        line = next((l.strip() for l in open(logf, encoding="utf-8") if "OUT OF ORDER" in l), None)
    if line is None: skipped.append("letter order (no converter log in the work folder; run convert with the same --work)")
    else:
        print(f"{now()} order: {line.lower()}")
        if not line.rstrip().endswith(" 0"): failed.append("letter order")
    # 3. independent cross-check with a second PDF engine
    import crosscheck
    miss, bad = crosscheck.main(a.pdf, a.epub, a.profile, os.path.join(a.work, f"crosscheck-{a.profile}.txt"))
    if miss: failed.append("cross-check")
    # 4. lint
    import lint
    res = lint.lint(a.epub)
    c = collections.Counter(l for l, m, i in res)
    print(f"{now()} lint: {c['ERROR']} errors, {c['WARN']} warnings, {c['INFO']} notes, {c['OK']} checks passed")
    with open(os.path.join(a.work, f"lint-{a.profile}.txt"), "w", encoding="utf-8") as fh:
        for level, msg, items in res:
            fh.write(f"{level:5} {msg}" + (f"  e.g. {items}" if items else "") + "\n")
            if level in ("ERROR", "WARN"): print(f"    {level:5} {msg}" + (f"  e.g. {items[:4]}" if items else ""))
    if c["ERROR"]: failed.append("lint")
    # 5. epubcheck (needs Java and the epubcheck jar)
    jar = a.epubcheck or os.environ.get("EPUBCHECK_JAR") or os.path.join(os.path.dirname(HERE), "tools", "epubcheck", "epubcheck.jar")
    if shutil.which("java") and os.path.exists(jar):
        r = subprocess.run(["java", "-jar", jar, a.epub], capture_output=True, text=True)
        summary = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("Messages:")), "no summary line")
        print(f"{now()} epubcheck: {summary}")
        if r.returncode != 0: failed.append("epubcheck")
    else: skipped.append("epubcheck (needs Java and epubcheck.jar; pass --epubcheck PATH or set EPUBCHECK_JAR)")
    # 6. Ace by DAISY (needs Node and `npm install -g @daisy/ace`)
    ace = shutil.which("ace")
    if ace:
        out = os.path.join(a.work, f"ace-{a.profile}")
        subprocess.run([ace, "-o", out, "-f", "-s", a.epub], capture_output=True, text=True)
        try:
            rep = json.load(open(os.path.join(out, "report.json"), encoding="utf-8"))
            outcome = rep["earl:result"]["earl:outcome"]
            kinds = collections.Counter(x["earl:test"].get("dct:title") for s in rep.get("assertions", []) for x in s.get("assertions", []))
            print(f"{now()} ace: {outcome} {dict(kinds) if kinds else ''}")
            if outcome != "pass": failed.append("ace")
        except Exception as e:
            print(f"{now()} ace: could not read its report ({e})"); failed.append("ace")
    else: skipped.append("ace (needs Node and: npm install -g @daisy/ace)")
    for s in skipped: print(f"{now()} SKIPPED: {s}")
    print(f"{now()} RESULT: " + ("FAIL: " + ", ".join(failed) if failed else ("PASS" + (f" ({len(skipped)} check(s) skipped)" if skipped else ""))))
    return 1 if failed else 0

def main():
    ap = argparse.ArgumentParser(prog="python -m pdf2epub", description="Convert text PDFs into accessible EPUB 3 books and check the result.")
    ap.add_argument("--version", action="store_true", help="print version, copyright and warranty notice")
    sub = ap.add_subparsers(dest="cmd")
    for name, fn in (("convert", cmd_convert), ("check", cmd_check)):
        sp = sub.add_parser(name); sp.set_defaults(fn=fn)
        sp.add_argument("profile", choices=sorted(PROFILES)); sp.add_argument("pdf"); sp.add_argument("epub")
        sp.add_argument("--work", default="work", help="folder for logs and reports (default: ./work)")
        if name == "check": sp.add_argument("--epubcheck", help="path to epubcheck.jar")
    sub.add_parser("profiles")
    sp = sub.add_parser("scan", help="difficulty score out of 100"); sp.add_argument("pdf")
    sp = sub.add_parser("auto", help="convert with no profile; uses OCR when the PDF has no text layer")
    sp.add_argument("pdf"); sp.add_argument("epub"); sp.add_argument("--work", default="work"); sp.add_argument("--title"); sp.add_argument("--author")
    sp.add_argument("--corrections", help="CSV of fixes typed after reading review.html (page, find, replace)"); sp.add_argument("--force-ocr", action="store_true")
    sp.add_argument("--fast", action="store_true", help="skip the second reading of sample pages (saves about half a minute)")
    sp.add_argument("--verify-pages", default="8", metavar="N", help="how many pages get the second reading: a number, or 'all' for the whole book (default 8)")
    sp.add_argument("--pictures", help="CSV with a description for each picture (file, description). Default: pictures.csv in the work folder, which a run writes for you to fill in")
    sp = sub.add_parser("batch", help="convert every PDF in a folder, several at a time")
    sp.add_argument("folder"); sp.add_argument("out_folder"); sp.add_argument("--jobs", type=int, help="how many books at once (default: half the processor's threads)"); sp.add_argument("--fast", action="store_true")
    sp = sub.add_parser("bench", help="compare an automatic EPUB with a trusted one"); sp.add_argument("auto_epub"); sp.add_argument("trusted_epub")
    a = ap.parse_args()
    if a.version or a.cmd is None:
        print(NOTICE)
        if a.cmd is None and not a.version: ap.print_help()
        return 0
    if a.cmd == "profiles":
        for k, v in sorted(PROFILES.items()): print(f"{k:10} {v['about']}")
        return 0
    if a.cmd == "batch":
        if not os.path.isdir(a.folder): print(f"{now()} no such folder: {a.folder}"); return 2
        from . import batch
        rows = batch.run(a.folder, a.out_folder, jobs=a.jobs, fast=a.fast)
        return 1 if any(r["result"] in ("FAIL", "NOT CONVERTED") for r in rows) else 0
    if a.cmd == "bench":
        from . import bench
        bench.compare(a.auto_epub, a.trusted_epub); return 0
    if not os.path.exists(a.pdf): print(f"{now()} no such file: {a.pdf}"); return 2
    if a.cmd == "scan":
        from . import scan
        scan.scan(a.pdf); return 0
    if a.cmd == "auto":
        from . import scan, auto
        if a.verify_pages != "all" and not (a.verify_pages.isdigit() and int(a.verify_pages) > 0): print(f"{now()} --verify-pages takes a number above 0, or the word all"); return 2
        if a.pictures and not os.path.exists(a.pictures): print(f"{now()} no such file: {a.pictures}"); return 2
        sc = scan.scan(a.pdf)
        res = auto.convert(a.pdf, a.epub, a.work, title=a.title, author=a.author, corrections=a.corrections, force_ocr=a.force_ocr, verify=not a.fast,
                           verify_pages=a.verify_pages if a.verify_pages == "all" else int(a.verify_pages), pictures=a.pictures)
        bad = res["lines_lost"] > 0 or res.get("failed_checks", 0) > 0
        print(f"{now()} self-check: every line that was read is in the EPUB: {'NO, ' + str(res['lines_lost']) + ' missing' if res['lines_lost'] else 'yes'}")
        if res.get("flags_high", 0) + res.get("flags_check", 0): print(f"{now()} {res['flags_high'] + res['flags_check']} words need a person: open {os.path.join(a.work, 'review.html')}")
        if res["source"] == "text layer":
            n_look = len(res.get("pages_to_check", []))
            advice = (f"{n_look} pages need a look: open {os.path.join(a.work, 'review.html')}. " if n_look else "") + "The checks above are the tool's own opinion. Open the EPUB and compare a few pages of each kind with the PDF before relying on it."
            if res.get("broken_ligature_words", 0) > 20: advice = f"{res['broken_ligature_words']} words look broken. " + advice
        else: advice = sc["advice"]
        verdict = "FAIL" if bad else ("DONE, WITH WARNINGS" if res.get("warned_checks", 0) else "DONE, ALL CHECKS PASSED")
        tally = f"{res.get('failed_checks', 0)} failed, {res.get('warned_checks', 0)} warnings"
        print(f"{now()} RESULT: {verdict} ({tally}; difficulty {sc['score']}/100, {sc['band']}). {advice}")
        return 1 if bad else 0
    if a.cmd == "check" and not os.path.exists(a.epub): print(f"{now()} no such file: {a.epub}"); return 2
    return a.fn(a)

if __name__ == "__main__":
    sys.exit(main())
