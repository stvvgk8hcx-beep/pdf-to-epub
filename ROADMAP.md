# Roadmap

The aim: point it at any PDF I own, get an EPUB I can trust, and be told honestly where to look.
No AI in the loop when it runs. A person checks only what the tool flags.

How each step is judged: `bench` against hand-checked EPUBs. A change that lowers a score does not go in.

## 0.3 Done: self-checks and note linking. See CHANGELOG.md.

## 0.3.x Text PDFs without profiles
- Rebuild spaces from letter positions (run-together and split words). Biggest loss in 0.2.
- Font mapping table found automatically for private-use characters, flagged when unsure.
- Notes: find markers (numbers, asterisks) and link them to the note text both ways.
- Keep small-type notes in place instead of moving them to the end of the part.
- Benchmark target: all three test books above 97%.

## 0.4 Scans
- Try a Latin-script Tesseract model for accents. Measure before keeping.
- Third reading for words on the review list only (docTR or PaddleOCR, both Apache-2.0). Majority vote.
- Deskew and clean pages before OCR. Detect and skip pencil marks and page shadows.
- Per-page risk score for scans. (Text PDFs have a list of pages to check since 0.5.)

## 0.5 Done: tables, lists, pictures with captions, front matter. See CHANGELOG.md.

## 0.5.x Structure, what is left
- Pictures on scanned pages. Drawings made of lines (now only reported).
- Tables: join the pieces of a long table, row headers, cells that span columns, tables on scans.
- Lists inside lists. Lists whose text wraps back to the margin.
- Review report for text PDFs, with a picture of each page on the list of pages to check.

## 0.6 Trust
- Run on Windows. Installer script that prints what it found and what is missing.
- Regression set: every book ever converted keeps a hand-checked page sample. All must still pass.
- Calibrate the difficulty score on 20 or more books.
- Apple Books test checklist run on a real device for every release.

## If a piece does not exist
Build it as its own small project and depend on it. Likely candidates:
- an OCR voting library (several engines in, one reading and a confidence out)
- a PDF font mapping repair tool
