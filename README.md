# pdf-to-epub

Turns a PDF you own into an EPUB that reflows, for reading in Apple Books and with screen readers.

I made it because PDFs are hard to read on a phone and with assistive tech.

## What it does

- `scan` tells you how hard the PDF is, out of 100, and why.
- `auto` converts it. Text PDFs use the text. Scans use OCR.
- It checks its own work: contents page against headings, notes against note numbers, a second reading of sample pages, and EPUBCheck.
- It ends with ALL CHECKS PASSED, WITH WARNINGS, or FAIL.
- Notes are linked both ways. Two-column pages are read in order.
- No AI runs when you use it.

## What it does not do

- No DRM removal. Ever.
- No books in this repo. Bring your own PDF.
- It is not perfect. Read the report. See CHANGELOG.md for measured results.

## Install

It runs on Windows, Mac and Linux. The setup script checks what you have and changes nothing.

Windows:

```
powershell -ExecutionPolicy Bypass -File setup.ps1
```

Mac or Linux:

```
bash setup.sh
```

Add `-Install` (Windows) or `--install` (Mac, Linux) and it installs what is missing. On a Mac it uses Homebrew for Tesseract and Java, and keeps the Python packages in a `.venv` folder here, not in the system Python.

Then run it from any folder with `p2e` (Windows) or `./p2e` (Mac, Linux):

```
./p2e scan book.pdf
./p2e auto book.pdf book.epub
```

## Use

```
python -m pdf2epub scan book.pdf
python -m pdf2epub auto book.pdf book.epub --work work
```

A whole folder at once:

```
python -m pdf2epub batch my-pdfs my-epubs
```

Open `work/review.html`. If a word is wrong, add it to `work/corrections.csv` and run again:

```
python -m pdf2epub auto book.pdf book.epub --work work --corrections work/corrections.csv
```

Two books have hand-made profiles that do more (linked notes, tables, alt text):

```
python -m pdf2epub profiles
python -m pdf2epub convert sumer book.pdf book.epub
python -m pdf2epub check sumer book.pdf book.epub
```

## Tests

```
python tests/test_basics.py
python tests/test_synthetic.py
```

The second one builds small PDFs out of made-up sentences, converts them, and checks the result against the known right answer. No real book is used.

## Rules

Read CONSTRAINTS.md before you use it or send a change.

## Licence

AGPL-3.0-or-later. See LICENSE and THIRD_PARTY.md. No warranty.
