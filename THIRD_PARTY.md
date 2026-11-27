# Third-party software

Installed with `pip install -r requirements.txt`. None of it is copied into this repo.

| Package | Version tested | Licence | Used for |
|---|---|---|---|
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | 2.2 | AGPL-3.0, or a commercial licence from Artifex | Reading the PDF, rendering figures |
| [pdfminer.six](https://github.com/pdfminer/pdfminer.six) | 20260107 | MIT | Independent cross-check, overprinted letters |
| [Pillow](https://github.com/python-pillow/Pillow) | 12.3.0 | MIT-CMU | Saving images |
| [lingua-language-detector](https://github.com/pemistahl/lingua-rs) | 2.2.0 | Apache-2.0 | Tagging non-English titles |
| [english-words](https://github.com/mwiens91/english-words-py) | 2.0.2 | MIT | Word list for line-end hyphens and lint |

Optional tools, run as separate programs if you have them installed:

| Tool | Licence | Used for |
|---|---|---|
| [epubcheck](https://github.com/w3c/epubcheck) | BSD-3-Clause | EPUB validation |
| [Ace by DAISY](https://github.com/daisy/ace) | MIT | Accessibility checks |

PyMuPDF being AGPL is why this project is AGPL-3.0-or-later.

Licences are as reported by each package at the versions above. Check them yourself if it matters to you.

## Added in 0.2.0

- numpy (BSD-3-Clause): used to measure the slant of letters.
- Tesseract OCR (Apache-2.0): not shipped. You install it. Called as a separate program.
- tessdata legacy English model (Apache-2.0): not shipped. You download it into `tools/`.

## Added in 0.6.0

- The table in `pdf2epub/fontmap.py` is taken from the private-use entries of the Adobe Glyph List (glyphlist.txt, github.com/adobe-type-tools/agl-aglfn). Copyright 2002-2019 Adobe. BSD-3-Clause.

## Changed in 0.4.0

- pdfminer.six and lingua-language-detector are only needed by the hand-made profiles. They moved to `requirements-profiles.txt`.
