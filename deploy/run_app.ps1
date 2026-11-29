$ErrorActionPreference = "Stop"
$ProductRoot = Split-Path $PSScriptRoot -Parent
Set-Location $ProductRoot

$LogDir = Join-Path $ProductRoot "logs"
New-Item -ItemType Directory -Force $LogDir | Out-Null
$LogPath = Join-Path $LogDir "app.log"

$env:APP_DB_PATH = Join-Path $ProductRoot "data\product.db"
$env:PYTHONUTF8 = "1"

python -m uvicorn main:app --host 127.0.0.1 --port 8787 *>> $LogPath
