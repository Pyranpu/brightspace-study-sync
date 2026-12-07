param(
    [string]$Target = "",
    [string]$Ref = ""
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

$resolvedRef = if ($Ref) {
    $Ref.Trim()
} elseif ($env:BRIGHTSPACE_INSTALL_REF) {
    $env:BRIGHTSPACE_INSTALL_REF.Trim()
} else {
    "main"
}

$RepoUrl = "https://github.com/Pyranpu/brightspace-study-sync.git"
$ZipUrl = if ($resolvedRef -match '^v\d') {
    "https://github.com/Pyranpu/brightspace-study-sync/archive/refs/tags/$resolvedRef.zip"
} else {
    "https://github.com/Pyranpu/brightspace-study-sync/archive/refs/heads/$resolvedRef.zip"
}
$LocalSourceDir = if ($env:BRIGHTSPACE_LOCAL_SOURCE_DIR) { $env:BRIGHTSPACE_LOCAL_SOURCE_DIR.Trim() } else { "" }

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

function Assert-ValidStagedPlugin([string]$StageDir) {
    $pj = Join-Path $StageDir "plugin.json"
    if (-not (Test-Path -LiteralPath $pj)) {
        throw "Staged source is missing plugin.json ($StageDir)."
    }
    try {
        $parsed = Get-Content -LiteralPath $pj -Raw -Encoding UTF8 | ConvertFrom-Json
        if (-not $parsed.name -or -not $parsed.version) {
            throw "Invalid plugin.json metadata."
        }
    } catch {
        throw "Failed to parse staged plugin.json: $($_.Exception.Message)"
    }
}

function Sync-StagedPluginDir([string]$StageDir, [string]$TargetDir) {
    Assert-ValidStagedPlugin -StageDir $StageDir
    New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

    $skipTop = @(".git", ".brightspace-sync", ".sync_staging", "node_modules", "__pycache__")
    $preserveDirs = @(".git", ".brightspace-sync", ".sync_staging", "node_modules")

    $stagedFiles = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
    Get-ChildItem -LiteralPath $StageDir -Recurse -File -Force | ForEach-Object {
        $rel = $_.FullName.Substring($StageDir.Length).TrimStart('\', '/')
        $firstSeg = ($rel -split '[\\/]', 2)[0]
        if ($firstSeg -in $skipTop -or $rel -match '(^|[\\/])(__pycache__|node_modules)([\\/]|$)' -or $_.Extension -eq ".pyc") {
            return
        }
        [void]$stagedFiles.Add($rel)
        $dst = Join-Path $TargetDir $rel
        $dstParent = Split-Path $dst -Parent
        if (-not (Test-Path -LiteralPath $dstParent)) {
            New-Item -ItemType Directory -Force -Path $dstParent | Out-Null
        }
        try {
            Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
        } catch [System.IO.IOException], [System.UnauthorizedAccessException] {
            throw (
                "File lock or permission error upgrading '$rel' ([WinError 5] / file in use). " +
                "Close or reload Antigravity's 'study_panel' MCP server (or any running python process using this plugin) and retry."
            )
        }
    }

    # Prune stale repo files deleted in newer releases while preserving user/runtime data
    Get-ChildItem -LiteralPath $TargetDir -Recurse -File -Force | ForEach-Object {
        $rel = $_.FullName.Substring($TargetDir.Length).TrimStart('\', '/')
        $firstSeg = ($rel -split '[\\/]', 2)[0]
        if ($firstSeg -in $preserveDirs) {
            return
        }
        if (-not $stagedFiles.Contains($rel)) {
            try {
                Remove-Item -LiteralPath $_.FullName -Force -ErrorAction Stop
            } catch [System.IO.IOException], [System.UnauthorizedAccessException] {
                Write-Warning "Skipped removing busy file '$rel': $($_.Exception.Message)"
            }
        }
    }

    # Remove stale empty command directories from <0.6.0 installs
    $legacyCommands = Join-Path $TargetDir "extensions\claude-code\.claude\commands"
    if (Test-Path -LiteralPath $legacyCommands) {
        Remove-Item -LiteralPath $legacyCommands -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-FromZipArchive([string]$TargetDir, [string]$ArchiveUrl) {
    Write-Host "Downloading brightspace-study-sync ($resolvedRef) archive into $TargetDir..."
    $tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ("bss-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tmpRoot | Out-Null
    $zipPath = Join-Path $tmpRoot "source.zip"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $ArchiveUrl -OutFile $zipPath
        Expand-Archive -Path $zipPath -DestinationPath $tmpRoot -Force
        $extracted = Get-ChildItem -LiteralPath $tmpRoot -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "plugin.json") } | Select-Object -First 1
        if (-not $extracted) {
            throw "Expected plugin.json folder not found in downloaded archive."
        }
        Sync-StagedPluginDir -StageDir $extracted.FullName -TargetDir $TargetDir
    } finally {
        Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-FromLocalDir([string]$SourceDir, [string]$TargetDir) {
    $resolvedSrc = (Resolve-Path -LiteralPath $SourceDir).Path
    Write-Host "Installing brightspace-study-sync from local source $resolvedSrc -> $TargetDir..."
    $tmpRoot = Join-Path ([IO.Path]::GetTempPath()) ("bss-stage-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tmpRoot | Out-Null
    try {
        Assert-ValidStagedPlugin -StageDir $resolvedSrc
        Get-ChildItem -LiteralPath $resolvedSrc -Force | Where-Object { $_.Name -notin @(".git", "node_modules") } | ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $tmpRoot $_.Name) -Recurse -Force
        }
        Sync-StagedPluginDir -StageDir $tmpRoot -TargetDir $TargetDir
    } finally {
        Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-RepoToDir([string]$TargetDir) {
    $parentDir = Split-Path $TargetDir -Parent
    New-Item -ItemType Directory -Force -Path $parentDir | Out-Null

    if ($LocalSourceDir) {
        if (-not (Test-Path -LiteralPath $LocalSourceDir -PathType Container)) {
            throw "BRIGHTSPACE_LOCAL_SOURCE_DIR does not exist: $LocalSourceDir"
        }
        if (Test-Path -LiteralPath $TargetDir) {
            $item = Get-Item -LiteralPath $TargetDir -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                cmd /c rmdir "`"$TargetDir`""
            }
        }
        Install-FromLocalDir -SourceDir $LocalSourceDir -TargetDir $TargetDir
        return
    }

    $done = $false
    if (Test-Path -LiteralPath $TargetDir) {
        $item = Get-Item -LiteralPath $TargetDir -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            Write-Host "Removing unsupported Windows junction/symlink at $TargetDir..."
            cmd /c rmdir "`"$TargetDir`""
            if ($LASTEXITCODE -ne 0) {
                throw "Failed to remove junction at $TargetDir."
            }
        } elseif ((Test-Path -LiteralPath (Join-Path $TargetDir ".git")) -and $hasGit -and $resolvedRef -eq "main") {
            Write-Host "Updating existing brightspace-study-sync installation at $TargetDir..."
            [void](Invoke-GitSafe -C $TargetDir checkout -- mcp_config.json)
            if (Invoke-GitSafe -C $TargetDir pull --ff-only) {
                $done = $true
            } else {
                Write-Host "git pull did not succeed cleanly; trying lock-safe staged ZIP upgrade..."
                Install-FromZipArchive -TargetDir $TargetDir -ArchiveUrl $ZipUrl
                $done = $true
            }
        } elseif ((Test-Path -LiteralPath (Join-Path $TargetDir "plugin.json")) -or ((Get-ChildItem -LiteralPath $TargetDir -Force | Measure-Object).Count -eq 0)) {
            Write-Host "Upgrading existing directory cleanly at $TargetDir..."
            Install-FromZipArchive -TargetDir $TargetDir -ArchiveUrl $ZipUrl
            $done = $true
        } else {
            $backupDir = "$TargetDir.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
            Write-Host "Moving existing non-plugin files aside to $backupDir..."
            Move-Item -LiteralPath $TargetDir -Destination $backupDir
        }
    }

    if (-not $done) {
        $cloned = $false
        if ($hasGit -and $resolvedRef -eq "main") {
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

    # Copy unified root skills + Claude-native skills + agents
    $skillsDst = Join-Path $claudeUserDir "skills"
    New-Item -ItemType Directory -Force -Path $skillsDst | Out-Null
    foreach ($skillBase in @(
        (Join-Path $ClaudePluginDir "skills"),
        (Join-Path $ClaudePluginDir "extensions\claude-code\skills")
    )) {
        if (Test-Path -LiteralPath $skillBase) {
            Get-ChildItem -LiteralPath $skillBase -Directory | ForEach-Object {
                $targetSkill = Join-Path $skillsDst $_.Name
                New-Item -ItemType Directory -Force -Path $targetSkill | Out-Null
                Copy-Item -Path (Join-Path $_.FullName "*") -Destination $targetSkill -Recurse -Force
                $skillMd = Join-Path $targetSkill "SKILL.md"
                if (Test-Path -LiteralPath $skillMd) {
                    $txt = [IO.File]::ReadAllText($skillMd, [System.Text.Encoding]::UTF8)
                    $txt = $txt.Replace('${CLAUDE_PLUGIN_ROOT}', $claudeRootPosix)
                    if ($pyCmd -ne "python") {
                        $txt = $txt.Replace('python "', "$pyCmd `"")
                    }
                    [IO.File]::WriteAllText($skillMd, $txt, $utf8NoBom)
                }
            }
        }
    }

    $agentsSrc = Join-Path $ClaudePluginDir "extensions\claude-code\.claude\agents"
    if (Test-Path -LiteralPath $agentsSrc) {
        $agentsDst = Join-Path $claudeUserDir "agents"
        New-Item -ItemType Directory -Force -Path $agentsDst | Out-Null
        Get-ChildItem -LiteralPath $agentsSrc -Filter "*.md" | ForEach-Object {
            $content = [IO.File]::ReadAllText($_.FullName, [System.Text.Encoding]::UTF8)
            $content = $content.Replace('${CLAUDE_PLUGIN_ROOT}', $claudeRootPosix)
            if ($pyCmd -ne "python") {
                $content = $content.Replace('python "', "$pyCmd `"")
            }
            [IO.File]::WriteAllText((Join-Path $agentsDst $_.Name), $content, $utf8NoBom)
        }
    }

    if ((Get-Command claude -ErrorAction SilentlyContinue) -and (-not $env:BRIGHTSPACE_SKIP_CLAUDE_CLI)) {
        Write-Host "Claude CLI detected; validating plugin manifest..."
        try {
            & claude plugin validate $ClaudePluginDir --strict --json *> $null
        } catch {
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
    Write-Host "Installed global Claude Code skills & agents into $(Join-Path $HOME '.claude')"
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
    Write-Host "  1. Recommended native marketplace install inside Claude Code:"
    Write-Host "     /plugin marketplace add Pyranpu/brightspace-study-sync"
    Write-Host "     /plugin install brightspace-study-sync@brightspace-study-sync"
    Write-Host "  2. Or start 'claude' in $StarterDir and run /course-init to create a <COURSE_CODE> workspace."
}
