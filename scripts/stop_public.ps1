<#
.SYNOPSIS
  Tuần 8 (B3'): Dừng bản demo công khai (tắt cloudflared và uvicorn; thêm -Docker để dừng DB/Qdrant mà KHÔNG xóa dữ liệu).
#>
param([switch]$Docker)
$ErrorActionPreference = "SilentlyContinue"
Get-Process cloudflared | Stop-Process -Force
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "uvicorn.*app\.main:app" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
if ($Docker) {
  $Root = Split-Path -Parent $PSScriptRoot
  Set-Location $Root
  docker compose -f docker-compose.prod.yml stop
}
Write-Host "Đã dừng dịch vụ công khai."
