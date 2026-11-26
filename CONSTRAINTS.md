# Constraints

What this project will and won't do. These apply to me and to anyone who contributes.

## The tool

1. **It converts. It does not unlock.** No DRM removal, no decryption, no way around a protected file. Changes that add any of that will be refused.
2. **It doesn't fetch books.** No downloading, no scraping, no links to places that host books.
3. **It works on one file you give it, on your machine.** Nothing is uploaded anywhere.

## The repo

1. **No book content. Ever.** No PDFs, no EPUBs, no page images, no extracted text, no logs from a real conversion.
2. **Profiles hold layout rules, not text.** Margins, font names, page numbers to skip, heading sizes. A book's title, author and section names are fine. Nothing longer. Image descriptions in a profile must be written by the contributor, in their own words.
3. **Tests use made-up text or public-domain files.**
4. **`.gitignore` blocks the usual book files.** Check `git status` before every commit anyway.

## Before you commit

- [ ] `git status` shows no `.pdf`, `.epub`, image or log files.
- [ ] No text copied from a book in code, comments or tests.
- [ ] New files start with the licence header.
- [ ] `python tests/test_basics.py` passes.

## Why it exists

Accessibility. A PDF is a fixed page. For many readers that means small type that can't be changed and a screen reader that reads in the wrong order. A good EPUB fixes both.

Canada's Copyright Act has an exception for making an accessible-format copy for a person with a perceptual disability (section 32). Other countries have their own rules. Whether your situation fits is for you to work out. This file is not legal advice.

## Your responsibility

You choose what you convert. Use it on files you own or have the right to convert. I'm not responsible for what anyone else does with it.

## Added in 0.2.0

- `private/` is ignored by git. Notes about real books, hand-checked EPUBs and benchmark results go there, not in the repo.
- Review reports contain pictures of words from the page. They stay on your machine. They are ignored by git.
- OCR models are not in the repo. You install them.
- The tool never calls an online service or an AI model.
