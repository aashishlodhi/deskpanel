# Remove DeskPanel on Windows. Asks before deleting your settings.
$src = if ($env:DESKPANEL_DIR) { $env:DESKPANEL_DIR } else { Join-Path $env:USERPROFILE ".deskpanel-src" }
$data = Join-Path $env:APPDATA "DeskPanel"
if (Test-Path $src) { Push-Location $src; try { python -m deskpanel --uninstall } catch { py -3 -m deskpanel --uninstall }; Pop-Location }
else { try { python -m deskpanel --uninstall } catch {} }
if (Test-Path $src) { Remove-Item $src -Recurse -Force }
$a = Read-Host "Also delete your settings and secret key in '$data'? [y/N]"
if ($a -match '^[yY]') { Remove-Item $data -Recurse -Force -ErrorAction SilentlyContinue; Write-Host "Deleted." } else { Write-Host "Kept." }
Write-Host "DeskPanel removed."
