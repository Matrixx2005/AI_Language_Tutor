<#
.SYNOPSIS
  Tuần 8 (B3'): Khởi động bản demo công khai miễn phí (Docker prod + FastAPI 1 worker + cloudflared tunnel).
  Không đọc hay in .env.production. Mặc định dùng -Fake nếu chưa chỉ định -RealLlm.
#>
param(
  [switch]$RealLlm,
  [switch]$NoTunnel
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".env.production")) {
  Write-Error "Thiếu .env.production. Hãy sao chép từ .env.production.example và điền mật khẩu/JWT_SECRET/INVITE_CODES."
}

Write-Host "1) Khởi động PostgreSQL + Qdrant (docker-compose.prod.yml)..."
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --wait

$provider = if ($RealLlm) { "gemini" } else { "fake" }
Write-Host "2) Mở backend FastAPI 1 worker (127.0.0.1:8000, LLM_PROVIDER=$provider)..."
$backendCmd = "Set-Location '$Root'; `$env:LLM_PROVIDER='$provider'; .\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd

if (-not $NoTunnel) {
  Write-Host "3) Mở Cloudflare Quick Tunnel trỏ vào http://127.0.0.1:8000 (chỉ backend API; KHÔNG tunnel 5432/6333)..."
  Write-Host "   Sao chép URL https://*.trycloudflare.com dán vào frontend/vercel.json rồi redeploy Vercel."
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "cloudflared tunnel --url http://127.0.0.1:8000"
}
Write-Host "Hoàn tất. Kiểm tra bằng: python scripts/smoke_prod.py --base-url http://127.0.0.1:8000"
