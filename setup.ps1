# Run this script from a reviewed DeskPanel checkout; it does not download code.
$ErrorActionPreference = "Stop"
$Dest = if ($env:DESKPANEL_DIR)  { $env:DESKPANEL_DIR }  else { Join-Path $env:USERPROFILE ".deskpanel-src" }
if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) {
  throw "Run setup.ps1 from a reviewed DeskPanel checkout; remote self-installation is disabled."
}
$SourcePackage = Join-Path $PSScriptRoot "deskpanel"
if (-not (Test-Path -LiteralPath (Join-Path $SourcePackage "__main__.py"))) {
  throw "Run setup.ps1 from a reviewed DeskPanel checkout; remote self-installation is disabled."
}

if ([string]::IsNullOrWhiteSpace($Dest)) { throw "DESKPANEL_DIR must not be empty." }
if (Test-Path -LiteralPath $Dest) {
  $destItem = Get-Item -LiteralPath $Dest -Force
  if (-not $destItem.PSIsContainer) { throw "The destination exists and is not a directory: $Dest" }
  if ($destItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
    throw "Refusing to install through a symbolic-link destination: $Dest"
  }
  $packagePath = Join-Path $Dest "deskpanel"
  if ($destItem.GetFileSystemInfos().Count -gt 0 -and -not (Test-Path -LiteralPath (Join-Path $packagePath "__main__.py"))) {
    throw "The destination is not an existing DeskPanel installation; choose an empty directory with DESKPANEL_DIR."
  }
  if ((Test-Path -LiteralPath $packagePath) -and
      ((Get-Item -LiteralPath $packagePath -Force).Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
    throw "Refusing to install through a symbolic-link package directory: $packagePath"
  }
}

$py = $null; $pyArgs = @()
$candidates = @(
  @{ exe = "py";      args = @("-3") },
  @{ exe = "python";  args = @() },
  @{ exe = "python3"; args = @() }
)
foreach ($c in $candidates) {
  if (Get-Command $c.exe -ErrorAction SilentlyContinue) {
    & $c.exe @($c.args) -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $py = $c.exe; $pyArgs = $c.args; break }
  }
}
if (-not $py) { Write-Host "Python 3.9+ not found. Install it from python.org or the Microsoft Store, then run this again."; exit 1 }

New-Item -ItemType Directory -Path $Dest -Force | Out-Null
Copy-Item -Path $SourcePackage -Destination $Dest -Recurse -Force

Write-Host "==> Installing Windows IANA time-zone data"
& $py @($pyArgs) -m pip install --user "tzdata>=2024.1"
if ($LASTEXITCODE -ne 0) {
  throw "Could not install the required time-zone data. Ensure pip and internet access are available, then retry."
}

Write-Host "==> Installing the login item (starts automatically, no window)"
Set-Location $Dest
& $py @($pyArgs) -m deskpanel --install
if ($LASTEXITCODE -ne 0) { throw "Login-item installation failed. Run 'python -m deskpanel --doctor' for diagnostics." }
Write-Host "DeskPanel setup completed. Run 'python -m deskpanel --url' to view access details."
if (-not $env:DESKPANEL_TLS_CERT -or -not $env:DESKPANEL_TLS_KEY) {
  Write-Host "LAN phone access is disabled until a trusted TLS certificate and key are configured."
}
Write-Host "If Windows asks about the firewall, choose 'Private networks' after configuring TLS."
