$ErrorActionPreference = "Stop"

$StartupFile = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\AI-PM-Growth.vbs"
if (Test-Path $StartupFile) {
  Remove-Item -LiteralPath $StartupFile
}

pm2 delete ai-pm-growth 2>$null
pm2 save

Write-Host "Automatic startup removed."
