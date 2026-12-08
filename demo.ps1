# demo.ps1 - one-command demo startup.
#
# Opens two PowerShell windows:
#   1. Backend  (uvicorn on 127.0.0.1:8000, model LOADED - unlike the Render deploy)
#   2. Frontend (next dev on 127.0.0.1:3000, pointed at the local backend)
#
# Both windows stay open. Close them with Ctrl+C or just X them.
#
# Run from the project root:
#   powershell -ExecutionPolicy Bypass -File .\demo.ps1

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
if (-not $Root) { $Root = (Get-Location).Path }
Set-Location $Root

$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "ERROR: .venv not found. Create it with: python -m venv .venv ; .\.venv\Scripts\pip install -r backend\requirements.txt"
    exit 1
}

# --- backend ---
# Ensure the local backend loads the model (overrides any SKIP_MODEL_LOAD
# someone might have left behind in the shell).
$BackendCmd = @"
Write-Host "==== BACKEND (local demo) ====" -ForegroundColor Green
Write-Host "URL  http://127.0.0.1:8000/docs" -ForegroundColor Gray
Write-Host "Loading the fine-tuned Granite TTM R3 model - takes ~15 seconds on first boot." -ForegroundColor Gray
Write-Host ""
Set-Location '$Root'
`$env:SKIP_MODEL_LOAD = 'False'
& '$VenvPython' -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload-dir backend
"@

Start-Process -FilePath "powershell.exe" -ArgumentList @(
    "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $BackendCmd
) -WorkingDirectory $Root | Out-Null

# --- frontend ---
# Production build, not `npm run dev`. Dev mode compiles each route the
# first time it is visited, which adds 3-10 s of dead air per page and
# makes a live demo look broken. `next build` once up front, then every
# page is served instantly.
$FrontendCmd = @"
Write-Host "==== FRONTEND (local demo) ====" -ForegroundColor Cyan
Write-Host "URL  http://127.0.0.1:3000" -ForegroundColor Gray
Write-Host "Backend: http://127.0.0.1:8000/api/v1" -ForegroundColor Gray
Write-Host ""
Set-Location '$(Join-Path $Root 'frontend')'
`$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8000/api/v1'
`$env:PATH = 'C:\Program Files\nodejs;' + `$env:PATH
Write-Host "Building production bundle (about 60-90 seconds, one time)..." -ForegroundColor Yellow
npm run build
if (`$LASTEXITCODE -ne 0) {
    Write-Host "BUILD FAILED - falling back to dev mode (slower first page load)." -ForegroundColor Red
    npm run dev
} else {
    Write-Host ""
    Write-Host "Build done. Serving production bundle - pages load instantly." -ForegroundColor Green
    Write-Host ""
    npm run start -- --hostname 127.0.0.1 --port 3000
}
"@

Start-Process -FilePath "powershell.exe" -ArgumentList @(
    "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $FrontendCmd
) -WorkingDirectory (Join-Path $Root "frontend") | Out-Null

Start-Sleep -Seconds 1

Write-Host ""
Write-Host "Two PowerShell windows just opened:" -ForegroundColor Yellow
Write-Host "  1. Backend  - wait ~20 sec for 'Application startup complete'" -ForegroundColor Gray
Write-Host "  2. Frontend - wait ~5 sec for 'Ready on http://127.0.0.1:3000'" -ForegroundColor Gray
Write-Host ""
Write-Host "Then open:  http://127.0.0.1:3000/login" -ForegroundColor Green
Write-Host ""
Write-Host "Sign in with the admin account seeded by backend/scripts/seed_admin.py" -ForegroundColor Gray
Write-Host "(ADMIN_EMAIL / ADMIN_PASSWORD are read from .env, which is gitignored)." -ForegroundColor Gray
Write-Host ""
Write-Host "Forecasts run LOCALLY with the model loaded."
Write-Host "Writes still land in Supabase, so they show up on the public Vercel site too."
