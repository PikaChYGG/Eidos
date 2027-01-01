param([string]$Python = ".\.venv\Scripts\python.exe", [string]$InnoCompiler = "")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath $Python)) { throw "Create .venv with Python 3.11 and install requirements first." }
& $Python -m pip check
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $Python -B release_check.py --strict-assets
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $Python -B -m unittest test_core.py test_wake.py test_audio_input.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $Python -B -m PyInstaller --noconfirm --clean Eidos.spec
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $Python -B package_source.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if (-not $InnoCompiler) {
    $candidate = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
    if (Test-Path $candidate) { $InnoCompiler=$candidate }
    else { throw "Specify -InnoCompiler path to ISCC.exe." }
}
& $InnoCompiler installer.iss
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Get-FileHash "release_artifacts\Eidos-Setup-1.0.0-x64.exe","release_artifacts\Eidos-1.0.0-source.zip" -Algorithm SHA256 |
    Format-Table -AutoSize
