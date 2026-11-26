# Copyright (C) 2026 Calvin Pawluck
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Checks what pdf-to-epub needs on Windows. Changes nothing unless you add -Install.
#
#   powershell -ExecutionPolicy Bypass -File setup.ps1            check only
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -Install   install what is missing, then check
#
# -Install uses winget (Python 3.13, Tesseract, Java 21), pip (the Python packages in requirements.txt),
# and downloads two things into tools\ : the legacy Tesseract English model and EPUBCheck 5.1.0.
# winget shows its own prompts. Nothing is removed. PATH is not edited.
param([switch]$Install)

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
function Stamp { (Get-Date).ToString("yyyy-MM-dd HH:mm:ss") }
function Say([string]$m) { Write-Host "$(Stamp) $m" }
$missing = New-Object System.Collections.Generic.List[string]
$optional = New-Object System.Collections.Generic.List[string]

function Find-Python {
    # The Microsoft Store puts a fake python.exe on PATH that prints nothing. Only trust a real version line.
    foreach ($c in @(@("py", "-3"), @("python"), @("python3"))) {
        if (Get-Command $c[0] -ErrorAction SilentlyContinue) {
            $rest = @(); if ($c.Count -gt 1) { $rest = $c[1..($c.Count - 1)] }
            $out = (& $c[0] @rest --version 2>&1 | Out-String).Trim()
            if ($out -match "^Python 3\.(\d+)\.") { return @{ Cmd = $c; Version = $out; Minor = [int]$Matches[1] } }
        }
    }
    return $null
}
function Run-Python($py, [string[]]$more) {
    $c = $py.Cmd; $rest = @(); if ($c.Count -gt 1) { $rest = $c[1..($c.Count - 1)] }
    & $c[0] @rest @more
}
function Find-Tesseract {
    $g = Get-Command tesseract -ErrorAction SilentlyContinue
    if ($g) { return $g.Source }
    $dirs = @($env:ProgramFiles, ${env:ProgramFiles(x86)})
    if ($env:LOCALAPPDATA) { $dirs += (Join-Path $env:LOCALAPPDATA "Programs") }
    foreach ($d in $dirs) {
        if ($d) { $p = Join-Path (Join-Path $d "Tesseract-OCR") "tesseract.exe"; if (Test-Path $p) { return $p } }
    }
    return $null
}
function Find-Java {
    $g = Get-Command java -ErrorAction SilentlyContinue
    if ($g) { return $g.Source }
    if (-not $env:ProgramFiles) { return $null }
    $root = Join-Path $env:ProgramFiles "Eclipse Adoptium"
    if (Test-Path $root) {
        $j = Get-ChildItem $root -Recurse -Filter java.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($j) { return $j.FullName }
    }
    return $null
}
function Winget-Install([string]$id) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Say "  winget is not on this PC. Install '$id' by hand."; return }
    Say "  winget install -e --id $id"
    winget install -e --id $id
}
function Download([string]$url, [string]$dest) {
    Say "  downloading $url"
    $old = $ProgressPreference; $ProgressPreference = "SilentlyContinue"
    try { Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing } catch { Say "  download failed: $($_.Exception.Message)" }
    $ProgressPreference = $old
}

Say "pdf-to-epub setup check in $here  (install mode: $($Install.IsPresent))"

# 1. Python
$py = Find-Python
if (-not $py -and $Install) { Winget-Install "Python.Python.3.13"; $py = Find-Python }
if ($py) {
    Say "OK       Python: $($py.Version)  (command: $($py.Cmd -join ' '))"
    if ($py.Minor -lt 10) { Say "         Too old. Needs 3.10 or newer."; $missing.Add("Python 3.10 or newer") }
    elseif ($py.Minor -ne 13) { Say "         Note: only tested on Python 3.13." }
} else { Say "MISSING  Python 3"; $missing.Add("Python 3 (winget id Python.Python.3.13)") }

# 2. Python packages
$mods = "import pymupdf, pdfminer, PIL, lingua, english_words, numpy"
if ($py) {
    Run-Python $py @("-c", $mods) 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0 -and $Install) {
        Say "  pip install -r requirements.txt"
        Run-Python $py @("-m", "pip", "install", "-r", (Join-Path $here "requirements.txt"))
        Run-Python $py @("-c", $mods) 2>$null | Out-Null
    }
    if ($LASTEXITCODE -eq 0) { Say "OK       Python packages" } else { Say "MISSING  Python packages"; $missing.Add("Python packages (pip install -r requirements.txt)") }
} else { Say "SKIPPED  Python packages (no Python)" }

# 3. Tesseract (needed for scanned PDFs)
$tess = Find-Tesseract
if (-not $tess -and $Install) { Winget-Install "UB-Mannheim.TesseractOCR"; $tess = Find-Tesseract }
if ($tess) {
    $v = (& $tess --version 2>&1 | Select-Object -First 1 | Out-String).Trim()
    Say "OK       Tesseract: $v  ($tess)"
} else { Say "MISSING  Tesseract (scanned PDFs cannot be read without it)"; $missing.Add("Tesseract (winget id UB-Mannheim.TesseractOCR)") }

# 4. Legacy Tesseract model (the second OCR reading)
$tools = Join-Path $here "tools"
$legacy = Join-Path (Join-Path $tools "tessdata-legacy") "eng.traineddata"
$legacyOk = (Test-Path $legacy) -and ((Get-Item $legacy).Length -gt 15MB)
if (-not $legacyOk -and $Install) {
    New-Item -ItemType Directory -Force -Path (Split-Path $legacy) | Out-Null
    Download "https://github.com/tesseract-ocr/tessdata/raw/main/eng.traineddata" $legacy
    $legacyOk = (Test-Path $legacy) -and ((Get-Item $legacy).Length -gt 15MB)
}
if ($legacyOk) { Say "OK       Legacy OCR model: $([math]::Round((Get-Item $legacy).Length / 1MB)) MB" }
else { Say "MISSING  Legacy OCR model (scans still work, with one reading instead of two)"; $optional.Add("legacy OCR model in tools\tessdata-legacy") }

# 5. Java (needed for EPUBCheck)
$java = Find-Java
if (-not $java -and $Install) { Winget-Install "EclipseAdoptium.Temurin.21.JRE"; $java = Find-Java }
if ($java) {
    $v = (& $java -version 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -match "version" } | Select-Object -First 1 | Out-String).Trim()
    Say "OK       Java: $v"
} else { Say "MISSING  Java (EPUBCheck cannot run without it)"; $optional.Add("Java (winget id EclipseAdoptium.Temurin.21.JRE)") }

# 6. EPUBCheck
$jar = Join-Path (Join-Path $tools "epubcheck") "epubcheck.jar"
if (-not (Test-Path $jar) -and $Install) {
    $zip = Join-Path $tools "epubcheck-5.1.0.zip"
    New-Item -ItemType Directory -Force -Path $tools | Out-Null
    Download "https://github.com/w3c/epubcheck/releases/download/v5.1.0/epubcheck-5.1.0.zip" $zip
    if (Test-Path $zip) {
        Expand-Archive -Path $zip -DestinationPath $tools -Force
        $unz = Join-Path $tools "epubcheck-5.1.0"
        if ((Test-Path $unz) -and -not (Test-Path (Join-Path $tools "epubcheck"))) { Rename-Item $unz "epubcheck" }
        Remove-Item $zip
    }
}
if (Test-Path $jar) { Say "OK       EPUBCheck: $jar" } else { Say "MISSING  EPUBCheck (the EPUB is still made, but not validated)"; $optional.Add("EPUBCheck in tools\epubcheck") }

# 7. Ace by DAISY (accessibility check, optional, never installed by this script)
if (Get-Command ace -ErrorAction SilentlyContinue) { Say "OK       Ace by DAISY" }
else { Say "OPTIONAL Ace by DAISY not found (needs Node.js, then: npm install -g @daisy/ace)" }

# 8. Does the tool itself run?
if ($py -and $missing.Count -eq 0) {
    Say "running the tests"
    Push-Location $here
    Run-Python $py @((Join-Path "tests" "test_basics.py"))
    $testsOk = ($LASTEXITCODE -eq 0)
    Pop-Location
    if (-not $testsOk) { $missing.Add("tests failed (send me the output above)") }
}

Write-Host ""
if ($missing.Count -eq 0) {
    Say "RESULT: READY$(if ($optional.Count) { ' (' + $optional.Count + ' optional item(s) missing)' })"
} else {
    Say "RESULT: NOT READY"
    foreach ($m in $missing) { Say "  needed:   $m" }
}
foreach ($o in $optional) { Say "  optional: $o" }
if ($Install) { Say "If something was just installed and still shows MISSING, close this window, open a new one and run the check again." }
elseif ($missing.Count -or $optional.Count) { Say "To install what is missing: powershell -ExecutionPolicy Bypass -File setup.ps1 -Install" }
if ($missing.Count -eq 0) { exit 0 } else { exit 1 }
