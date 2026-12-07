$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoUrl = "https://github.com/Pyranpu/brightspace-study-sync.git"
$ZipUrl = "https://github.com/Pyranpu/brightspace-study-sync/archive/refs/heads/main.zip"
$PluginDir = if ($env:BRIGHTSPACE_PLUGIN_DIR) {
    $env:BRIGHTSPACE_PLUGIN_DIR
} else {
    Join-Path $HOME ".gemini\config\plugins\brightspace-study-sync"
}

$pyCmd = ""
foreach ($cand in @("python", "python3", "py")) {
    if (Get-Command $cand -ErrorAction SilentlyContinue) {
        try {
            & $cand -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $pyCmd = $cand
                break
            }
        } catch {
        }
    }
}
if (-not $pyCmd) {
    throw "Python 3.10+ is required on PATH. Install Python 3 from python.org first."
}

$hasGit = $false
if (Get-Command git -ErrorAction SilentlyContinue) {
    $hasGit = $true
} else {
    $ghDesktopGit = Get-ChildItem "$env:LOCALAPPDATA\GitHubDesktop\app-*\resources\app\git\cmd\git.exe" -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
    if ($ghDesktopGit) {
        $env:PATH = "$(Split-Path $ghDesktopGit -Parent);$env:PATH"
        $hasGit = $true
    }
}

$parentDir = Split-Path $PluginDir -Parent
New-Item -ItemType Directory -Force -Path $parentDir | Out-Null

$updatedViaGit = $false
if (Test-Path -LiteralPath $PluginDir) {
    $item = Get-Item -LiteralPath $PluginDir -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        Write-Host "Removing unsupported Windows junction/symlink at $PluginDir..."
        cmd /c rmdir "`"$PluginDir`""
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to remove junction at $PluginDir."
        }
    } elseif ((Test-Path -LiteralPath (Join-Path $PluginDir ".git")) -and $hasGit) {
        Write-Host "Updating existing brightspace-study-sync plugin..."
        git -C $PluginDir checkout -- mcp_config.json 2>$null
        git -C $PluginDir pull --ff-only
        if ($LASTEXITCODE -eq 0) {
            $updatedViaGit = $true
        } else {
            Write-Host "git pull did not fast-forward cleanly; reinstalling fresh copy..."
            Remove-Item -LiteralPath $PluginDir -Recurse -Force
        }
    } elseif (Test-Path -LiteralPath (Join-Path $PluginDir "plugin.json")) {
        Write-Host "Replacing existing non-git plugin copy at $PluginDir..."
        Remove-Item -LiteralPath $PluginDir -Recurse -Force
    } else {
        $backupDir = "$PluginDir.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
        Write-Host "Moving existing non-plugin folder aside to $backupDir..."
        Move-Item -LiteralPath $PluginDir -Destination $backupDir
    }
}

if (-not $updatedViaGit -and -not (Test-Path -LiteralPath $PluginDir)) {
    $cloned = $false
    if ($hasGit) {
        Write-Host "Cloning brightspace-study-sync into $PluginDir..."
        git clone $RepoUrl $PluginDir
        if ($LASTEXITCODE -eq 0) {
            $cloned = $true
        } else {
            Write-Host "git clone failed; falling back to GitHub ZIP archive..."
            if (Test-Path -LiteralPath $PluginDir) {
                Remove-Item -LiteralPath $PluginDir -Recurse -Force
            }
        }
    }
    if (-not $cloned) {
        Write-Host "Downloading brightspace-study-sync archive into $PluginDir..."
        $tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ("bss-" + [Guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Force -Path $tmpRoot | Out-Null
        $zipPath = Join-Path $tmpRoot "main.zip"
        try {
            Invoke-WebRequest -UseBasicParsing -Uri $ZipUrl -OutFile $zipPath
            Expand-Archive -Path $zipPath -DestinationPath $tmpRoot -Force
            $extractedDir = Join-Path $tmpRoot "brightspace-study-sync-main"
            if (-not (Test-Path -LiteralPath $extractedDir)) {
                throw "Expected extracted folder not found in archive."
            }
            Move-Item -LiteralPath $extractedDir -Destination $PluginDir
        } finally {
            Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

if ($pyCmd -ne "python") {
    $mcpPath = Join-Path $PluginDir "mcp_config.json"
    if (Test-Path -LiteralPath $mcpPath) {
        $raw = Get-Content -LiteralPath $mcpPath -Raw -Encoding UTF8
        $raw = $raw -replace '"command":\s*"python"', "`"command`": `"$pyCmd`""
        [IO.File]::WriteAllText($mcpPath, $raw, (New-Object System.Text.UTF8Encoding($false)))
    }
}

$installedVersion = "unknown"
$pluginJsonPath = Join-Path $PluginDir "plugin.json"
if (Test-Path -LiteralPath $pluginJsonPath) {
    $installedVersion = (Get-Content -LiteralPath $pluginJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json).version
}

Write-Host ""
Write-Host "Installed Brightspace Study Sync v$installedVersion to $PluginDir"
Write-Host "Optional terminal setup: $pyCmd `"$PluginDir\scripts\course_sync.py`" setup"
Write-Host "Or open Antigravity, enable 'Brightspace Study Sync' in Plugins Manager, and paste any Brightspace course URL with /brightspace-sync."
