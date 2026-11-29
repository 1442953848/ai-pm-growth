$ErrorActionPreference = "Stop"

$ProductRoot = Split-Path $PSScriptRoot -Parent
$Config = Join-Path $PSScriptRoot "ecosystem.config.cjs"
$StartupSource = Join-Path $PSScriptRoot "start_at_login.vbs"
$StartupDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
$StartupTarget = Join-Path $StartupDir "AI-PM-Growth.vbs"

Set-Location $ProductRoot
New-Item -ItemType Directory -Force "logs" | Out-Null

pm2 startOrReload $Config
pm2 save

New-Item -ItemType Directory -Force $StartupDir | Out-Null
Copy-Item $StartupSource $StartupTarget -Force

Write-Host "Local runtime installed."
Write-Host "Application: http://127.0.0.1:8787"
Write-Host "PM2 app: ai-pm-growth"
Write-Host "Startup file: $StartupTarget"
