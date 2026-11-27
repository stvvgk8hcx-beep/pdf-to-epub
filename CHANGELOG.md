# Changelog

Dates are when the work was done. Numbers are measured, not estimated.

## 0.5.0 (2026-11-26)

Structure. Pictures, tables, lists and front matter. Plus the two things 0.4.0 left open.

Pictures
- Each picture in a text PDF is placed in the book as a figure. A caption ("Figure 3", "Fig. 3", "Plate 2") is tied to the nearest picture.
- Descriptions are never made up. A run writes `pictures.csv` and a `pictures` folder in the work folder. Type a description beside each picture and run again.
- Until every picture has one, the tool warns, and the EPUB no longer claims to have alternative text.
- The book's own figure numbers are counted. A gap means a picture or a caption was missed.
- A caption with no picture (a drawing made of lines) is reported with its page.

Tables
- Rows whose cells sit in the same columns become a real table. Empty cells and cells that run on to a second line are handled.
- Header cells are marked when the header row can be told: a rule under it, bold or italic type, capitals, or words above columns of numbers.
- Lining up is not enough to be a table. It also needs ruled lines, a header in different type, or a column of numbers.
- When it is not sure, it does not guess. The text stays, read across row by row, and the pages are listed.
- A table with no header row, or one that looks cut short, is reported.

Lists
- Bulleted and numbered lists are real lists. Bullets need two items. Numbers need three, counting up from 1.
- A list carries on over a page break. Pages of numbered notes are left alone so their links still work.

Front matter
- The title page, copyright page and dedication are recognised and added to the landmarks.
- So are the preface, notes, bibliography, glossary, index and the like, from their titles.
- "Start of text" now points past the title, copyright and contents pages.

Checks
- Difficulty score. Characters with no meaning are counted over the whole book, with the same test the converter uses. A book the converter will fail is now rated hard.
- Second reading of more pages: `--verify-pages 40`, or `--verify-pages all` for the whole book. Several pages are read at once. Every page's result is in `report.json`.
- Pages to look at first. `report.json` and `pages-to-check.csv` list each page that needs a look, with the reasons.
- Running heads of short chapters. A head seen only once or twice was left in the text. It is now known by its place on the page and its page number.
- 50 tests: 20 basic, 30 on made-up books. One new made-up book has lists, tables, pictures, captions and front matter. Another has broken font characters.

The new made-up book found two real faults on its first run: running heads of short chapters left in the text, and the page number in a running head taken for a line number. Both were in real books too.

Measured, before and after, on the same machine
- Verse with endnotes: 98.16%, unchanged. 2 pictures placed.
- Special fonts: 95.73% to 95.93%. 40 pictures placed, 37 with their captions (figures 3 to 39; the tool reports that figure 2 has no caption found). 6 tables. One list of 39 items. Contents 90 to 91 of 94 matched. Difficulty 31 to 56.
- Scan: 99.59%, unchanged. (0.4.0 gave 99.60% on another machine.)
- Verse and essays: one warning now, 2 pages where two short passages are set side by side. One running head removed that was missed before. Two-column pages and verse lines unchanged (20 pages, 3,623 lines).
- Philosophy sourcebook: 3 tables, 4 pages kept as text and listed. Four running heads removed that were missed before. Difficulty 13 to 26.
- Whole-book second reading, 316 pages: 294 pages read in about 70 seconds. 98% agree. No page under 85%.
- EPUBCheck: 0 messages on all five books and on the made-up ones.
- Every page of four books was compared with the 0.4.0 output. Reading order changed only on pages with a table, a picture caption or an index set in rows.

One fault I caused and caught while doing this: rows marked "maybe a table" stopped one two-column page being read down its columns. The page-by-page compare caught it. The first fix for it took 0.16 off the special-fonts benchmark, which the benchmark caught. Both are fixed and both numbers are back.

Not done yet
- Pictures on scanned pages. Drawings made of lines are reported, not placed.
- A long table broken by sub-headings comes out in pieces, with a warning. Cells that span columns, row headers and tables on scans are not handled.
- Lists inside lists, and lists whose text wraps back to the margin.
- Ace was not run on this version.
- The difficulty score is still tuned on few books.

## 0.4.0 (2026-11-26)

Robustness. Methods looked up first, then built and measured.

New
- Test books made of made-up sentences (`tests/synth.py`). Their right answer is known, so the whole converter is tested end to end with no real book. 13 tests on them, 27 tests in all.
- Two columns. A gutter is found from the gaps that line up down the page, and the left column is read before the right. This is the XY-cut idea, done on word gaps.
- Second reading. Eight sample pages are read again by OCR from the page picture and compared with the PDF's own text. A text layer that looks fine but is wrong shows up as a low match.
- Word breaks at wide gaps. Some PDFs store no space between a title and its page number, or between columns.
- A number at the end of nearly every line is a page number in a list, not a verse line number.
- The short last line of a paragraph is no longer taken as the first line of the verse after it.
- A locked PDF is refused with a clear message. The tool does not remove protection.
- One page that cannot be read no longer stops the whole book. It is counted and reported.
- `--fast` skips the second reading.
- Title and author are read from the title page when the PDF has no title inside it and the file name means nothing. Right on six of six test books for the title. The author is only given when the title page shows one clearly.
- One or two stray raised numbers no longer raise a notes warning.
- Mac and Linux setup: `setup.sh`, same idea as the Windows one. Python packages go in a `.venv` folder, not the system Python.
- `p2e` launcher (and `p2e.cmd` on Windows) runs the tool from any folder.
- Smaller install. Only four packages are needed now. The two large ones used by the hand-made profiles moved to `requirements-profiles.txt`.
- Java is tested before it is trusted. A Mac has a `java` command even when no Java is installed.
- `batch`: converts every PDF in a folder, several at a time, and writes one summary (`batch-report.csv`). A book that cannot be converted is a row in the summary, not a crash.

The made-up test books found three real faults on their first run: columns read across, contents entries glued to their page numbers, and a prose line taken for verse. All three were also wrong in real books.

Measured
- Verse with endnotes: benchmark 95.97% to 98.16%.
- Philosophy sourcebook: contents page now readable, 28 of 29 entries matched (was none).
- Special fonts: contents 90 of 94 matched (was none). Benchmark 95.76% to 95.73%, a small drop.
- Scan: 99.60%, unchanged.
- A sixth book, never seen before, with a file name of random characters: all checks passed on the first run. Contents 8 of 8, second reading 99%.
- Second reading on four text PDFs: 96 to 98% of words agree. 15 to 25 seconds a book.

Not done yet
- Tables, pictures with captions.
- The difficulty score still under-rates PDFs with broken font characters.
- Second reading covers 8 pages, not the whole book.

## 0.3.0 (2026-11-26)

The tool now judges its own work. Before this it said DONE on anything that did not crash.

Self-checks, printed as CHECK OK, CHECK WARN or CHECK FAIL on every run
- Contents. Every entry on the book's own contents page must match a heading that was found, on the page the book gives.
- Notes. Raised numbers in the text are counted against the numbered notes, run by run.
- Characters. Characters the PDF gives no real meaning for (special fonts) are counted and their pages listed.
- EPUBCheck runs inside the conversion. A book that fails it now ends in FAIL.
- The result line is one of: ALL CHECKS PASSED, WITH WARNINGS, FAIL.

New
- Notes are linked both ways. Notes at the foot of pages and notes in a section at the back are both handled. Numbering that restarts per chapter is matched by counting.
- Notes and bibliographies set with hanging indents keep one entry per paragraph.
- Pages of numbered notes are no longer mistaken for verse.
- Small type is only treated as footnotes on pages that are mostly ordinary type.
- Contents pages are read line by line, with a title and its page number joined when the PDF stores them apart.
- Control characters from broken fonts no longer make an invalid EPUB. They are shown as a marker and counted.
- 14 tests.

Measured on five books (two of them never seen before this version)
- Verse and essays, text PDF: all checks pass. 487 of 502 raised numbers linked, 7 of 7 note runs exact. Contents 21 of 21.
- Philosophy sourcebook, text PDF, first run: 108 of 118 footnote numbers linked, 16 of 16 runs. Valid EPUB. Two warnings: contents page not readable, 243 characters with no meaning on 23 pages.
- Verse with endnotes: all checks pass. 272 of 291 linked. Benchmark 95.97% (was 83.40%).
- Special fonts: the tool now fails this book itself (15,313 characters with no meaning). Correct. It needs its profile. Benchmark 95.76% (was 95.77%).
- Scan: 99.60%, unchanged.

Not done yet
- Contents pages could not be read in three of the five books.
- Raised numbers that are not notes are left as they are.
- Two-column pages.
- A second reading of text PDFs (OCR of the page picture) to catch wrong words. Planned next.

## 0.2.2 (2026-11-26)

Second look at the same new book. The words were right after 0.2.1. The structure was not.

- Chapter titles were being thrown away. A title that repeats as the running head of its later pages looked like a running head. Large type at the top of a page is now kept as a title. The book went from 19 parts to 26, with every section found.
- Headings stored in lower case (printed as small capitals) get ordinary capitals. 27 in that book.
- Raised note numbers are kept raised, not glued to the word before. 504 in that book. Not linked yet.
- Page numbers. A numeral inside a running head is no longer taken as the page number. Pages the print leaves unnumbered are filled in from the pages around them. That book: i to xxx, then 1 to 286, no gaps, no repeats.
- A wrapped verse line is only joined to the line before when that line ran out of room.
- 13 tests.

Benchmarks after: 99.60%, 95.77%, 83.40%. No drop. All four test books pass EPUBCheck.

Two faults I caused and caught while doing this, both by the checks: a rule for titles made the scan book slightly worse (99.60 to 99.57) until its threshold was raised, and empty page markers broke EPUBCheck on three books until they were removed. Keep running both checks on every change.

## 0.2.1 (2026-11-26)

First run on Windows, on a book the tool had never seen (verse with essays and notes, text PDF).
It finished with no errors and a valid EPUB, but the result was poor. The self-check did not notice. Fixed:

- False spaces. The PDF had a space after every fi, fl and ff with no gap behind it. A space now counts only if the letters are apart. 1,394 removed in that book, 0 broken words left.
- Verse. Lines that stop well short of the margin, three or more in a run, are kept as lines. Bigger gaps start a new stanza. 3,614 verse lines in that book, was 0.
- Line numbers at the right margin are kept as line numbers, not as words in the line.
- "This page intentionally left blank" is dropped.
- The result line for text PDFs no longer points at a review report that does not exist. It says what was not checked.
- `setup.ps1` for Windows. Check only by default, `-Install` to install.
- Tesseract is found in its Windows install folder.
- numpy pin loosened. The strict pin downgraded an existing install.

Benchmarks after: 99.6%, 95.7%, 83.4% (was 82.0%). No drop on any book.

Lesson: "nothing was dropped" is not "it is right". Text PDFs need their own quality checks.

## 0.2.0 (2026-11-26)

Goal: stop needing a profile, and stop needing a person or a model to fix things by hand.

Added
- `scan`: difficulty score out of 100 before converting, with the reason for every point.
- `auto`: converts with no profile. Uses the text layer if there is one, OCR if not.
- OCR with two Tesseract engines. Where they agree the word is kept. Where they differ, rules pick.
- `vote.py`: the rules. Book vocabulary, English word list, spacing, capitals, l/I, stray marks.
- `review.html`: every word the rules could not settle, with a picture of it. A person checks it. No AI.
- `corrections.csv`: type fixes there, run again, they are applied.
- Self-check after every run: every line that was read must be in the EPUB.
- `bench`: compares an automatic EPUB with a hand-checked one.
- Italics found from the slant of the letters on scanned pages.
- 6 more tests (12 total), all on made-up words.

Measured on three books (automatic path against the hand-checked EPUB)
- Scanned paperback, 120 pages: 99.6% of the text matched. EPUBCheck 0 messages.
- Text PDF with special fonts, 437 pages: 95.7%. EPUBCheck 0 messages.
- Text PDF with verse and endnotes, 282 pages: 82.0%. EPUBCheck 0 messages.
- OCR rules on the scan: 177 wrong words before, 74 after. 45 of the 74 are on the review list. 29 are silent, out of 26,775 words.

Known gaps
- `auto` does not link notes, build tables, or describe pictures. Profiles still do that better.
- Accents (ï, ē, š) on scans are flagged, not fixed.
- Difficulty score is tuned on three books only.
- Not run on Windows yet.

## 0.1.0 (2026-11-25)

- Two hand-made profiles for text PDFs.
- Checks: counts, letter order, cross-check with a second PDF library, lint, EPUBCheck, Ace.
- EPUB 3 with page list, landmarks, notes, alt text, accessibility metadata.
- AGPL-3.0-or-later.
