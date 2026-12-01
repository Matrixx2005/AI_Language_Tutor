<#
.SYNOPSIS
  Tuần 8 (B6'): Sao lưu và khôi phục PostgreSQL bằng pg_dump/psql qua Docker Compose.
  Ví dụ:
    .\scripts\backup_restore.ps1 -Action backup -File backups\tutor_20261201.sql
    .\scripts\backup_restore.ps1 -Action restore -File backups\tutor_20261201.sql -TargetDb ai_language_tutor_test
#>
param(
  [Parameter(Mandatory=$true)][ValidateSet("backup","restore")]$Action,
  [Parameter(Mandatory=$true)][string]$File,
  [string]$ComposeFile = "docker-compose.yml",
  [string]$PgUser = "tutor",
  [string]$TargetDb = "ai_language_tutor"
)
$ErrorActionPreference = "Stop"

if ($Action -eq "backup") {
  $dir = Split-Path -Parent $File
  if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
  docker compose -f $ComposeFile exec -T postgres pg_dump -U $PgUser -d $TargetDb --clean --if-exists > $File
  Write-Host "Đã sao lưu DB '$TargetDb' ra '$File'."
} else {
  if (-not (Test-Path $File)) { Write-Error "Không tìm thấy tệp sao lưu: $File" }
  Get-Content $File -Raw | docker compose -f $ComposeFile exec -T postgres psql -U $PgUser -d $TargetDb
  Write-Host "Đã khôi phục '$File' vào DB '$TargetDb'."
}
