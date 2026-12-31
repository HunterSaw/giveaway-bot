<# 
.SYNOPSIS
    Auto deploy Giveaway Bot to Railway.app
.DESCRIPTION
    Installs tools, creates GitHub repo, deploys to Railway, opens browser for env vars.
#>

param(
    [string]$GitHubRepoName = "giveaway-bot",
    [string]$RailwayProjectName = "giveaway-bot"
)

$ErrorActionPreference = "Stop"
$ProjectPath = "E:\bottg"

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  AUTO DEPLOY GIVEAWAY BOT TO RAILWAY.APP" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

function Test-Command($cmd) {
    try { $null = Get-Command $cmd -ErrorAction Stop; return $true } catch { return $false }
}

function Install-Winget($id, $name) {
    Write-Host "Installing $name via winget..." -ForegroundColor Yellow
    winget install --id $id --accept-source-agreements --accept-package-agreements --silent
}

function Install-Scoop($name) {
    Write-Host "Installing $name via scoop..." -ForegroundColor Yellow
    scoop install $name
}

function Install-Choco($name) {
    Write-Host "Installing $name via chocolatey..." -ForegroundColor Yellow
    choco install $name -y
}

# 1. CHECK GIT
Write-Host "=== 1/6 CHECKING GIT ===" -ForegroundColor Green
if (-not (Test-Command git)) {
    Write-Host "Git not found, installing..." -ForegroundColor Yellow
    if (Test-Command winget) { Install-Winget "Git.Git" "Git" }
    elseif (Test-Command scoop) { Install-Scoop "git" }
    elseif (Test-Command choco) { Install-Choco "git" }
    else { throw "Git required. Install manually: https://git-scm.com" }
}
Write-Host "OK Git: $(git --version)" -ForegroundColor Green

# 2. CHECK GITHUB CLI
Write-Host ""
Write-Host "=== 2/6 CHECKING GITHUB CLI (gh) ===" -ForegroundColor Green

# Refresh PATH from environment
$env:PATH = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

if (-not (Test-Command gh)) {
    Write-Host "GitHub CLI not found, installing..." -ForegroundColor Yellow
    if (Test-Command winget) { Install-Winget "GitHub.cli" "GitHub CLI" }
    elseif (Test-Command scoop) { Install-Scoop "gh" }
    elseif (Test-Command choco) { Install-Choco "gh" }
    else { throw "GitHub CLI required. Install manually: https://cli.github.com" }
    
    # Refresh PATH again after install
    $env:PATH = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
}

# Try to find gh in common locations
$ghPaths = @(
    "C:\Program Files\GitHub CLI\gh.exe",
    "C:\Program Files (x86)\GitHub CLI\gh.exe",
    "$env:LOCALAPPDATA\GitHub CLI\gh.exe",
    "$env:USERPROFILE\scoop\shims\gh.exe",
    "$env:USERPROFILE\.gh\bin\gh.exe"
)

foreach ($p in $ghPaths) {
    if (Test-Path $p) {
        Write-Host "Found gh at: $p" -ForegroundColor Green
        $env:PATH += ";$(Split-Path $p)"
        break
    }
}

Write-Host "OK gh: $(gh --version | Select-Object -First 1)" -ForegroundColor Green

# 3. CHECK RAILWAY CLI
Write-Host ""
Write-Host "=== 3/6 CHECKING RAILWAY CLI ===" -ForegroundColor Green
$useWebDeploy = $false
if (-not (Test-Command railway)) {
    Write-Host "Railway CLI not found, trying to install..." -ForegroundColor Yellow
    
    if (Test-Command npm) {
        Write-Host "Installing Railway CLI via npm..." -ForegroundColor Yellow
        npm i -g @railway/cli
    }
    elseif (Test-Command scoop) { Install-Scoop "railway" }
    elseif (Test-Command choco) { Install-Choco "railway" }
    else { 
        Write-Host "Cannot auto-install Railway CLI (no npm/scoop/choco)." -ForegroundColor Red
        Write-Host "Will use web deploy instead." -ForegroundColor Yellow
        $useWebDeploy = $true
    }
}
if (Test-Command railway -and -not $useWebDeploy) {
    Write-Host "OK railway: $(railway version)" -ForegroundColor Green
    $useWebDeploy = $false
}

# 4. GITHUB AUTH
Write-Host ""
Write-Host "=== 4/6 GITHUB AUTH ===" -ForegroundColor Green
$ghAuth = gh auth status 2>&1
if ($LASTEXITCODE -eq 0 -and $ghAuth -match "Logged in") {
    Write-Host "Already authenticated with GitHub" -ForegroundColor Green
} else {
    Write-Host "Need GitHub auth (browser will open)..." -ForegroundColor Yellow
    gh auth login --web --git-protocol https
    Write-Host "Authenticated with GitHub" -ForegroundColor Green
}

# 5. GITHUB REPO
Write-Host ""
Write-Host "=== 5/6 GITHUB REPO ===" -ForegroundColor Green
Set-Location $ProjectPath

$hasOrigin = git remote get-url origin 2>$null
if (-not $hasOrigin) {
    Write-Host "Creating GitHub repo: $GitHubRepoName" -ForegroundColor Yellow
    gh repo create $GitHubRepoName --public --source=. --remote=origin --push
    Write-Host "Repo created and code pushed" -ForegroundColor Green
} else {
    Write-Host "Pushing changes to existing repo..." -ForegroundColor Yellow
    git add .
    $commitResult = git commit -m "Auto-deploy: $(Get-Date -Format 'yyyy-MM-dd HH:mm')" 2>$null
    if ($LASTEXITCODE -eq 0) {
        git push -u origin main
        Write-Host "Code updated on GitHub" -ForegroundColor Green
    } else {
        Write-Host "No new changes to commit" -ForegroundColor Gray
    }
}

$repoUrl = gh repo view --json url -q .url
Write-Host "Repo: $repoUrl" -ForegroundColor Cyan

# 6. RAILWAY DEPLOY
Write-Host ""
Write-Host "=== 6/6 RAILWAY DEPLOY ===" -ForegroundColor Green

if ($useWebDeploy) {
    Write-Host "Opening Railway in browser for manual deploy..." -ForegroundColor Yellow
    Start-Process "https://railway.app/new/github" -ErrorAction SilentlyContinue
    
    Write-Host ""
    Write-Host "================================================================" -ForegroundColor Cyan
    Write-Host "  MANUAL DEPLOY ON RAILWAY (2 minutes):" -ForegroundColor Cyan
    Write-Host "================================================================" -ForegroundColor Cyan
    Write-Host "  1. Login with GitHub" -ForegroundColor White
    Write-Host "  2. Select repository: $GitHubRepoName" -ForegroundColor White
    Write-Host "  3. Click Deploy Now" -ForegroundColor White
    Write-Host "  4. Go to Variables tab, add 4 variables:" -ForegroundColor White
    Write-Host "     BOT_TOKEN=your_token_from_BotFather" -ForegroundColor Gray
    Write-Host "     ADMIN_IDS=your_Telegram_ID" -ForegroundColor Gray
    Write-Host "     BOT_USERNAME=bot_username_without_@" -ForegroundColor Gray
    Write-Host "     DATABASE_PATH=giveaway_bot.db" -ForegroundColor Gray
    Write-Host "  5. Click Redeploy - Bot is live!" -ForegroundColor Green
    Write-Host "================================================================" -ForegroundColor Cyan
} else {
    # Railway auth
    Write-Host "Checking Railway auth..." -ForegroundColor Yellow
    $railwayWhoami = railway whoami 2>&1
    if ($railwayWhoami -match "not logged in" -or $railwayWhoami -match "Error") {
        Write-Host "Need Railway auth (browser will open)..." -ForegroundColor Yellow
        railway login --browser
    }
    Write-Host "Authenticated with Railway" -ForegroundColor Green

    # Find or create project
    Write-Host "Finding or creating Railway project..." -ForegroundColor Yellow
    $projects = railway project list --json 2>$null | ConvertFrom-Json
    $projectId = $null
    if ($projects) {
        $projectId = $projects | Where-Object { $_.name -eq $RailwayProjectName } | Select-Object -First 1 -ExpandProperty id
    }
    
    if (-not $projectId) {
        Write-Host "Creating new project: $RailwayProjectName" -ForegroundColor Yellow
        $result = railway project create --name $RailwayProjectName --json 2>&1
        $projectId = ($result | ConvertFrom-Json).id
        Write-Host "Project created: $projectId" -ForegroundColor Green
    } else {
        Write-Host "Project found: $projectId" -ForegroundColor Green
    }

    railway link $projectId

    # Deploy
    Write-Host "Starting deploy..." -ForegroundColor Yellow
    railway up --detach
    
    Write-Host "Waiting for deploy to start..." -ForegroundColor Yellow
    Start-Sleep 10
    
    # Get service URL
    $services = railway service list --json 2>$null | ConvertFrom-Json
    if ($services) {
        $service = $services | Select-Object -First 1
        Write-Host "Service: $($service.name)" -ForegroundColor Cyan
    }

    Write-Host ""
    Write-Host "================================================================" -ForegroundColor Cyan
    Write-Host "  ENVIRONMENT VARIABLES (REQUIRED!):" -ForegroundColor Cyan
    Write-Host "================================================================" -ForegroundColor Cyan
    Write-Host "  Go to Railway -> Your Project -> Variables -> New Variable" -ForegroundColor White
    Write-Host "" -ForegroundColor White
    Write-Host "  BOT_TOKEN=your_token_from_BotFather" -ForegroundColor Yellow
    Write-Host "  ADMIN_IDS=your_Telegram_ID" -ForegroundColor Yellow
    Write-Host "  BOT_USERNAME=bot_username_without_@" -ForegroundColor Yellow
    Write-Host "  DATABASE_PATH=giveaway_bot.db" -ForegroundColor Yellow
    Write-Host "" -ForegroundColor White
    Write-Host "  Then click Redeploy!" -ForegroundColor Green
    Write-Host "================================================================" -ForegroundColor Cyan

    # Open Railway
    Write-Host "Opening Railway in browser..." -ForegroundColor Yellow
    Start-Process "https://railway.app/project/$projectId" -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "================================================================" -ForegroundColor Green
Write-Host "  DONE! Bot deployed (or browser opened for setup)" -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Green
Write-Host ""
Write-Host "Checklist after deploy:" -ForegroundColor Cyan
Write-Host "  1. 4 variables added in Railway Variables" -ForegroundColor White
Write-Host "  2. Redeploy clicked" -ForegroundColor White
Write-Host "  3. Logs show: 'Bot started!'" -ForegroundColor White
Write-Host "  4. Bot responds to /start in Telegram" -ForegroundColor White
Write-Host ""
Write-Host "Enjoy Dota! Bot runs 24/7" -ForegroundColor Magenta

Read-Host "Press Enter to exit..."