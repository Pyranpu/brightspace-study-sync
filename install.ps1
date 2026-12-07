param(
    [string]$Target = ""
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$resolvedTarget = if ($Target) {
    $Target
} elseif ($env:BRIGHTSPACE_INSTALL_TARGET) {
    $env:BRIGHTSPACE_INSTALL_TARGET
} else {
    "antigravity"
}
$resolvedTarget = $resolvedTarget.Trim().ToLowerInvariant()
if ($resolvedTarget -notin @("antigravity", "claude", "both")) {
    throw "Invalid install target '$resolvedTarget'. Expected 'antigravity', 'claude', or 'both'."
}

$RepoUrl = "https://github.com/Pyranpu/brightspace-study-sync.git"
$ZipUrl = "https://github.com/Pyranpu/brightspace-study-sync/archive/refs/heads/main.zip"
$PluginDir = if ($env:BRIGHTSPACE_PLUGIN_DIR) {
    $env:BRIGHTSPACE_PLUGIN_DIR
} else {
    Join-Path $HOME ".gemini\config\plugins\brightspace-study-sync"
}
$ClaudePluginDir = if ($env:BRIGHTSPACE_CLAUDE_PLUGIN_DIR) {
    $env:BRIGHTSPACE_CLAUDE_PLUGIN_DIR
} else {
    Join-Path $HOME ".claude\brightspace-study-sync"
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

function Install-RepoToDir([string]$TargetDir) {
    $parentDir = Split-Path $TargetDir -Parent
    New-Item -ItemType Directory -Force -Path $parentDir | Out-Null

    $done = $false
    if (Test-Path -LiteralPath $TargetDir) {
        $item = Get-Item -LiteralPath $TargetDir -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            Write-Host "Removing unsupported Windows junction/symlink at $TargetDir..."
            cmd /c rmdir "`"$TargetDir`""
            if ($LASTEXITCODE -ne 0) {
                throw "Failed to remove junction at $TargetDir."
            }
        } elseif ((Test-Path -LiteralPath (Join-Path $TargetDir ".git")) -and $hasGit) {
            Write-Host "Updating existing brightspace-study-sync installation at $TargetDir..."
            [void](Invoke-GitSafe -C $TargetDir checkout -- mcp_config.json)
            if (Invoke-GitSafe -C $TargetDir pull --ff-only) {
                $done = $true
            } else {
                Write-Host "git pull did not succeed cleanly; trying ZIP archive sync in place..."
                Install-FromZipArchive -TargetDir $TargetDir -ArchiveUrl $ZipUrl
                $done = $true
            }
        } elseif ((Test-Path -LiteralPath (Join-Path $TargetDir "plugin.json")) -or ((Get-ChildItem -LiteralPath $TargetDir -Force | Measure-Object).Count -eq 0)) {
            Write-Host "Upgrading existing directory in place at $TargetDir..."
            if ($hasGit -and (Invoke-GitSafe -C $TargetDir init)) {
                $hasOrigin = Invoke-GitSafe -C $TargetDir remote get-url origin
                if ($hasOrigin) {
                    [void](Invoke-GitSafe -C $TargetDir remote set-url origin $RepoUrl)
                } else {
                    [void](Invoke-GitSafe -C $TargetDir remote add origin $RepoUrl)
                }
                if ((Invoke-GitSafe -C $TargetDir fetch --depth 1 origin main) -and (Invoke-GitSafe -C $TargetDir checkout -B main origin/main --force)) {
                    $done = $true
                }
            }
            if (-not $done) {
                if (Test-Path -LiteralPath (Join-Path $TargetDir ".git")) {
                    Remove-Item -LiteralPath (Join-Path $TargetDir ".git") -Recurse -Force -ErrorAction SilentlyContinue
                }
                Install-FromZipArchive -TargetDir $TargetDir -ArchiveUrl $ZipUrl
                $done = $true
            }
        } else {
            $backupDir = "$TargetDir.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
            Write-Host "Moving existing non-plugin files aside to $backupDir..."
            try {
                Move-Item -LiteralPath $TargetDir -Destination $backupDir
            } catch {
                New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
                Get-ChildItem -LiteralPath $TargetDir -Force | Move-Item -Destination $backupDir -Force
                Install-FromZipArchive -TargetDir $TargetDir -ArchiveUrl $ZipUrl
                $done = $true
            }
        }
    }

    if (-not $done) {
        $cloned = $false
        if ($hasGit) {
            Write-Host "Cloning brightspace-study-sync into $TargetDir..."
            $cloned = Invoke-GitSafe clone $RepoUrl $TargetDir
            if (-not $cloned) {
                Write-Host "git clone failed; falling back to GitHub ZIP archive..."
            }
        }
        if (-not $cloned) {
            Install-FromZipArchive -TargetDir $TargetDir -ArchiveUrl $ZipUrl
        }
    }
}

$installedVersion = "unknown"

if ($resolvedTarget -in @("antigravity", "both")) {
    Install-RepoToDir -TargetDir $PluginDir
    if ($pyCmd -ne "python") {
        $mcpPath = Join-Path $PluginDir "mcp_config.json"
        if (Test-Path -LiteralPath $mcpPath) {
            $raw = Get-Content -LiteralPath $mcpPath -Raw -Encoding UTF8
            $raw = $raw -replace '"command":\s*"python"', "`"command`": `"$pyCmd`""
            [IO.File]::WriteAllText($mcpPath, $raw, (New-Object System.Text.UTF8Encoding($false)))
        }
    }
    $pluginJsonPath = Join-Path $PluginDir "plugin.json"
    if (Test-Path -LiteralPath $pluginJsonPath) {
        $installedVersion = (Get-Content -LiteralPath $pluginJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json).version
    }
}

if ($resolvedTarget -in @("claude", "both")) {
    Install-RepoToDir -TargetDir $ClaudePluginDir
    $claudeRootPosix = ($ClaudePluginDir -replace '\\', '/').TrimEnd('/')
    $claudeUserDir = Join-Path $HOME ".claude"
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    foreach ($subdir in @("commands", "agents")) {
        $srcDir = Join-Path $ClaudePluginDir "extensions\claude-code\.claude\$subdir"
        if (Test-Path -LiteralPath $srcDir) {
            $dstDir = Join-Path $claudeUserDir $subdir
            New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
            Get-ChildItem -LiteralPath $srcDir -Filter "*.md" | ForEach-Object {
                $content = [IO.File]::ReadAllText($_.FullName, [System.Text.Encoding]::UTF8)
                $content = $content.Replace('${CLAUDE_PLUGIN_ROOT}', $claudeRootPosix)
                if ($pyCmd -ne "python") {
                    $content = $content.Replace('python "', "$pyCmd `"")
                }
                [IO.File]::WriteAllText((Join-Path $dstDir $_.Name), $content, $utf8NoBom)
            }
        }
    }
    if ($installedVersion -eq "unknown") {
        $claudePluginJson = Join-Path $ClaudePluginDir "plugin.json"
        if (Test-Path -LiteralPath $claudePluginJson) {
            $installedVersion = (Get-Content -LiteralPath $claudePluginJson -Raw -Encoding UTF8 | ConvertFrom-Json).version
        }
    }
}

$StarterDir = Join-Path $HOME "Documents\Brightspace-Courses"
New-Item -ItemType Directory -Force -Path $StarterDir | Out-Null

Write-Host ""
if ($resolvedTarget -in @("antigravity", "both")) {
    Write-Host "Installed Brightspace Study Sync v$installedVersion (Antigravity) to $PluginDir"
}
if ($resolvedTarget -in @("claude", "both")) {
    Write-Host "Installed Brightspace Study Sync v$installedVersion (Claude Code) to $ClaudePluginDir"
    Write-Host "Installed global Claude Code commands & agents into $(Join-Path $HOME '.claude')"
}
Write-Host "Starter workspace ready at: $StarterDir"
Write-Host ""
if ($resolvedTarget -in @("antigravity", "both")) {
    Write-Host "Next steps in Antigravity:"
    Write-Host "  1. Open $StarterDir as your initial project folder in Antigravity (File -> Open Folder)."
    Write-Host "  2. Enable 'Brightspace Study Sync' in Antigravity's Plugins Manager."
    Write-Host "  3. Open a new chat and run /setup to connect NotebookLM, set your root Google Drive study folder, and link per-course projects."
}
if ($resolvedTarget -in @("claude", "both")) {
    Write-Host "Next steps in Claude Code:"
    Write-Host "  1. Run 'claude' in $StarterDir (or any folder) and run /course-init to create a <COURSE_CODE> workspace."
    Write-Host "  2. cd into $StarterDir\<COURSE_CODE>, place downloaded Brightspace files + toc.json in .sync_staging\, and run /course-ingest."
    Write-Host "  3. Or load directly via Claude Code's native plugin manager: /plugin marketplace add Pyranpu/brightspace-study-sync"
}
$global:LASTEXITCODE = 0
