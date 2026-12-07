$ErrorActionPreference = "Stop"

$RepoUrl = "https://github.com/Pyranpu/brightspace-study-sync.git"
$PluginDir = Join-Path $HOME ".gemini\config\plugins\brightspace-study-sync"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    $ghDesktopGit = Get-ChildItem "$env:LOCALAPPDATA\GitHubDesktop\app-*\resources\app\git\cmd\git.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
    if ($ghDesktopGit) {
        $env:PATH = "$(Split-Path $ghDesktopGit -Parent);$env:PATH"
    } else {
        throw "git is required. Install Git for Windows or GitHub Desktop first."
    }
}

$pyCmd = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } elseif (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "" }
if (-not $pyCmd) {
    throw "Python 3 is required on PATH."
}

New-Item -ItemType Directory -Force -Path (Split-Path $PluginDir -Parent) | Out-Null
if (Test-Path (Join-Path $PluginDir ".git")) {
    Write-Host "Updating existing brightspace-study-sync plugin..."
    git -C $PluginDir pull --ff-only
} elseif (Test-Path $PluginDir) {
    throw "Directory already exists without .git at $PluginDir. Remove or move it first (never use mklink /J junctions)."
} else {
    Write-Host "Cloning brightspace-study-sync into $PluginDir..."
    git clone $RepoUrl $PluginDir
}

if ($pyCmd -ne "python") {
    $mcpPath = Join-Path $PluginDir "mcp_config.json"
    $raw = Get-Content $mcpPath -Raw
    $raw = $raw -replace '"command":\s*"python"', "`"command`": `"$pyCmd`""
    Set-Content -Path $mcpPath -Value $raw -Encoding UTF8
}

Write-Host ""
Write-Host "Installed Brightspace Study Sync v0.2.0 to $PluginDir"
Write-Host "Optional terminal setup: $pyCmd `"$PluginDir\scripts\course_sync.py`" setup"
Write-Host "Or open Antigravity, enable 'Brightspace Study Sync' in Plugins Manager, and paste any Brightspace course URL with /brightspace-sync."
