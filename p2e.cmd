@echo off
rem Copyright (C) 2026 Calvin Pawluck
rem SPDX-License-Identifier: AGPL-3.0-or-later
rem Runs pdf-to-epub from any folder on Windows.
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
py -3 -m pdf2epub %*
