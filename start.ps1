Param(
    [switch]$Headless,
    [switch]$BackendOnly,
    [switch]$NoBrowser,
    [switch]$RestartGimp
)

# --- SOTA Headless Standard 2026 ---
if ($Headless -and ($Host.Name -ne 'ConsoleHost' -or -not (Get-Variable -Name "NoRelaunch" -ErrorAction SilentlyContinue))) {
    $argList = @("-File", $PSCommandPath, "-NoRelaunch")
    if ($BackendOnly) { $argList += "-BackendOnly" }
    $argList += "-NoBrowser"
    Start-Process pwsh.exe -ArgumentList $argList -WindowStyle Hidden
    exit
}

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot
$RepoVersion = try {
    ((Select-String -LiteralPath (Join-Path $RepoRoot 'pyproject.toml') -Pattern '^version = "(.*)"' | Select-Object -First 1).Matches.Groups[1].Value)
} catch { 'unknown' }

Write-Host "=== gimp-mcp Industrial Startup (v$RepoVersion) ===" -ForegroundColor Cyan

# 1. Kill stale ports
$WebPort = 10772
$BackendPort = 10773
$FleetStartPath = Join-Path $RepoRoot "scripts\FleetStartMode.ps1"
if (-not (Test-Path -LiteralPath $FleetStartPath)) {
    Write-Host "ERROR: Missing vendored launcher helper: $FleetStartPath" -ForegroundColor Red
    exit 1
}
. $FleetStartPath

$BridgePort = 10824

function Clear-Port {
    param([int]$Port)
    $conns = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
    if (-not $conns) { return $true }
    $pids = $conns | Where-Object { $_.OwningProcess -gt 4 } | Select-Object -ExpandProperty OwningProcess -Unique
    if (-not $pids) { return $true }
    foreach ($pidKill in $pids) {
        Write-Host "  Port $Port occupied by PID $pidKill - attempting kill..." -ForegroundColor Yellow
        try {
            $proc = Get-Process -Id $pidKill -ErrorAction Stop
            $proc.Kill()
            $proc.WaitForExit(2000)
            Write-Host "    Killed PID $pidKill" -ForegroundColor DarkGreen
        } catch {
            try { Stop-Process -Id $pidKill -Force -ErrorAction Stop; Write-Host "    Killed PID $pidKill (force)" -ForegroundColor DarkGreen } catch {
                Write-Host "    Trying taskkill for PID $pidKill ..." -ForegroundColor DarkYellow
                $null = taskkill /F /PID $pidKill 2> $null
                Start-Sleep -Seconds 1
                $still = Get-Process -Id $pidKill -ErrorAction SilentlyContinue
                if ($still) {
                    Write-Host "    taskkill failed, trying WMI Terminate for PID $pidKill ..." -ForegroundColor DarkYellow
                    try { $null = Get-CimInstance Win32_Process -Filter "ProcessId = $pidKill" | Invoke-CimMethod -MethodName Terminate } catch {}
                    Start-Sleep -Seconds 1
                    $still = Get-Process -Id $pidKill -ErrorAction SilentlyContinue
                    if ($still) {
                        $owner = (Get-CimInstance Win32_Process -Filter "ProcessId = $pidKill" -ErrorAction SilentlyContinue).GetOwner().User
                        Write-Host "    FAILED to kill PID $pidKill (user: $owner) - open Task Manager as Admin" -ForegroundColor Red
                        Write-Host "    Or run: wmic process where ProcessId=$pidKill delete" -ForegroundColor Gray
                        return $false
                    } else {
                        Write-Host "    Killed PID $pidKill via WMI Terminate" -ForegroundColor DarkGreen
                    }
                } else {
                    Write-Host "    Killed PID $pidKill via taskkill" -ForegroundColor DarkGreen
                }
            }
        }
    }
    Start-Sleep -Seconds 1
    $remain = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Listen' }
    if ($remain) {
        $remainingPid = ($remain | Select-Object -First 1).OwningProcess
        Write-Host "  Port $Port STILL occupied by PID $remainingPid after kill attempts" -ForegroundColor Red
        return $false
    }
    return $true
}

Write-Host "[0/3] Clearing ports..." -ForegroundColor Yellow
$allClear = $true
foreach ($p in @($WebPort, $BackendPort)) {
    if (-not (Clear-Port -Port $p)) { $allClear = $false }
}
if (-not $allClear) {
    Write-Host "`nSQUATTER DIAGNOSTIC:" -ForegroundColor Red
    foreach ($p in @($WebPort, $BackendPort)) {
        $conns = Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Listen' }
        if ($conns) {
            foreach ($c in $conns) {
                $targetPid = $c.OwningProcess
                $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
                Write-Host "  Port $p : PID $targetPid $($proc.ProcessName) (started $($proc.StartTime))" -ForegroundColor Red
                try { $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId = $targetPid" -ErrorAction Stop).CommandLine; if ($cmd) { Write-Host "    Command: $cmd" -ForegroundColor Gray } } catch {}
            }
        }
    }
    Write-Host "Close these processes manually and retry." -ForegroundColor Red
    exit 1
}
Write-Host "  [ok] Ports are free" -ForegroundColor DarkGreen

# 2. Python deps
if ($env:SKIP_SYNC -eq "1") {
    Write-Host "[1/3] Skipping Python deps (SKIP_SYNC=1)" -ForegroundColor DarkGray
} else {
    Write-Host "[1/3] Syncing Python deps (uv sync --extra dev) ..." -ForegroundColor Cyan
    Set-Location $RepoRoot
    # NOTE: --extra dev is deliberate (not bare `uv sync`): bare sync PRUNES dev
    # packages (pre-commit, pytest) from .venv on every launch and breaks the
    # repo's own commit hooks right after starting the app. End-user cost is
    # a few extra packages; dev-machine correctness wins.
    uv sync --extra dev
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

# 2b. Install the GIMP MCP Bridge plug-in (same routine as `just bridge-install`)
Write-Host "[1.5/3] Installing GIMP MCP Bridge plug-in..." -ForegroundColor Yellow
Set-Location $RepoRoot
uv run --no-sync python -m gimp_mcp.bridge_install
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Bridge plug-in not installed. The server works without it, see docs/ONBOARDING.md" -ForegroundColor Yellow
}

function Test-Bridge {
    [bool](Get-NetTCPConnection -LocalPort $BridgePort -State Listen -ErrorAction SilentlyContinue)
}

$gimpProcs = @(Get-Process -Name "gimp-3", "gimp-3.*" -ErrorAction SilentlyContinue)
if ($RestartGimp) {
    $gimpExe = "$env:LOCALAPPDATA\Programs\GIMP 3\bin\gimp-3.exe"
    if (-not (Test-Path -LiteralPath $gimpExe)) { $gimpExe = "$env:ProgramFiles\GIMP 3\bin\gimp-3.exe" }
    if ($gimpProcs) {
        if ($gimpProcs[0].Path) { $gimpExe = $gimpProcs[0].Path }
        Write-Host "  Stopping GIMP (PID $($gimpProcs.Id -join ', '))..." -ForegroundColor Cyan
        $gimpProcs | Stop-Process -Force -ErrorAction SilentlyContinue
    }
    # Poll: the old GIMP and its bridge must be gone before a new one starts (TRAPS_AND_PITFALLS.md #36)
    for ($i = 0; $i -lt 30 -and ((Test-Bridge) -or ($gimpProcs | Where-Object { -not $_.HasExited })); $i++) { Start-Sleep -Milliseconds 500 }
    if (Test-Bridge) {
        Write-Host "  Port $BridgePort is still in use after 15s, so GIMP was not started." -ForegroundColor Yellow
    } elseif (-not (Test-Path -LiteralPath $gimpExe)) {
        Write-Host "  GIMP was not found at $gimpExe. Start it yourself, the bridge starts with it." -ForegroundColor Yellow
    } else {
        Write-Host "  Starting GIMP, the bridge starts with it..." -ForegroundColor Cyan
        Start-Process -FilePath $gimpExe
        for ($i = 0; $i -lt 60 -and -not (Test-Bridge); $i++) { Start-Sleep -Seconds 1 }
        if (Test-Bridge) {
            Write-Host "  [ok] GIMP bridge active on port $BridgePort" -ForegroundColor DarkGreen
        } else {
            Write-Host "  No bridge after 60s. Start it in GIMP: Filters > Development > MCP > Start MCP Bridge" -ForegroundColor Yellow
        }
    }
} elseif (Test-Bridge) {
    Write-Host "  [ok] GIMP bridge active on port $BridgePort" -ForegroundColor DarkGreen
} elseif ($gimpProcs) {
    Write-Host "  GIMP is open without the bridge. Restart GIMP, or use Filters > Development > MCP > Start MCP Bridge" -ForegroundColor DarkYellow
} else {
    Write-Host "  GIMP is not open. The bridge starts when you open it." -ForegroundColor DarkGray
}

# 3. Start Backend
Write-Host "[2/3] Starting Backend (port $BackendPort) ..." -ForegroundColor Cyan
$backendProc = Start-Process uv -ArgumentList "run", "uvicorn", "gimp_mcp.http_app:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $RepoRoot -PassThru -NoNewWindow
Write-Host "  [ok] Backend PID: $($backendProc.Id)" -ForegroundColor DarkGreen

if ($BackendOnly) {
    Write-Host "Backend-only mode active. Press Ctrl+C to exit." -ForegroundColor Yellow
    Wait-Process -Id $backendProc.Id
    exit
}

# Wait for backend readiness
Write-Host "  Waiting for backend..." -ForegroundColor DarkGray
$backendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $null = Invoke-WebRequest -Uri "http://127.0.0.1:${BackendPort}/api/health" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
        $backendReady = $true; break
    } catch { Start-Sleep -Seconds 1 }
}
if (-not $backendReady) {
    Write-Host "  Backend not ready after 30s. Frontend may fail." -ForegroundColor Yellow
} else {
    # Fleet depot advertise — let depot-mcp know where this repo's depot lives
    try { & "D:\Dev\repos\mcp-central-docs\scripts\advertise-depot.ps1" -DepotMcpUrl "http://127.0.0.1:10727" } catch {}
}

# 4. Start Frontend
Write-Host "[3/3] Starting Frontend (port $WebPort) ..." -ForegroundColor Cyan
$frontendDir = Join-Path $RepoRoot "webapp\frontend"
if (-not (Test-Path $frontendDir)) { $frontendDir = Join-Path $RepoRoot "webapp" }
if (-not (Test-Path $frontendDir)) { Write-Host "  Frontend directory not found!" -ForegroundColor Red; exit 1 }
Set-Location $frontendDir
if (-not (Test-Path "node_modules")) { npm install }
# NOTE: launch vite via node directly, NOT `Start-Process npm` - npm resolves to
# npm.ps1 under PowerShell, which Start-Process cannot CreateProcess (dies as
# "%1 is not a valid Win32 application" and the frontend never listens).
$viteBin = Join-Path $frontendDir "node_modules\vite\bin\vite.js"
$frontendLog = Join-Path ([IO.Path]::GetTempPath()) "gimp-mcp-frontend.log"
$frontendProc = Start-Process node -ArgumentList "`"$viteBin`"", "--port", "$WebPort", "--host", "127.0.0.1" `
    -WorkingDirectory $frontendDir -RedirectStandardOutput $frontendLog -RedirectStandardError "$frontendLog.err" `
    -NoNewWindow -PassThru
Start-Sleep -Seconds 3
if ($frontendProc.HasExited) {
    Write-Host "  Frontend failed to start. Tail of $frontendLog :" -ForegroundColor Red
    Get-Content $frontendLog -Tail 15 -ErrorAction SilentlyContinue
    Get-Content "$frontendLog.err" -Tail 15 -ErrorAction SilentlyContinue
}

Write-Host "Startup Complete." -ForegroundColor Green
if (-not $NoBrowser) {
    Write-Host "  Waiting for frontend..." -ForegroundColor DarkGray
    $frontendReady = $false
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $null = Invoke-WebRequest -Uri "http://127.0.0.1:${WebPort}/" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
            $frontendReady = $true; break
        } catch { Start-Sleep -Seconds 1 }
    }
    if ($frontendReady) {
        Start-Process "http://localhost:$WebPort"
        Write-Host "  Browser launched." -ForegroundColor Green
    } else {
        Write-Host "  Frontend not ready after 30s. Open http://localhost:$WebPort manually." -ForegroundColor Yellow
    }
}

# Keep alive
try {
    while ($true) {
        Start-Sleep -Seconds 5
        if ($backendProc.HasExited) { Write-Host "Backend exited!" -ForegroundColor Red; break }
    }
} finally {
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
