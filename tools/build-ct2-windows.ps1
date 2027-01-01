param(
    [Parameter(Mandatory=$true)][string]$OutputDir,
    [string]$ScratchDir = (Join-Path ([IO.Path]::GetTempPath()) ("eidos-ct2-" + [guid]::NewGuid().ToString("N")))
)
$ErrorActionPreference = "Stop"
function Invoke-EidosBuildStep {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
$src = Join-Path $ScratchDir "source"
$build = Join-Path $ScratchDir "build"
$prefix = Join-Path $ScratchDir "install"
if (Test-Path -LiteralPath $ScratchDir) { throw "Scratch directory must not already exist." }
New-Item -ItemType Directory -Path $ScratchDir,$OutputDir -Force | Out-Null
$OutputDir = (Resolve-Path -LiteralPath $OutputDir).Path
Invoke-EidosBuildStep git @("clone","--depth","1","--branch","v4.9.5","https://github.com/OpenNMT/CTranslate2.git",$src)
$revision = (& git -C $src rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $revision -ne "9682411cc1fe1251617838ea02e70fa91112159b") { throw "Unexpected upstream revision." }
Invoke-EidosBuildStep git @("-C",$src,"submodule","update","--init","--depth","1","third_party/spdlog","third_party/cpu_features","third_party/ruy")
Invoke-EidosBuildStep git @("-C",(Join-Path $src "third_party/ruy"),"submodule","update","--init","--depth","1","third_party/cpuinfo")
$flags = @("-S",$src,"-B",$build,"-A","x64",
    "-DCMAKE_INSTALL_PREFIX=$prefix","-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
    "-DBUILD_SHARED_LIBS=ON","-DBUILD_CLI=OFF","-DBUILD_TESTS=OFF",
    "-DWITH_MKL=OFF","-DWITH_DNNL=OFF","-DWITH_OPENBLAS=OFF",
    "-DWITH_RUY=ON","-DRUY_MINIMAL_BUILD=ON","-DWITH_CUDA=OFF","-DWITH_CUDNN=OFF",
    "-DOPENMP_RUNTIME=NONE","-DENABLE_CPU_DISPATCH=ON")
Invoke-EidosBuildStep cmake $flags
Invoke-EidosBuildStep cmake @("--build",$build,"--config","Release","--target","install","--parallel","3")
Copy-Item -LiteralPath (Join-Path $prefix "bin/ctranslate2.dll") -Destination (Join-Path $src "python/ctranslate2/ctranslate2.dll")
$oldRoot = $env:CTRANSLATE2_ROOT
try {
    $env:CTRANSLATE2_ROOT = $prefix
    Invoke-EidosBuildStep python @("-m","pip","install","setuptools","wheel","pybind11==2.13.6","pefile")
    Push-Location (Join-Path $src "python")
    try {
        Invoke-EidosBuildStep python @("-m","pip","wheel",".","--no-build-isolation","--no-deps","--wheel-dir",$OutputDir)
    } finally { Pop-Location }
} finally { $env:CTRANSLATE2_ROOT = $oldRoot }
$wheels = @(Get-ChildItem -LiteralPath $OutputDir -Filter "ctranslate2-*.whl" -File)
if ($wheels.Count -ne 1) { throw "Expected one CTranslate2 wheel." }
Invoke-EidosBuildStep python @((Join-Path $PSScriptRoot "verify-ct2-wheel.py"),$wheels[0].FullName)
Invoke-EidosBuildStep python @("-m","pip","install",$wheels[0].FullName)
Invoke-EidosBuildStep python @("-c","import ctranslate2; print(ctranslate2.__version__, ctranslate2.get_supported_compute_types('cpu')); assert 'int8' in ctranslate2.get_supported_compute_types('cpu')")
@("Upstream: $revision","CPU only, OPENMP_RUNTIME=NONE, WITH_MKL=OFF",
  "SHA256: $((Get-FileHash -LiteralPath $wheels[0].FullName -Algorithm SHA256).Hash)") |
  Set-Content -Encoding utf8 (Join-Path $OutputDir "build-info.txt")
