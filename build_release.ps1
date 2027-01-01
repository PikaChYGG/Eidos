param(
    [string]$Python = ".\.venv\Scripts\python.exe",
    [string]$InnoCompiler = "",
    [string]$Ct2Wheel = ".\vendor_wheels\ctranslate2-4.9.5-cp311-cp311-win_amd64.whl",
    [string]$SigningThumbprint = "",
    [string]$TimestampUrl = "",
    [string]$SignTool = "",
    [switch]$RequireSigning
)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
Set-Location $PSScriptRoot
if ($RequireSigning -and -not $SigningThumbprint) { throw "A signing certificate is required." }
if ($SigningThumbprint -and -not $TimestampUrl) { throw "Provide an RFC 3161 timestamp URL." }
function Invoke-EidosSigning {
    param([string]$File)
    if (-not $SigningThumbprint) { return }
    & .\tools\sign-windows.ps1 -File $File -Thumbprint $SigningThumbprint -TimestampUrl $TimestampUrl -SignTool $SignTool
    if ($LASTEXITCODE) { throw "Signing failed." }
}
if (-not (Test-Path -LiteralPath $Python)) { throw "Create .venv with Python 3.11 and install requirements first." }
if (-not (Test-Path -LiteralPath $Ct2Wheel)) {
    throw "Provide the CPU-only CTranslate2 wheel with -Ct2Wheel. Build it using tools/build-ct2-windows.ps1 or the GitHub Actions workflow."
}
$Ct2Wheel = (Resolve-Path -LiteralPath $Ct2Wheel).Path
& $Python -B tools\verify-ct2-wheel.py $Ct2Wheel
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$overlay = Join-Path ([IO.Path]::GetTempPath()) ("eidos-ct2-runtime-" + [guid]::NewGuid().ToString("N"))
$oldPath = $env:PYTHONPATH
try {
    & $Python -m pip install --no-deps --no-compile --target $overlay $Ct2Wheel
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $env:PYTHONPATH = $overlay
    & $Python -B tools\prepare-whisper-runtime.py $overlay
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & $Python -m pip check
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & $Python -B release_check.py --strict-assets
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & $Python -B -m unittest test_core.py test_wake.py test_audio_input.py test_dependency_setup.py test_setup_dialog.py test_web_search.py test_web_ui.py test_updater.py test_pcm_adapter.py test_model_profiles.py test_cloud_client.py
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & $Python -B -m PyInstaller --noconfirm --clean Eidos.spec
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    Invoke-EidosSigning "dist\Eidos\Eidos.exe"
    & $Python -B package_source.py
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    if (-not $InnoCompiler) {
        $InnoCompiler = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
    }
    if (-not (Test-Path -LiteralPath $InnoCompiler)) { throw "Specify -InnoCompiler path to ISCC.exe." }
    $Version = (& $Python -B -c "from app_version import VERSION; print(VERSION)").Trim()
    if ($LASTEXITCODE -or $Version -notmatch "^\d+\.\d+\.\d+$") { throw "Invalid Eidos version." }
    & $InnoCompiler "/DAppVersion=$Version" installer.iss
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    Invoke-EidosSigning "release_artifacts\Eidos-Setup-$Version-x64.exe"
    Get-FileHash "release_artifacts\Eidos-Setup-$Version-x64.exe","release_artifacts\Eidos-$Version-source.zip" -Algorithm SHA256 |
        Format-Table -AutoSize
} finally {
    $env:PYTHONPATH = $oldPath
}
