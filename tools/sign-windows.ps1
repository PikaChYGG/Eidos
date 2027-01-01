param(
    [Parameter(Mandatory=$true)][string]$File,
    [Parameter(Mandatory=$true)][string]$Thumbprint,
    [Parameter(Mandatory=$true)][string]$TimestampUrl,
    [string]$SignTool = ""
)
$ErrorActionPreference = "Stop"
$Thumbprint = $Thumbprint.Replace(" ", "").ToUpperInvariant()
if ($Thumbprint -notmatch '^[A-F0-9]{40}$') { throw "Invalid certificate thumbprint." }
if (([uri]$TimestampUrl).Scheme -ne "https") { throw "Use an HTTPS RFC 3161 timestamp URL." }
$cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$Thumbprint"
if (-not $cert.HasPrivateKey) { throw "Certificate has no accessible private key." }
if ($cert.NotBefore -gt (Get-Date) -or $cert.NotAfter -le (Get-Date)) { throw "Certificate is not valid now." }
if (-not ($cert.EnhancedKeyUsageList | Where-Object { $_.ObjectId.Value -eq "1.3.6.1.5.5.7.3.3" })) {
    throw "Certificate is not for code signing."
}
if (-not $SignTool) {
    $cmd = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($cmd) { $SignTool = $cmd.Source }
    else {
        $base = Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\bin"
        $tool = Get-ChildItem -Path $base -Filter signtool.exe -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.Directory.Name -eq "x64" } | Sort-Object FullName -Descending | Select-Object -First 1
        if ($tool) { $SignTool = $tool.FullName }
    }
}
if (-not $SignTool -or -not (Test-Path -LiteralPath $SignTool)) { throw "SignTool was not found." }
$File = (Resolve-Path -LiteralPath $File).Path
& $SignTool sign /sha1 $Thumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $File
if ($LASTEXITCODE) { throw "Signing failed." }
& $SignTool verify /pa /all $File
if ($LASTEXITCODE) { throw "Signature verification failed." }
$signature = Get-AuthenticodeSignature -LiteralPath $File
if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Thumbprint -ne $Thumbprint) {
    throw "The signature is not trusted or belongs to another certificate."
}
