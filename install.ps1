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
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            & $cand -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" *> $null
            if ($LASTEXITCODE -eq 0) {
                $pyCmd = $cand
                $ErrorActionPreference = $prevEap
                break
            }
        } catch {
        }
        $ErrorActionPreference = $prevEap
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

function Invoke-GitSafe {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$GitArgs)
    $prevPrompt = $env:GIT_TERMINAL_PROMPT
    $env:GIT_TERMINAL_PROMPT = "0"
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = "git"
        $psi.Arguments = ($GitArgs | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
        $psi.UseShellExecute = $false
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.CreateNoWindow = $true
        $proc = [System.Diagnostics.Process]::Start($psi)
        $proc.BeginOutputReadLine()
        $proc.BeginErrorReadLine()
        $proc.WaitForExit()
        $global:LASTEXITCODE = 0
        return ($proc.ExitCode -eq 0)
    } catch {
        $global:LASTEXITCODE = 0
        return $false
    } finally {
        $env:GIT_TERMINAL_PROMPT = $prevPrompt
    }
}

function Install-FromZipArchive([string]$TargetDir, [string]$ArchiveUrl) {
    Write-Host "Downloading brightspace-study-sync archive into $TargetDir..."
    $tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ("bss-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tmpRoot | Out-Null
    $zipPath = Join-Path $tmpRoot "main.zip"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $ArchiveUrl -OutFile $zipPath
        Expand-Archive -Path $zipPath -DestinationPath $tmpRoot -Force
        $extractedDir = Join-Path $tmpRoot "brightspace-study-sync-main"
        if (-not (Test-Path -LiteralPath $extractedDir)) {
            throw "Expected extracted folder not found in archive."
        }
        if (Test-Path -LiteralPath $TargetDir) {
            Copy-Item -Path (Join-Path $extractedDir "*") -Destination $TargetDir -Recurse -Force
        } else {
            Move-Item -LiteralPath $extractedDir -Destination $TargetDir
        }
    } finally {
        Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$parentDir = Split-Path $PluginDir -Parent
New-Item -ItemType Directory -Force -Path $parentDir | Out-Null

$done = $false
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
        [void](Invoke-GitSafe -C $PluginDir checkout -- mcp_config.json)
        if (Invoke-GitSafe -C $PluginDir pull --ff-only) {
            $done = $true
        } else {
            Write-Host "git pull did not succeed cleanly; trying ZIP archive sync in place..."
            Install-FromZipArchive -TargetDir $PluginDir -ArchiveUrl $ZipUrl
            $done = $true
        }
    } elseif ((Test-Path -LiteralPath (Join-Path $PluginDir "plugin.json")) -or ((Get-ChildItem -LiteralPath $PluginDir -Force | Measure-Object).Count -eq 0)) {
        Write-Host "Upgrading existing plugin directory in place at $PluginDir..."
        if ($hasGit -and (Invoke-GitSafe -C $PluginDir init)) {
            $hasOrigin = Invoke-GitSafe -C $PluginDir remote get-url origin
            if ($hasOrigin) {
                [void](Invoke-GitSafe -C $PluginDir remote set-url origin $RepoUrl)
            } else {
                [void](Invoke-GitSafe -C $PluginDir remote add origin $RepoUrl)
            }
            if ((Invoke-GitSafe -C $PluginDir fetch --depth 1 origin main) -and (Invoke-GitSafe -C $PluginDir checkout -B main origin/main --force)) {
                $done = $true
            }
        }
        if (-not $done) {
            if (Test-Path -LiteralPath (Join-Path $PluginDir ".git")) {
                Remove-Item -LiteralPath (Join-Path $PluginDir ".git") -Recurse -Force -ErrorAction SilentlyContinue
            }
            Install-FromZipArchive -TargetDir $PluginDir -ArchiveUrl $ZipUrl
            $done = $true
        }
    } else {
        $backupDir = "$PluginDir.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
        Write-Host "Moving existing non-plugin files aside to $backupDir..."
        try {
            Move-Item -LiteralPath $PluginDir -Destination $backupDir
        } catch {
            New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
            Get-ChildItem -LiteralPath $PluginDir -Force | Move-Item -Destination $backupDir -Force
            Install-FromZipArchive -TargetDir $PluginDir -ArchiveUrl $ZipUrl
            $done = $true
        }
    }
}

if (-not $done) {
    $cloned = $false
    if ($hasGit) {
        Write-Host "Cloning brightspace-study-sync into $PluginDir..."
        $cloned = Invoke-GitSafe clone $RepoUrl $PluginDir
        if (-not $cloned) {
            Write-Host "git clone failed; falling back to GitHub ZIP archive..."
        }
    }
    if (-not $cloned) {
        Install-FromZipArchive -TargetDir $PluginDir -ArchiveUrl $ZipUrl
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

$StarterDir = Join-Path $HOME "Documents\Brightspace-Courses"
New-Item -ItemType Directory -Force -Path $StarterDir | Out-Null

Write-Host ""
Write-Host "Installed Brightspace Study Sync v$installedVersion to $PluginDir"
Write-Host "Starter workspace ready at: $StarterDir"
Write-Host ""
Write-Host "Next steps in Antigravity:"
Write-Host "  1. Open $StarterDir as your initial project folder in Antigravity (File -> Open Folder)."
Write-Host "  2. Enable 'Brightspace Study Sync' in Antigravity's Plugins Manager."
Write-Host "  3. Open a new chat and run /setup to connect NotebookLM, set your root Google Drive study folder, and link per-course projects."
$global:LASTEXITCODE = 0
