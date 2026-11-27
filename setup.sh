#!/usr/bin/env bash
# Copyright (C) 2026 Calvin Pawluck
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Checks what pdf-to-epub needs on a Mac or on Linux. Changes nothing unless you add --install.
#
#   bash setup.sh             check only
#   bash setup.sh --install   install what is missing, then check
#
# --install makes a private Python environment in .venv inside this folder and installs the Python
# packages there, so nothing is added to the system Python. On a Mac it uses Homebrew for Tesseract and
# Java if Homebrew is already installed. It downloads two things into tools/ : the legacy Tesseract
# English model and EPUBCheck 5.1.0. Nothing is removed. Your shell profile is not edited.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
INSTALL=0; [ "${1:-}" = "--install" ] && INSTALL=1
say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
MISSING=(); OPTIONAL=()
OS="$(uname -s)"
have() { command -v "$1" >/dev/null 2>&1; }
brew_install() {
  if have brew; then say "  brew install $1"; brew install "$1"
  elif [ "$OS" = "Darwin" ]; then say "  Homebrew is not installed, so '$1' was not installed. Get Homebrew from https://brew.sh and run this again."
  else say "  Install '$2' with your package manager (for example: sudo apt install $2), then run this again."; fi
}
find_java() {
  # On a Mac, /usr/bin/java exists even when no Java is installed, so only trust one that runs.
  for j in "$(command -v java 2>/dev/null)" /opt/homebrew/opt/openjdk/bin/java /usr/local/opt/openjdk/bin/java; do
    if [ -n "$j" ] && [ -x "$j" ] && "$j" -version >/dev/null 2>&1; then echo "$j"; return; fi
  done
}

say "pdf-to-epub setup check in $HERE on $OS (install mode: $INSTALL)"

# 1. Python 3.10 or newer
PY=""
for c in python3.13 python3.14 python3.12 python3.11 python3.10 python3; do
  if have "$c" && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ] && [ $INSTALL = 1 ]; then brew_install python@3.13 python3; have python3.13 && PY=python3.13; fi
if [ -n "$PY" ]; then say "OK       Python: $("$PY" --version 2>&1)  (command: $PY)"
else say "MISSING  Python 3.10 or newer"; MISSING+=("Python 3.10 or newer"); fi

# 2. Private environment and the Python packages
VPY="$HERE/.venv/bin/python"
MODS="import pymupdf, PIL, english_words, numpy"
if [ -n "$PY" ]; then
  if [ ! -x "$VPY" ] && [ $INSTALL = 1 ]; then say "  making the environment in .venv"; "$PY" -m venv "$HERE/.venv"; fi
  if [ -x "$VPY" ]; then
    if ! "$VPY" -c "$MODS" 2>/dev/null && [ $INSTALL = 1 ]; then
      say "  installing the Python packages into .venv"; "$VPY" -m pip install --quiet --upgrade pip; "$VPY" -m pip install -r "$HERE/requirements.txt"
    fi
    if "$VPY" -c "$MODS" 2>/dev/null; then say "OK       Python packages (in .venv)"; else say "MISSING  Python packages"; MISSING+=("Python packages"); fi
  else say "MISSING  the environment in .venv"; MISSING+=("the .venv environment and its Python packages"); fi
else say "SKIPPED  Python packages (no Python)"; fi

# 3. Tesseract (needed for scanned PDFs)
if ! have tesseract && [ $INSTALL = 1 ]; then brew_install tesseract tesseract-ocr; fi
if have tesseract; then say "OK       Tesseract: $(tesseract --version 2>&1 | head -1)"
else say "MISSING  Tesseract (scanned PDFs cannot be read without it)"; MISSING+=("Tesseract"); fi

# 4. Legacy Tesseract model (the second OCR reading)
LEG="$HERE/tools/tessdata-legacy/eng.traineddata"
big() { [ -f "$1" ] && [ "$(wc -c < "$1")" -gt 15000000 ]; }
if ! big "$LEG" && [ $INSTALL = 1 ]; then
  mkdir -p "$(dirname "$LEG")"; say "  downloading the legacy OCR model"
  curl -fsSL -o "$LEG" https://github.com/tesseract-ocr/tessdata/raw/main/eng.traineddata || say "  download failed"
fi
if big "$LEG"; then say "OK       Legacy OCR model"
else say "MISSING  Legacy OCR model (scans still work, with one reading instead of two)"; OPTIONAL+=("legacy OCR model in tools/tessdata-legacy"); fi

# 5. Java (needed for EPUBCheck)
JAVA="$(find_java)"
if [ -z "$JAVA" ] && [ $INSTALL = 1 ]; then brew_install openjdk default-jre-headless; JAVA="$(find_java)"; fi
if [ -n "$JAVA" ]; then say "OK       Java: $("$JAVA" -version 2>&1 | grep -i version | head -1)  ($JAVA)"
else say "MISSING  Java (EPUBCheck cannot run without it)"; OPTIONAL+=("Java"); fi

# 6. EPUBCheck
JAR="$HERE/tools/epubcheck/epubcheck.jar"
if [ ! -f "$JAR" ] && [ $INSTALL = 1 ]; then
  mkdir -p "$HERE/tools"; say "  downloading EPUBCheck 5.1.0"
  if curl -fsSL -o "$HERE/tools/epubcheck-5.1.0.zip" https://github.com/w3c/epubcheck/releases/download/v5.1.0/epubcheck-5.1.0.zip; then
    (cd "$HERE/tools" && unzip -q -o epubcheck-5.1.0.zip && [ ! -e epubcheck ] && mv epubcheck-5.1.0 epubcheck; rm -f epubcheck-5.1.0.zip)
  else say "  download failed"; fi
fi
if [ -f "$JAR" ]; then say "OK       EPUBCheck"
else say "MISSING  EPUBCheck (the EPUB is still made, but not validated)"; OPTIONAL+=("EPUBCheck in tools/epubcheck"); fi

# 7. Does the tool itself run?
if [ -x "$VPY" ] && [ ${#MISSING[@]} -eq 0 ]; then
  say "running the tests"
  if ! (cd "$HERE" && "$VPY" tests/test_basics.py && "$VPY" tests/test_synthetic.py); then MISSING+=("tests failed (keep the output above)"); fi
fi

echo
if [ ${#MISSING[@]} -eq 0 ]; then
  say "RESULT: READY$([ ${#OPTIONAL[@]} -gt 0 ] && echo " (${#OPTIONAL[@]} optional item(s) missing)")"
  say "Run it with:  ./p2e scan book.pdf    and    ./p2e auto book.pdf book.epub"
else
  say "RESULT: NOT READY"; for m in "${MISSING[@]}"; do say "  needed:   $m"; done
fi
for o in ${OPTIONAL[@]+"${OPTIONAL[@]}"}; do say "  optional: $o"; done
if [ $INSTALL = 0 ] && [ $(( ${#MISSING[@]} + ${#OPTIONAL[@]} )) -gt 0 ]; then say "To install what is missing: bash setup.sh --install"; fi
[ ${#MISSING[@]} -eq 0 ]
