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

On Windows, this checks what you have. It changes nothing:

```
powershell -ExecutionPolicy Bypass -File setup.ps1
```

Add `-Install` and it installs what is missing.

Anywhere else:

```
pip install -r requirements.txt
```

For scans, install Tesseract. For the second OCR reading, put the legacy `eng.traineddata`
from the tesseract-ocr/tessdata repository in `tools/tessdata-legacy/`.

## Use

```
python -m pdf2epub scan book.pdf
python -m pdf2epub auto book.pdf book.epub --work work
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
