$ErrorActionPreference = "Stop"
$response = Invoke-RestMethod "http://127.0.0.1:8787/api/health" -TimeoutSec 10
if ($response.status -ne "ok") {
  throw "Health check failed"
}
Write-Host "Health check passed: $($response.product)"
