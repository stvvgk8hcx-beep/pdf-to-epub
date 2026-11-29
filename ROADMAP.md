# Roadmap

The aim: point it at any PDF I own, get an EPUB I can trust, and be told honestly where to look.
No AI in the loop when it runs. A person checks only what the tool flags.

How each step is judged: `bench` against hand-checked EPUBs. A change that lowers a score does not go in.

## 0.3 Done: self-checks and note linking. See CHANGELOG.md.

## 0.3.x Text PDFs without profiles
- Rebuild spaces from letter positions (run-together and split words). Biggest loss in 0.2.
- Font mapping for private-use characters: done in 0.6 for expert fonts, from the published table. Done in 0.6.6 for Greek fonts that name their glyphs. Other fonts are still only counted.
- Notes: find markers (numbers, asterisks) and link them to the note text both ways.
- Keep small-type notes in place instead of moving them to the end of the part.
- Benchmark target: all three test books above 97%.

## 0.4 Scans
- Try a Latin-script Tesseract model for accents. Measure before keeping.
- Third reading for words on the review list only (docTR or PaddleOCR, both Apache-2.0). Majority vote.
- Deskew and clean pages before OCR. Detect and skip pencil marks and page shadows.
- Per-page risk score for scans. (Text PDFs have a list of pages to check since 0.5.)

## 0.5 Done: tables, lists, pictures with captions, front matter. See CHANGELOG.md.

## 0.6 Done: expert fonts, long tables joined, review report for text PDFs, lists in lists, pictures and tables on scans. See CHANGELOG.md.

## 0.6.x What is left
- Drawings made of lines in text PDFs (now only reported).
- Tables: row headers, lists set side by side that look like one table.
- Numbered lists whose text wraps back to the margin.
- Private characters in fonts with no published table.

## 0.6 Trust
- Run on Windows. Installer script that prints what it found and what is missing.
- Regression set: every book ever converted keeps a hand-checked page sample. All must still pass.
- Calibrate the difficulty score on 20 or more books.
- Apple Books test checklist run on a real device for every release.

## If a piece does not exist
Build it as its own small project and depend on it. Likely candidates:
- an OCR voting library (several engines in, one reading and a confidence out)
- a PDF font mapping repair tool
