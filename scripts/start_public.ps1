<#
.SYNOPSIS
  Tuần 8 (B3'/B7'): Khởi động bản demo công khai miễn phí.
  Ưu tiên ngrok free dev domain cố định (đọc NGROK_DOMAIN từ .env.production),
  dự phòng Cloudflare Quick Tunnel (cloudflared — URL đổi mỗi lần chạy).
  Không tự cài đặt công cụ, không đăng ký tài khoản, không in giá trị bí mật.
#>
param(
  [switch]$RealLlm,
  [switch]$NoTunnel,
  [switch]$UseDockerBackend,
  [ValidateSet("auto", "ngrok", "cloudflared")]
  [string]$Tunnel = "auto"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".env.production")) {
  Write-Error "Thiếu .env.production. Hãy sao chép từ .env.production.example và điền cấu hình."
}

function Get-EnvKeyFromFile {
  param([string]$Path, [string]$Key)
  foreach ($line in Get-Content $Path) {
    $trimmed = $line.Trim()
    if ($trimmed.StartsWith("#") -or [string]::IsNullOrWhiteSpace($trimmed)) { continue }
    if ($trimmed -match "^$([regex]::Escape($Key))=(.*)$") {
      return $Matches[1].Trim().Trim('"').Trim("'")
    }
  }
  return ""
}

$effectiveProvider = if ($RealLlm) { "gemini" } else { (Get-EnvKeyFromFile ".env.production" "LLM_PROVIDER") }
if ([string]::IsNullOrWhiteSpace($effectiveProvider)) { $effectiveProvider = "fake" }
if ($effectiveProvider.ToLower() -eq "gemini") {
  $rawDayCap = Get-EnvKeyFromFile ".env.production" "LLM_GLOBAL_PER_DAY"
  $dayCap = 0
  [void][int]::TryParse($rawDayCap, [ref]$dayCap)
  if ($dayCap -le 0) {
    Write-Error "TỪ CHỐI KHỞI ĐỘNG: LLM_PROVIDER=gemini nhưng LLM_GLOBAL_PER_DAY chưa đặt hoặc bằng 0 trong .env.production. Hãy đặt hạn mức ngày thấp (ví dụ LLM_GLOBAL_PER_DAY=180) trước khi mở demo công khai."
  }
}

$vercelJson = Join-Path $Root "frontend\vercel.json"
if ((Test-Path $vercelJson) -and ((Get-Content $vercelJson -Raw) -match "REPLACE_WITH_YOUR_TUNNEL_DOMAIN")) {
  Write-Warning "LƯU Ý TRƯỚC KHI DEPLOY VERCEL: frontend/vercel.json vẫn còn placeholder REPLACE_WITH_YOUR_TUNNEL_DOMAIN — hãy thay bằng tên miền tunnel thật rồi mới deploy."
}

function Get-NgrokDomainFromEnvFile {
  param([string]$Path)
  return Get-EnvKeyFromFile -Path $Path -Key "NGROK_DOMAIN"
}

function Test-HealthUrl {
  param(
    [string]$Url,
    [hashtable]$Headers = @{}
  )
  for ($i = 1; $i -le 12; $i++) {
    try {
      $resp = Invoke-WebRequest -Uri "$Url/health" -Headers $Headers -UseBasicParsing -TimeoutSec 5
      if ($resp.StatusCode -eq 200) {
        Write-Host "[OK] /health qua $Url phản hồi 200."
        return $true
      }
    } catch {
      Start-Sleep -Seconds 2
    }
  }
  Write-Warning "[CHƯA SẴN SÀNG] Không nhận được 200 từ $Url/health sau 24 giây."
  return $false
}

Write-Host "1) Khởi động hạ tầng Docker (docker-compose.prod.yml)..."
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
  if ($UseDockerBackend) {
    docker compose -f docker-compose.prod.yml --env-file .env.production up -d --wait
  } else {
    docker compose -f docker-compose.prod.yml --env-file .env.production up -d --wait db qdrant
  }
  $composeExit = $LASTEXITCODE
} finally {
  $ErrorActionPreference = $prevEap
}
if ($composeExit -ne 0) { Write-Error "docker compose up thất bại (mã thoát $composeExit)." }
if (-not $UseDockerBackend) {
  $provider = if ($RealLlm) { "gemini" } else { "fake" }
  Write-Host "2) Mở backend FastAPI 1 worker (127.0.0.1:8000, LLM_PROVIDER=$provider)..."
  $backendCmd = "Set-Location '$Root'; `$env:LLM_PROVIDER='$provider'; .\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1"
  Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd
}

[void](Test-HealthUrl -Url "http://127.0.0.1:8000")

if (-not $NoTunnel) {
  $ngrokDomain = Get-NgrokDomainFromEnvFile ".env.production"
  $hasNgrok = [bool](Get-Command ngrok -ErrorAction SilentlyContinue)
  $hasCloudflared = [bool](Get-Command cloudflared -ErrorAction SilentlyContinue)

  $chosen = ""
  if ($Tunnel -eq "ngrok" -or ($Tunnel -eq "auto" -and $hasNgrok -and -not [string]::IsNullOrWhiteSpace($ngrokDomain))) {
    if (-not $hasNgrok) {
      Write-Error "Chưa cài ngrok. Cài đặt thủ công (ví dụ: winget install ngrok.ngrok) và chạy 'ngrok config add-authtoken <TOKEN>' trước."
    }
    if ([string]::IsNullOrWhiteSpace($ngrokDomain)) {
      Write-Error "Chưa khai báo NGROK_DOMAIN trong .env.production (tên miền dev cố định miễn phí của ngrok)."
    }
    $chosen = "ngrok"
  } elseif ($Tunnel -eq "cloudflared" -or ($Tunnel -eq "auto" -and $hasCloudflared)) {
    if (-not $hasCloudflared) {
      Write-Error "Chưa cài cloudflared. Cài đặt thủ công (ví dụ: winget install Cloudflare.cloudflared) hoặc cấu hình ngrok."
    }
    $chosen = "cloudflared"
  } else {
    Write-Warning "Không tìm thấy ngrok (có NGROK_DOMAIN) hoặc cloudflared. Bỏ qua mở tunnel."
  }

  if ($chosen -eq "ngrok") {
    $publicUrl = "https://$ngrokDomain"
    Write-Host "3) Mở ngrok (tên miền cố định miễn phí): $publicUrl -> http://127.0.0.1:8000"
    Write-Host "   (Chỉ tunnel cổng 8000; KHÔNG tunnel PostgreSQL 5432 hay Qdrant 6333.)"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "ngrok http --domain=$ngrokDomain 8000"
    Write-Host "   URL công khai cố định: $publicUrl"
    [void](Test-HealthUrl -Url $publicUrl -Headers @{ "ngrok-skip-browser-warning" = "true" })
  } elseif ($chosen -eq "cloudflared") {
    Write-Host "3) Dự phòng: mở Cloudflare Quick Tunnel -> http://127.0.0.1:8000"
    Write-Host "   LƯU Ý: URL https://*.trycloudflare.com ĐỔI MỖI LẦN CHẠY — cần cập nhật frontend/vercel.json và redeploy Vercel."
    $logFile = Join-Path $env:TEMP "cloudflared_tutor.log"
    if (Test-Path $logFile) { Remove-Item $logFile -Force }
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cloudflared tunnel --url http://127.0.0.1:8000 2>&1 | Tee-Object -FilePath '$logFile'"
    $cfUrl = ""
    for ($i = 1; $i -le 15; $i++) {
      Start-Sleep -Seconds 2
      if (Test-Path $logFile) {
        $match = Select-String -Path $logFile -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" -AllMatches | Select-Object -First 1
        if ($match) {
          $cfUrl = $match.Matches[0].Value
          break
        }
      }
    }
    if ($cfUrl) {
      Write-Host "   URL công khai tạm thời: $cfUrl"
      [void](Test-HealthUrl -Url $cfUrl)
    } else {
      Write-Warning "Chưa đọc được URL trycloudflare.com từ log; hãy xem trực tiếp cửa sổ cloudflared."
    }
  }
}

Write-Host "Hoàn tất. Chạy smoke test: python scripts/smoke_prod.py --base-url http://127.0.0.1:8000"
