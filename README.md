# pdf-to-epub

Turns a PDF you own into an EPUB that reflows, for reading in Apple Books and with screen readers.

I made it because PDFs are hard to read on a phone and with assistive tech.

## What it does

- `scan` tells you how hard the PDF is, out of 100, and why.
- `auto` converts it. Text PDFs use the text. Scans use OCR.
- It checks its own work: contents page against headings, notes against note numbers, a second reading of sample pages, and EPUBCheck.
- It ends with ALL CHECKS PASSED, WITH WARNINGS, or FAIL.
- Notes are linked both ways. Two-column pages are read in order.
- Pictures are placed with their captions, in text PDFs and on scans. Tables and lists come out as real tables and lists. When it cannot tell if something is a table, it keeps the text and tells you the page.
- Old-style digits and small capitals stored as private characters get their real letters back.
- Accented Greek the PDF gives no character for is read from the names the font gives its glyphs.
- The title page, copyright page and dedication are marked for navigation.
- It lists the pages to look at first, with the reason for each.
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

Open `work/review.html`. For a scan it shows each word the two readings could not settle. If a word is wrong, add it to `work/corrections.csv` and run again:

```
python -m pdf2epub auto book.pdf book.epub --work work --corrections work/corrections.csv
```

Pictures need a description for readers who cannot see them. The tool does not make these up. It writes `work/pictures.csv` and puts the pictures in `work/pictures`. Type a description beside each one and run again. Until you do, it warns you.

The second reading checks 8 pages by default. For more, or the whole book:

```
python -m pdf2epub auto book.pdf book.epub --work work --verify-pages 40
python -m pdf2epub auto book.pdf book.epub --work work --verify-pages all
```

`work/review.html` shows every check and each page that needs a look, with a small picture of the page and the reason. `work/pages-to-check.csv` is the same list as a table.

Two books have hand-made profiles that do more for those books (font tables, alt text):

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
