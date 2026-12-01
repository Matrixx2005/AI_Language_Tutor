<#
.SYNOPSIS
  Tuần 8 (B3'/B7'): Dừng bản demo công khai (tắt ngrok, cloudflared và uvicorn; thêm -Docker để dừng container mà KHÔNG xóa volume dữ liệu).
#>
param([switch]$Docker)
$ErrorActionPreference = "SilentlyContinue"
Get-Process ngrok | Stop-Process -Force
Get-Process cloudflared | Stop-Process -Force
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "uvicorn.*app\.main:app" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
if ($Docker) {
  $Root = Split-Path -Parent $PSScriptRoot
  Set-Location $Root
  docker compose -f docker-compose.prod.yml stop
}
Write-Host "Đã dừng dịch vụ công khai (ngrok/cloudflared/uvicorn)."
