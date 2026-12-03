# Changelog

Dates are when the work was done. Numbers are measured, not estimated.

## 0.6.13 (2026-12-03)

- A procedure set out in numbered steps is kept as steps, not verse or a list. It starts at a line that names it with an equals sign and an opening quote (M = "On input w:), with two steps or more set in under it. It ends at its closing quote or where the lines come back to the margin. Each step is one line, set in by its depth; a step's further lines join it; a procedure inside a step is set in deeper; one that goes on over a page stays one.
- Lines that look like headings but are not stay text:
  - a line of mathematics, or one that is mostly not letters
  - the last line of a paragraph, under a full line at the page's own spacing and at its left edge (a scan can read a short last line as taller)
  - the statement under a label such as THEOREM 1.25
  - a page's first line in lower case, ending in a stop or comma, that carries on the paragraph before. A title stored in lower case has no stop, so it stays a title.
- The log names the pages and counts each kind.
- 87 tests: 31 basic, 56 on made-up books. The new made-up book has procedures (one inside another, one over a page, one with a further line, one whose closing quote was lost), an equation over numbered lines, a procedure with one step, a numbered list and verse beside them, and lines that look like headings next to real ones. Taking each of eleven guards out fails a test, except one (a last line must start at the left edge of the line above). The tests do not fail with that guard out.

Measured on six books, same machine, against 0.6.12
- The scanned textbook: 67 procedures (382 lines) kept as steps. Second-level headings 594 to 192. Parts 24 to 23, all 4 that went were false, 1 new one is false too. Numbered lists 80 to 43, because algorithm steps are no longer lists.
- Verse in the textbook went up, 1,573 lines to 1,853. Most are lines of mathematics that were headings before and now stand on a line of their own. That is better than a heading but still not right.
- Hesiod: 18 false headings gone (none is in the hand-checked copy). Words 99.59 to 99.60, 92.91 to 92.92. Paragraph breaks: same 419 to 424, false 93 to 81, missed 14 to 15.
- Sumer, Enheduana, Gilgamesh, First Philosophers: every number the same. Page by page against 0.6.12, the four text books are identical. EPUBCheck 0 messages, Ace 0 violations in all six.

Not done
- Algorithms with no "name = quote" line (a heading word, or steps in running text) are still verse or lists.
- Lines of mathematics have no markup of their own.
- THEOREM labels stay at the start of their paragraph in plain capitals, not bold.

## 0.6.12 (2026-12-01)

- A figure drawn in thin lines on a scanned page is now one picture with its caption. Before, such a drawing had too little ink to be found, and the words read inside it (state names, labels on arrows) cut it into pieces. Most figures came out as small fragments with no caption, or not at all, and their labels ran into the text as stray words and false headings.
- The figure is now found from its caption. When a caption label such as "FIGURE 1.4" stands on a line of its own, the figure is the ink straight above it, up to the nearest line of body text, with no blank gap inside taller than a line. Nothing drawn within four lines above the label: no figure. The lines set close under the label at the same margin are the rest of the caption.
- Words read inside the figure stay in the picture and leave the text. Pieces of the same figure found the old way are dropped.
- Scanned pages only. Text PDFs and captions that run on with the text ("Figure 3. A drawing of ...") go the old way.
- The log names the pages.
- 84 tests: 31 basic, 53 on made-up books. The new made-up book is a scan with figures of circles and arrows labelled inside, a line that starts "Figure 1.2 shows", a label with a box drawn far above it, a label under a short dash, a figure under a word set apart, a figure close under a line of text, and text after a caption with and without a blank line. Three of the four new tests fail with the rule off. Six guards taken out one at a time each fail a test. The one-line-label guard fails none: the body-text guard covers it.

Measured before and after on six books, same machine, same night
- The scanned textbook (new to the benchmark, no hand-checked copy): figures 91 to 145, with a caption 10 to 107. Captions with no picture: 89 pages to 7. Pictures under 300 by 200 pixels 32 to 16. 530 words read inside figures are in the pictures now, not the text. Parts 31 to 24: the 7 that went were labels inside figures taken for chapter titles. Second-level headings 665 to 596.
- The other five books: every number and every check line the same. Page by page against 0.6.11, the four text books are identical. EPUBCheck 0 messages, Ace 0 violations in all six.

Not done
- 38 pictures in the textbook still have no caption. Most are figures the book draws with no numbered label, cut in pieces as before, and a few are lines of mathematics taken for pictures.
- Code and algorithm blocks still come out as verse or paragraphs, and theorem labels as headings. Next.

## 0.6.11 (2026-11-29)

- A paragraph is no longer cut in two where its last words stand on the next line, set far in. Entries and numbered passages whose later lines are set in were split after a full first line: the line set in opened a paragraph of its own.
- On a plain page a line now stays in the paragraph above when it stands 1.25 to 3.2 body heights further in than the line above, in the same type, with no blank line between, starts in lower case, and the line above fills the measure and does not end a sentence. 1.25 is more than a first line is set in, so an ordinary new paragraph is not touched.
- Not on pages with hanging indents, numbered entries, or entries found by shape. Those have their own rules.
- The log names the pages.
- 80 tests: 31 basic, 49 on made-up books. The new made-up book has entries with the last words set far in, and lines set far in after a full stop, with a capital, after a short line, set in like a first line, in smaller type, after a blank line, and very far in. The join test fails with the rule off. Seven guards taken out one at a time each fail a test. The plain-page guard fails none: no made-up page covers it.

Measured before and after on all five books, same machine, same night
- This is a small change. 15 lines joined in three books.
- Special fonts: 10 lines joined. False breaks 498 to 489, breaks 3,837 to 3,829, the same as the hand-checked copy 2,443 to 2,444, missed 419 as before. Nine of the ten breaks were false by the copy; the tenth is a one-word line the copy cannot judge.
- Verse with endnotes: 3 lines joined, false breaks 155 to 152, breaks 2,724 to 2,721, same 2,298 and missed 137 as before.
- The scan: 2 lines joined on one page, false breaks 95 to 93, breaks 805 to 803, same 419 and missed 14 as before.
- Verse and essays, the philosophy sourcebook: no line joined, every number the same.
- Words, both percentages, parts, contents, notes, warnings and every check line: unchanged in all five. EPUBCheck 0 messages. Ace 0 violations in all five.
- Page by page against 0.6.10, four text books: every page identical in words and order.
- Counted with a guard out, on the real books: with the 1.25 limit lowered to 0.27, the philosophy sourcebook joins 33 lines (most of one word); with capitals allowed, the scan joins 2 true breaks and the verse-and-essays book 11 lines. Both guards stay.

## 0.6.10 (2026-11-29)

- A long verse line that turns over in a measure narrower than the page keeps its last words. The tool already joined the rest of a turned-over line to its line when the line reached the right margin of the page. Verse set narrower than the page never reaches it, so there the last words stood as a verse line of their own.
- A verse line now joins the verse line above when it is set 0.75 to 1.75 body heights further in, in the same type, with no blank line between, starts in lower case, the line above does not end a sentence, and its first word would not have fitted on the line above. The measure is the longest verse line in that type on the page.
- Two guards. A line with the same middle as the line above is centred under it, not set in. And when any line on the page is set in the same way after a line that had room for more, the page sets lines in for another reason (second lines of couplets), and nothing is joined there.
- The log names the pages.
- 78 tests: 31 basic, 47 on made-up books. The new made-up book has verse in a narrow measure with turnovers, couplets with the second line set in, lines set in after a full stop, with a capital, after a blank line and far in, verse in smaller type under body text, and centred verse. The join test fails with the rule off. Six guards taken out one at a time each fail a test; two more are covered by another guard and by the stanza break.

Measured before and after on all five books, same machine, same night
- This is a small change. Verse with endnotes: 2 lines joined, false breaks 157 to 155, breaks 2,726 to 2,724, the same as the hand-checked copy 2,298 and missed 137 as before.
- Verse and essays: 2 lines joined, each one word set in under one of the longest lines of its page. No hand-checked copy; counted by shape, not read.
- Special fonts, the scan, the philosophy sourcebook: no line joined, every number the same.
- Words, both percentages, parts, contents, notes linked and every warning line are the same in all five. EPUBCheck: 0 messages on all five.
- Page by page against 0.6.9: the three text books compared have the same words on every page, in the same order.

Not done
- I expected about 110 lines. The count behind that was wrong: it took turnovers the tool already joins for breaks. 16 more lines in the verse book have the look of a turnover but stand under a line that had room for more, and 4 lines in the special-fonts book with the same look are true lines. Nothing on the page tells them apart, so they are left as they are.
- Ace was not run again. No new kind of markup is written.

## 0.6.9 (2026-11-28)

- An index or a list of works where most entries fit one line is now one paragraph per entry. Until now the tool saw hanging indents only when most lines of a page were set in. On a page where most entries fit one line it is the other way round: the entry lines are the commonest left edge and the few turnover lines are set in. Such a page was read as plain text, so no line at the margin opened a paragraph, each entry ran on into the next, and a paragraph started at every turnover line. Short entries in a row came out as verse.
- The page test: at least 10 lines, not already read as hanging, numbered entries or contents. Three or more lines set in a little, every one of them after a line that fills the measure, none after a short line. Three lines in ten or more open with a capital at the margin after a short line or a turnover. Nine in ten stand at the margin or at the turnover indent.
- On such a page a line at the margin opens an entry, a line set in belongs to the entry above, and no line of the list is verse. The entries get the hanging-indent style.
- Only the lines in the page's commonest type size are entries. Some of these pages open with a few lines of the chapter's text in body type, above a list in smaller type. Those lines are read as on any other page, and a change of type between two lines starts a new paragraph. A first version without this was built and undone the same day: it cut that text into a paragraph a line.
- A word broken at the right margin still keeps its line in the paragraph above, as since 0.6.4.
- The log names the pages read this way.
- 75 tests: 31 basic, 44 on made-up books. The new made-up book has an index over two pages, three kinds of verse and a page of plain paragraphs that must stay as they are, and two pages with text in body type above and under a list in smaller type. The new tests fail with the rule off, and with any one of four guards taken out.

Measured before and after on all five books, same machine, same day
- Special fonts: 13 index pages. False breaks 620 to 498. Breaks the same as the hand-checked copy 2,385 to 2,443. Missed 473 to 419. Paragraphs 2,843 to 3,021. Lines read as verse 1,005 to 918: short index entries.
- Verse with endnotes, and the scan: no page fits. Every number the same.
- Verse and essays: 2 pages, paragraphs 1,392 to 1,400. Philosophy sourcebook: 7 pages, paragraphs 1,839 to 1,856, lines read as verse 866 to 858. Neither has a hand-checked copy. Counted line by line with the rule on and off: no paragraph starts in lower case after a full line with no stop, none of the 20 lines in another type on those pages changed, and no line changed on any page the rule does not fire on.
- Words, both percentages, parts, contents, notes linked and every warning line are the same in all five. EPUBCheck: 0 messages on all five. Page markers with text inside: 0.
- Page by page against 0.6.8: three text books have the same words on every page, in the same order. The special-fonts book differs by one word on one page: a word that was in two pieces is whole.
- Ace by DAISY 1.4.6 was run on the five books as they were before this change, for the first time on the markup added since 0.5.0: no violation in any file.

Not done
- Ace was not run again on the books after this change. No new kind of markup is written.
- Text in body type on these pages was checked by count, not read. Whether it was right before is not known; it is the same as before.
- 498 false breaks are left in the special-fonts book. The largest kind, 228, is still lines set in from the margin that are read as verse lines one by one.

## 0.6.8 (2026-11-28)

- Running text at the margin is no longer cut into one paragraph per line on pages with a passage set in. When most lines of a page start further in than the rest, the page is read as hanging indents: every line at the outer margin opens an entry. That is right for a bibliography. It is wrong for a page where the lines set in are a long quoted passage and the lines at the margin are the text itself. There each line of the text became its own paragraph, and a screen reader announced a new paragraph at every line.
- The rule, on such a page only: a line at the outer margin stays in the paragraph above when the line above stands at the same margin, runs to the right margin, does not end in a full stop, question mark or exclamation mark, and this line starts in lower case. Same type size, ordinary line spacing. An entry that fills its line runs on to a line set in, so two full lines at the margin are not two entries.
- A page of numbered entries and a contents page are not touched. A line above that ends a sentence, or a line that starts with a capital, still opens a paragraph: some cut paragraphs are left that way rather than guess.
- No word changes. The log says how many lines were kept in the paragraph above.
- 71 tests: 31 basic, 40 on made-up books. The new made-up book has both kinds of page. The new tests fail with the rule off, and the bibliography test fails with any one of three guards taken out (full stop, lower case, right margin).

Measured before and after on all five books, same machine, same day
- Special fonts: false breaks 780 to 620. Breaks the same as the hand-checked copy 2,383 to 2,385. Missed 472 to 473: one true break was joined. 174 lines kept, on 39 pages.
- Verse with endnotes: false breaks 170 to 157, same 2,298 and 2,298, missed 137 and 137. 13 lines kept on 2 pages.
- Scan: false breaks 103 to 95, same 419 and 419, missed 14 and 14. 8 lines kept.
- Verse and essays: 6 lines kept, all on one page. Philosophy sourcebook: 39 lines kept on 7 pages. Neither has a hand-checked copy; in both, every joined line starts in lower case after a line that ends in a letter, a comma or a dash.
- Words, both percentages, parts, contents, notes linked and every warning line are the same in all five. EPUBCheck: 0 messages on all five.
- Page by page against 0.6.7: all four text books have the same words on every page, in the same order. Headings, verse lines, table cells and page markers are the same in number. Paragraphs: 174, 13, 6 and 39 fewer.

Not done
- The joined paragraphs keep the hanging-indent style, because the page is still read as hanging. The text is whole; the indent is wrong.
- Why those pages are read as hanging at all. This mends the lines, not the page test.
- 620 false breaks are left in the special-fonts book. The largest kind, 228, is prose set in from the margin that is taken for verse.

## 0.6.7 (2026-11-28)

- The benchmark counts paragraph breaks. Until now it compared words only, so a paragraph cut in two in the middle of a sentence cost nothing, and a rule that mended or broke paragraphs could not be measured. No book converts differently in this version: it is the measure, not a fix.
- A break is the place between two blocks (paragraphs, headings, list items, table cells, verse lines). It is named by the two words before it and the two after it. Raised note numbers are left out, and a line break inside a block is not a break.
- Three numbers. Same: both books break there. False: the automatic book breaks where the hand-checked one has the same four words running on. Missed: the other way round. A break whose four words are not in the other book cannot be judged and is counted as neither.
- False is the number to trust. Missed also counts places where the hand-checked copy only marks the text up in smaller pieces, such as a glossary term and its definition.
- `bench` prints them on a second line. It takes under a second; the word comparison is unchanged.
- 69 tests: 31 basic, 38 on made-up books. The new one fails with raised numbers kept, with paragraphs not counted as blocks, and with line breaks counted as breaks.

Measured before and after on all five books, same machine, same day
- Special fonts: 3,893 breaks, 2,383 the same as the hand-checked copy, 780 false, 472 missed.
- Verse with endnotes: 2,739 breaks, 2,298 the same, 170 false, 137 missed.
- Scan: 813 breaks, 419 the same, 103 false, 14 missed.
- Every other number is the same in all five: words, both percentages, parts, contents, notes linked, every warning line. EPUBCheck: 0 messages on all five.
- Page by page against 0.6.6: all four text books identical on every page.

Not done
- The 1,053 false breaks themselves. In the special-fonts book 228 are between two lines taken for verse and 202 between two hanging paragraphs.
- The two books with no hand-checked copy get no break numbers.
- In the special-fonts book 730 of the tool's breaks are in none of the three counts: the words next to them differ from the copy's.

## 0.6.6 (2026-11-28)

- Accented Greek is read from the names the font gives its own glyphs. One book sets its Greek in a font whose map to Unicode has the plain letters and leaves out every accented one, the breathings and the sigma that ends a word. Those came out as "�", as stray spaces that cut words in two, or as wrong Latin letters and digits inside Greek words. Only the first kind was counted.
- The font's encoding still names each glyph: "epsilonlenisacute", "etaasperiota". A name is used only when all of it is understood: a Greek letter, then lenis or asper, then acute or grave, then iota. The letter comes from Python's Unicode tables and must be one character. "sigmaalt" is the final sigma: it stands at a word end 83 times of 84 in that book, and plain sigma stands before another letter 92 times of 93.
- A breathing set as a glyph of its own, with no width, joins the letter whose box it stands in: the letter before it, or the capital after it.
- A code the PDF already maps is never changed. A name that is not understood is left as it was. The PDF file is not written to.
- The difficulty score counts the same way.
- New file `glyphnames.py`. The log and the checks say how many letters were read this way.
- 68 tests: 30 basic, 38 on made-up books. The new ones fail with the change switched off.

Measured before and after on all five books, same machine, same day
- Philosophy sourcebook: characters with no meaning 211 on 16 pages to 88 on 13. 536 Greek letters and breathings read from glyph names on 12 pages. Greek letters in the EPUB 1,988 to 2,476. All 48 breathings joined a letter. 157,174 words to 157,131: pieces of Greek words are whole words now.
- Special fonts, verse with endnotes, verse and essays, scan: nothing moved.
- Page by page against 0.6.5: 13 pages differ in the philosophy sourcebook, none in the other three text books. Every word that went was a broken piece of a Greek word or a single stray Latin letter (17); every new word is all Greek. No page changed its reading order. Paragraphs, headings and page markers are the same in number.
- Parts, contents, notes linked and the other warnings unchanged in all five. EPUBCheck: 0 messages on all five.

Not done
- The 88 characters left in that book are 77 phonetic marks and 11 mathematical marks. Their fonts name them too ("subarch", "H20902", "H20903"), but those names are in no table I have.
- A glyph with a name that is not understood and a code of 33 or more still comes out as a Latin character, and is not counted.
- Only the names seen in this one font are known. A circumflex or a diaeresis would be left alone.

## 0.6.5 (2026-11-28)

- Two words are no longer run together after an "ff" ligature. One book stores no space after a word that ends in "ff": the next word stands a word space away on the page, but the file has nothing between them. "Off" and the word after it came out as one word, and a screen reader said it that way.
- The rule: after a ligature stored as one character, a letter of the same size that stands 0.15 of the type size or more away starts a new word. Measured in the special-fonts book: inside a word the gap after "f" or "ff" is under 0.15 (7,228 places), and a word space is 0.2 or more. Nothing lies between.
- Only ligature characters are touched. An ordinary letter followed by the same gap is left as it was.
- The log says how many spaces were put back.
- 63 tests: 28 basic, 35 on made-up books.

Measured before and after on all five books, same machine, same day
- Special fonts: 98.10% to 98.23% of the hand-checked text, 97.88% to 97.94% the other way. 104 spaces put back on 48 pages, 173,474 words to 173,578.
- Philosophy sourcebook: 1 space put back, 157,173 words to 157,174.
- Verse with endnotes, verse and essays, scan: nothing moved.
- Page by page against 0.6.4: 49 pages differ in the four text books, and every difference is one word becoming two after "ff" (105 words). No page changed its reading order. Paragraphs, headings and page markers are the same in number.
- Parts, contents, notes linked and warnings unchanged in all five. EPUBCheck: 0 messages on all five.

Not done
- In the philosophy sourcebook 4 pairs of ordinary letters stand 0.7 of the type size apart with no space stored. Not looked into.

## 0.6.4 (2026-11-28)

- A word broken at the end of a line is no longer left in two paragraphs. When a line runs to the right margin and stops inside a word ("gar-"), and the next line carries the word on in lower case, that line stays in the same paragraph whatever its indent. Before, a set-in line or a line at the margin of a page of hanging entries opened a new paragraph, and a screen reader said the two halves as two words.
- The rule asks for the same page, the same type size and no blank line between. Verse lines, short lines and page turns are left as they were. Whether the hyphen stays is decided by the rule already used for every other line end.
- The log says how many lines were kept this way.
- 62 tests: 27 basic, 35 on made-up books.

Measured before and after on all five books, same machine, same day
- Special fonts: 98.09% to 98.10% of the hand-checked text, 97.85% to 97.88% the other way. 34 paragraphs fewer. Broken words not joined: 63 to 27.
- Verse with endnotes: 98.38% to 98.39%, 99.06% to 99.07%. 3 paragraphs fewer. Not joined: 20 to 17.
- Verse and essays: 9 paragraphs fewer. Not joined: 15 to 5.
- Philosophy sourcebook: 13 paragraphs fewer. Not joined: 19 to 6.
- Scan: nothing moved.
- Page by page against 0.6.3: 40 pages differ in the four text books, and every difference is two pieces becoming one word (52 words). No page changed its reading order.
- Parts, contents, notes linked and warnings unchanged in all five. EPUBCheck: 0 messages on all five.

Not done
- 55 broken words are still in two pieces in the four text books: in verse, at a page turn, or after a line that stops short of the margin.
- On the pages where this happened the other lines are still cut into paragraphs of one line. The split words were the part that could be proved.

## 0.6.3 (2026-11-28)

- Words are no longer cut in two after an "ft" ligature. Two books from one publisher store the ligature as an "f" that carries the whole width, a "t" with no width, and then a space that is not on the page. "After" came out as "aft er", and a screen reader said it that way.
- The rule: when the letter before a space has no width and follows a letter that has, the gap is measured from the wider one. The threshold is the one already used for fi, fl and ff. A real space after "ft" is kept. An accent with no width is not a ligature and its space is kept.
- The count of words that still look broken at a ligature knows "ft" now. It only sees a split whose first piece is not a word, so it would not have caught "aft er".
- 61 tests: 26 basic, 35 on made-up books.

Measured before and after on all five books, same machine, same day
- Verse with endnotes: 98.16% to 98.38% of the hand-checked text, 98.61% to 99.06% the other way. 172 false spaces removed (1,024 to 1,196). Parts, contents, notes linked and warnings unchanged.
- Verse and essays (no hand-checked copy): 278 false spaces removed (1,394 to 1,672), 101,372 words to 101,094. Parts, contents, notes linked and warnings unchanged.
- Page by page against 0.6.2: in both books every changed page differs only by two pieces after "ft" becoming one word (163 and 235 in the text that is kept), plus one hyphenated word at a line end that is now whole.
- Special fonts, scan, philosophy sourcebook: nothing moved. Every page of the two text books is the same as 0.6.2.
- EPUBCheck: 0 messages on all five.

Not done
- Words hyphenated across a page turn or a picture stay in two pieces (14 in the verse-with-endnotes book, 36 in the special-fonts book).

## 0.6.2 (2026-11-28)

- Section titles set in small capitals a little larger than the text are now second-level headings. They were plain paragraphs or verse lines, so a screen reader could not jump to them.
- The rule: every word in small capitals, type from 1.1 to under 1.18 times the body size, space above and below. A title over two or three lines is one heading. It never starts a new part, even first on its page.
- The size test for ordinary type is where it was.
- Fixed: a page marker straight before small capitals swallowed the words after it. The marker is empty again and the words keep their small capitals.
- 60 tests: 25 basic, 35 on made-up books.

Measured before and after on all five books, same machine, same day
- Special fonts: 41 more headings (55 to 96 second-level). No run of two or more small-capital words is left in a paragraph (39 before). Contents 91 to 92 of 94 matched, 87 to 92 on the page the book gives. Warnings 10 to 9. Parts 39, unchanged. 98.09% and 97.85%, unchanged. Three page markers that had words inside them are empty again.
- Philosophy sourcebook: one page marker in the front matter that had words inside it is empty again. Nothing else moved.
- Verse with endnotes, scan, verse and essays: nothing moved. Every page of the two text books is the same as 0.6.1.
- EPUBCheck: 0 messages on all five.

Not done
- "Chronological table" and "Other thematic groupings" in the special-fonts book still have no heading found.
- Reading lists under these titles are still set as verse lines, as before.
- The second line of a two-line title gets a capital on its first word even when it is a small word.

## 0.6.1 (2026-11-27)

- Small capitals are now ordinary lower-case letters in the text, shown as small capitals by the stylesheet (`font-variant: small-caps`). In 0.6.0 they were capital letters in a smaller size, which a screen reader may spell out letter by letter.
- A line all in small capitals still counts as a line in capitals when headings and table header rows are looked for.
- 59 tests: 24 basic, 35 on made-up books.

Measured before and after on all five books: nothing moved. Special fonts 98.09%, verse with endnotes 98.16%, scan 99.59%. Same parts, same contents matches, same warnings. EPUBCheck 0 messages on all five.

## 0.6.0 (2026-11-27)

The five things 0.5.0 left open.

Fonts
- Old-style digits and small capitals now come out as real digits and letters. "Expert" fonts store them as private characters. Adobe published which character is which, and the tool uses that table.
- It is only used for fonts whose names mark them as expert, small-capital or old-style-figure fonts. Anywhere else a private character is still counted and reported.
- This is a table, not a guess. The plan had been to work the letters out from a second reading of the page. The table made that unnecessary.
- A line number set against the first word of a line is split from it.
- A roman page number beside a running head is read, so front matter gets its page numbers.
- The difficulty score knows the table. The special-fonts book went from 56 to 11.

Tables
- A long table that came out in pieces is joined: across a sub-heading, across rows that did not fit, and over a page break. A sub-heading becomes one cell across the table.
- Once the columns are known, words are placed by where they stand, so two cells set close together are still two cells.
- A table drawn between ruled lines takes every line between its top rule and its bottom rule. Lines above the rule under the heading become the header row.
- Rows of numbers with no first cell stay rows of their own.

Review report
- Text PDFs now get `review.html` too: every check, then each page to look at with a small picture of it and the reasons. For pages where the second reading disagrees, the words each reading has that the other lacks.

Lists
- A list set further in under an item is a list inside that item.

Scans
- Pictures on scanned pages. A picture is ink where the reading found no words. Captions are tied to them the same way as in text PDFs.
- Words read without confidence inside a picture are dropped. Words read with confidence stay.
- Tables on scanned pages, by the same rules. There are no ruled lines or bold type to go by on a scan, so it rests on columns of numbers.

Tests
- 58 tests: 23 basic, 35 on made-up books. New made-up books: long tables with a list inside a list, and a scanned copy of the features book.

Measured, before and after, on the same machine
- Special fonts: 95.93% to 98.09%. Precision 97.72% to 97.85%. It ended in FAIL before, with 15,313 characters with no meaning. All 15,313 are now real letters and it no longer fails. Its six table pieces are two whole tables, one of them with its header row, and none is reported as cut short. Contents 91 of 94 matched, as before. Warnings 11 to 10.
- Verse with endnotes: 98.16%, unchanged. Every page the same as 0.5.0.
- Scan: 99.59%, unchanged. Two pictures found, both on the back cover.
- Verse and essays: every page the same as 0.5.0.
- Philosophy sourcebook: front matter now has its roman page numbers (355 pages numbered before, 400 now). Contents entries on the right page 23 to 28 of 28. Five more running heads removed, all checked. Characters with no meaning 243 to 211.
- EPUBCheck: 0 messages on all five books and on the made-up ones.

Not done yet
- A concordance set as three lists side by side is still reported as "may be a table" and kept as text.
- Private characters in fonts that are not expert fonts (Greek and phonetic fonts in one book).
- Numbered lists whose text wraps back to the margin.
- Ruled lines on scans are not used. Pictures are not looked for on the cover-like pages the tool skips.
- Ace was not run on this version.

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
