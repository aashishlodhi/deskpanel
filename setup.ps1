# DeskPanel installer for Windows (PowerShell):
#   irm https://raw.githubusercontent.com/aashishlodhi/deskpanel/main/setup.ps1 | iex
$ErrorActionPreference = "Stop"
$Repo = if ($env:DESKPANEL_REPO) { $env:DESKPANEL_REPO } else { "aashishlodhi/deskpanel" }
$Ref  = if ($env:DESKPANEL_REF)  { $env:DESKPANEL_REF }  else { "main" }
$Dest = if ($env:DESKPANEL_DIR)  { $env:DESKPANEL_DIR }  else { Join-Path $env:USERPROFILE ".deskpanel-src" }

if ($Repo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') { throw "DESKPANEL_REPO must be in owner/repository format." }
if ($Ref -notmatch '^[A-Za-z0-9._/-]+$') { throw "DESKPANEL_REF contains unsupported characters." }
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

Write-Host "==> Downloading $Repo@$Ref"
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("deskpanel-" + [guid]::NewGuid())
try {
  New-Item -ItemType Directory -Path $tmp | Out-Null
  $zip = Join-Path $tmp "src.zip"
  Invoke-WebRequest "https://github.com/$Repo/archive/refs/heads/$Ref.zip" -OutFile $zip
  $extract = Join-Path $tmp "source"
  Expand-Archive $zip -DestinationPath $extract
  $sourceRoot = Get-ChildItem $extract -Directory | Select-Object -First 1
  if (-not $sourceRoot) { throw "The downloaded archive has no source directory." }
  $sourcePackage = Join-Path $sourceRoot.FullName "deskpanel"
  if (-not (Test-Path -LiteralPath (Join-Path $sourcePackage "__main__.py"))) {
    throw "The downloaded archive does not contain the DeskPanel package."
  }

  New-Item -ItemType Directory -Path $Dest -Force | Out-Null
  Copy-Item -Path $sourcePackage -Destination $Dest -Recurse -Force

  Write-Host "==> Installing Windows IANA time-zone data"
  & $py @($pyArgs) -m pip install --user "tzdata>=2024.1"
  if ($LASTEXITCODE -ne 0) {
    throw "Could not install the required time-zone data. Ensure pip and internet access are available, then retry."
  }

  Write-Host "==> Installing the login item (starts automatically, no window)"
  Set-Location $Dest
  & $py @($pyArgs) -m deskpanel --install
  if ($LASTEXITCODE -ne 0) { throw "Login-item installation failed. Run 'python -m deskpanel --doctor' for diagnostics." }
  Write-Host "DeskPanel setup completed. Run 'python -m deskpanel --url' to get the phone address."
  Write-Host "If Windows asks about the firewall, choose 'Private networks' so your phone can connect."
}
finally {
  if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
}
