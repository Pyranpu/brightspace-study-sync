param(
    [string]$Target = "",
    [string]$Ref = "",
    [string]$CoursesRoot = "",
    [string]$InstallDir = "",
    [switch]$InstallAutostart,
    [switch]$Open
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
if ($resolvedTarget -notin @("antigravity", "claude", "both", "standalone")) {
    throw "Invalid install target '$resolvedTarget'. Expected 'antigravity', 'claude', 'both', or 'standalone'."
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
$StandaloneDir = if ($InstallDir -and $InstallDir.Trim()) {
    $InstallDir.Trim()
} elseif ($env:BRIGHTSPACE_STANDALONE_DIR) {
    $env:BRIGHTSPACE_STANDALONE_DIR.Trim()
} else {
    Join-Path $HOME ".brightspace-study-sync"
}

function Resolve-WorkingPython {
    $candidates = New-Object System.Collections.Generic.List[string]
    $seen = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)

    $addCandidate = {
        param([string]$PathValue)
        if ([string]::IsNullOrWhiteSpace($PathValue)) { return }
        $trimmed = $PathValue.Trim()
        if ($trimmed -match '(?i)[\\/]WindowsApps[\\/]') { return }
        if ($seen.Add($trimmed)) {
            [void]$candidates.Add($trimmed)
        }
    }

    if ($env:BSS_PYTHON -and $env:BSS_PYTHON.Trim()) {
        & $addCandidate $env:BSS_PYTHON
    }

    if (Get-Command uv -ErrorAction SilentlyContinue) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $uvPyOut = & uv python find ">=3.10" 2>$null
            if ($LASTEXITCODE -eq 0 -and $uvPyOut) {
                & $addCandidate ($uvPyOut | Select-Object -First 1)
            }
        } catch {
        }
        $ErrorActionPreference = $prevEap
    }

    if (Get-Command py -ErrorAction SilentlyContinue) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $pyLauncherOut = & py -3 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $pyLauncherOut) {
                & $addCandidate ($pyLauncherOut | Select-Object -First 1)
            }
        } catch {
        }
        $ErrorActionPreference = $prevEap
    }

    foreach ($cmdName in @("python", "python3")) {
        Get-Command $cmdName -All -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue |
            ForEach-Object { & $addCandidate $_ }
    }

    if ($env:LOCALAPPDATA) {
        & $addCandidate (Join-Path $env:LOCALAPPDATA "Python\bin\python.exe")
        Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe" -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending |
            ForEach-Object { & $addCandidate $_.FullName }
    }

    foreach ($cand in $candidates) {
        if (-not (Test-Path -LiteralPath $cand -PathType Leaf)) { continue }
        $candItem = Get-Item -LiteralPath $cand -ErrorAction SilentlyContinue
        if (-not $candItem -or $candItem.Length -le 0) { continue }
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $verOut = & $cand -c "import sys; assert sys.version_info >= (3, 10); print('.'.join(map(str, sys.version_info[:3])))" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $verStr = if ($verOut) { ($verOut | Select-Object -First 1).ToString().Trim() } else { "3.10+" }
                $ErrorActionPreference = $prevEap
                return @{
                    Exe     = $cand
                    Posix   = ($cand -replace '\\', '/')
                    Version = $verStr
                }
            }
        } catch {
        }
        $ErrorActionPreference = $prevEap
    }
    return $null
}

$pyInfo = Resolve-WorkingPython
if (-not $pyInfo) {
    Write-Host ""
    Write-Host "[!] Python 3.10+ was not found (WindowsApps stubs are skipped)." -ForegroundColor Red
    Write-Host "    Quick fix in PowerShell:" -ForegroundColor Yellow
    Write-Host "      winget install Python.Python.3.12" -ForegroundColor Cyan
    Write-Host "    Or download from https://www.python.org/downloads/ and re-run." -ForegroundColor Gray
    throw "Python 3.10+ is required. Install it via 'winget install Python.Python.3.12' and retry."
}
$pyCmd = $pyInfo.Posix
$pyVersion = $pyInfo.Version

$hasWindowsAppsStub = $false
$firstPyCmd = Get-Command python -ErrorAction SilentlyContinue
if ($firstPyCmd -and $firstPyCmd.Source) {
    if ($firstPyCmd.Source -match '(?i)[\\/]WindowsApps[\\/]') {
        $hasWindowsAppsStub = $true
    } else {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            & $firstPyCmd.Source -c "import sys; assert sys.version_info >= (3, 10)" 2>$null | Out-Null
            if ($LASTEXITCODE -ne 0) {
                $hasWindowsAppsStub = $true
            }
        } catch {
            $hasWindowsAppsStub = $true
        }
        $ErrorActionPreference = $prevEap
    }
}

function Ensure-PythonDocx([string]$PythonExe) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $PythonExe -c "import docx" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            return $true
        }
        Write-Host "Installing python-docx for Markdown-to-DOCX compilation..." -ForegroundColor Cyan
        & $PythonExe -m pip install --quiet python-docx 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            & $PythonExe -c "import docx" 2>$null | Out-Null
            return ($LASTEXITCODE -eq 0)
        }
        return $false
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $prevEap
    }
}
$hasPythonDocx = Ensure-PythonDocx -PythonExe $pyInfo.Exe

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
            foreach ($cfgRel in @("mcp_config.json", ".mcp.json", "hooks/hooks.json")) {
                if (Test-Path -LiteralPath (Join-Path $TargetDir $cfgRel)) {
                    [void](Invoke-GitSafe -C $TargetDir checkout -- $cfgRel)
                }
            }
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
    $mcpPath = Join-Path $PluginDir "mcp_config.json"
    if (Test-Path -LiteralPath $mcpPath) {
        $raw = Get-Content -LiteralPath $mcpPath -Raw -Encoding UTF8
        $raw = $raw -replace '"command":\s*"python"', "`"command`": `"$pyCmd`""
        [IO.File]::WriteAllText($mcpPath, $raw, (New-Object System.Text.UTF8Encoding($false)))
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
    $quotedPy = if ($pyCmd -match '\s') { "`"$pyCmd`"" } else { $pyCmd }

    foreach ($claudeMcpRel in @(".mcp.json", "mcp_config.json")) {
        $claudeMcpPath = Join-Path $ClaudePluginDir $claudeMcpRel
        if (Test-Path -LiteralPath $claudeMcpPath) {
            $raw = Get-Content -LiteralPath $claudeMcpPath -Raw -Encoding UTF8
            $raw = $raw -replace '"command":\s*"python"', "`"command`": `"$pyCmd`""
            [IO.File]::WriteAllText($claudeMcpPath, $raw, $utf8NoBom)
        }
    }
    $claudeHooksPath = Join-Path $ClaudePluginDir "hooks\hooks.json"
    if (($pyCmd -ne "python") -and (Test-Path -LiteralPath $claudeHooksPath)) {
        $jsonHookPy = if ($pyCmd -match '\s') { '\"' + $pyCmd + '\"' } else { $pyCmd }
        $rawHooks = Get-Content -LiteralPath $claudeHooksPath -Raw -Encoding UTF8
        $rawHooks = $rawHooks.Replace('"command": "python -X utf8', "`"command`": `"$jsonHookPy -X utf8")
        [IO.File]::WriteAllText($claudeHooksPath, $rawHooks, $utf8NoBom)
    }

    # Copy unified root skills + Claude-native skills + agents
    $skillsDst = Join-Path $claudeUserDir "skills"
    New-Item -ItemType Directory -Force -Path $skillsDst | Out-Null
    $skillBases = New-Object System.Collections.Generic.List[string]
    $skillBases.Add((Join-Path $ClaudePluginDir "skills"))
    $extRootDir = Join-Path $ClaudePluginDir "extensions"
    if (Test-Path -LiteralPath $extRootDir) {
        Get-ChildItem -LiteralPath $extRootDir -Directory | Where-Object { -not $_.Name.StartsWith("_") } | ForEach-Object {
            $extManifest = Join-Path $_.FullName "extension.json"
            $extSkills = Join-Path $_.FullName "skills"
            if (Test-Path -LiteralPath $extSkills) {
                $includeExt = $true
                if (Test-Path -LiteralPath $extManifest) {
                    try {
                        $m = Get-Content -LiteralPath $extManifest -Raw -Encoding UTF8 | ConvertFrom-Json
                        if ($null -ne $m.default_enabled -and $m.default_enabled -eq $false) { $includeExt = $false }
                    } catch {}
                }
                if ($includeExt) { $skillBases.Add($extSkills) }
            }
        }
    }
    foreach ($skillBase in $skillBases) {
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
                        $txt = $txt.Replace('python "', "$quotedPy `"")
                    }
                    [IO.File]::WriteAllText($skillMd, $txt, $utf8NoBom)
                }
            }
        }
    }

    $agentsSrc = Join-Path $ClaudePluginDir "agents"
    if (Test-Path -LiteralPath $agentsSrc) {
        $agentsDst = Join-Path $claudeUserDir "agents"
        New-Item -ItemType Directory -Force -Path $agentsDst | Out-Null
        Get-ChildItem -LiteralPath $agentsSrc -Filter "*.md" | ForEach-Object {
            $content = [IO.File]::ReadAllText($_.FullName, [System.Text.Encoding]::UTF8)
            $content = $content.Replace('${CLAUDE_PLUGIN_ROOT}', $claudeRootPosix)
            if ($pyCmd -ne "python") {
                $content = $content.Replace('python "', "$quotedPy `"")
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

if ($resolvedTarget -eq "standalone") {
    Install-RepoToDir -TargetDir $StandaloneDir
    $standalonePluginJson = Join-Path $StandaloneDir "plugin.json"
    if (Test-Path -LiteralPath $standalonePluginJson) {
        $installedVersion = (Get-Content -LiteralPath $standalonePluginJson -Raw -Encoding UTF8 | ConvertFrom-Json).version
    }
}

$hasCustomCoursesRoot = $false
$StarterDir = if ($CoursesRoot -and $CoursesRoot.Trim()) {
    $hasCustomCoursesRoot = $true
    $CoursesRoot.Trim()
} elseif ($env:BRIGHTSPACE_COURSES_ROOT -and $env:BRIGHTSPACE_COURSES_ROOT.Trim()) {
    $hasCustomCoursesRoot = $true
    $env:BRIGHTSPACE_COURSES_ROOT.Trim()
} else {
    $profileJson = Join-Path $HOME ".brightspace-study-sync\profile.json"
    $fromProfile = ""
    if (Test-Path -LiteralPath $profileJson) {
        try {
            $fromProfile = [string]((Get-Content -LiteralPath $profileJson -Raw -Encoding UTF8 | ConvertFrom-Json).courses_root)
        } catch {
            $fromProfile = ""
        }
    }
    if ($fromProfile -and $fromProfile.Trim()) {
        $hasCustomCoursesRoot = $true
        $fromProfile.Trim()
    } else {
        Join-Path $HOME "Downloads"
    }
}
if ($hasCustomCoursesRoot) {
    New-Item -ItemType Directory -Force -Path $StarterDir | Out-Null
}

$skillSearchDir = if ($resolvedTarget -in @("antigravity", "both")) {
    Join-Path $PluginDir "skills"
} elseif ($resolvedTarget -eq "standalone") {
    Join-Path $StandaloneDir "skills"
} else {
    Join-Path $ClaudePluginDir "skills"
}
$skillCount = if (Test-Path -LiteralPath $skillSearchDir) {
    (Get-ChildItem -LiteralPath $skillSearchDir -Directory | Measure-Object).Count
} else {
    0
}

Write-Host ""
Write-Host "      .--------.     " -ForegroundColor Cyan -NoNewline
Write-Host "BRIGHTSPACE STUDY SYNC " -ForegroundColor Yellow -NoNewline
Write-Host "v$installedVersion" -ForegroundColor Magenta
Write-Host "     / .------. \    " -ForegroundColor Cyan -NoNewline
Write-Host "Books synced. Deadlines tamed." -ForegroundColor White
Write-Host "    / /  (oo)  \ \   " -ForegroundColor Cyan -NoNewline
Write-Host "------------------------------------" -ForegroundColor DarkGray
Write-Host "    | |  (__)  | |   " -ForegroundColor Cyan -NoNewline
Write-Host "[OK] " -ForegroundColor Green -NoNewline
if ($hasPythonDocx) {
    Write-Host "Python $pyVersion + python-docx ready" -ForegroundColor White
} else {
    Write-Host "Python $pyVersion verified" -ForegroundColor White
}
Write-Host "    | | /====\ | |   " -ForegroundColor Cyan -NoNewline
Write-Host "[OK] " -ForegroundColor Green -NoNewline
Write-Host "Study Panel MCP ready" -ForegroundColor White
Write-Host "    \_\/______\/_/   " -ForegroundColor Cyan -NoNewline
Write-Host "[OK] " -ForegroundColor Green -NoNewline
Write-Host "$skillCount skills installed" -ForegroundColor White
Write-Host "       |______|      " -ForegroundColor Cyan -NoNewline
Write-Host "[OK] " -ForegroundColor Green -NoNewline
Write-Host "Starter workspace ready" -ForegroundColor White
Write-Host ""
if ($hasWindowsAppsStub) {
    $pyBinDir = Split-Path -Parent $pyInfo.Exe
    Write-Host "[!] Bare 'python' on PATH resolves to a WindowsApps stub or invalid Python." -ForegroundColor Yellow
    Write-Host "    Place '$pyBinDir' above '%LOCALAPPDATA%\Microsoft\WindowsApps' on your User PATH," -ForegroundColor Gray
    Write-Host "    or disable python.exe / python3.exe under Settings > Apps > App execution aliases." -ForegroundColor Gray
    Write-Host "    Local launchers and MCP/hook configs written by install.ps1 pin '$pyCmd'." -ForegroundColor Gray
    Write-Host ""
}
if (-not $hasPythonDocx) {
    Write-Host "[!] Optional DOCX compiler dependency 'python-docx' could not be installed automatically." -ForegroundColor Yellow
    Write-Host "    To enable Markdown-to-DOCX compilation, run: `"$($pyInfo.Exe)`" -m pip install python-docx" -ForegroundColor Gray
    Write-Host ""
}
if ($resolvedTarget -in @("antigravity", "both")) {
    $hasAntigravity = (
        (Test-Path -LiteralPath (Join-Path $HOME ".gemini\antigravity")) -or
        (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA "Programs\Antigravity")) -or
        (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA "Programs\Antigravity IDE")) -or
        (Get-Command agy -ErrorAction SilentlyContinue)
    )
    if (-not $hasAntigravity) {
        Write-Host "[!] Google Antigravity App was not detected on this PC yet." -ForegroundColor Yellow
        Write-Host "    Download free Antigravity App: https://antigravity.google/download/" -ForegroundColor Cyan
        Write-Host "    Sign in with Continue with Google (personal Gmail recommended)." -ForegroundColor Gray
        Write-Host ""
    }
    Write-Host "Next in Antigravity:" -ForegroundColor Yellow
    Write-Host "  1. Reload (or open) Antigravity App" -ForegroundColor White
    Write-Host "  2. Open Customizations / Plugins (Installed) and enable 'Brightspace Study Sync'" -ForegroundColor White
    Write-Host "  3. Start a new chat right away (no project folder needed) and paste /setup as the first line" -ForegroundColor White
}
if ($resolvedTarget -in @("claude", "both")) {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $claudeLauncherPath = Join-Path $ClaudePluginDir "start-study-panel.ps1"
    $claudeServerScript = Join-Path $ClaudePluginDir "scripts\study_panel_mcp.py"
    $claudeLauncherBody = @(
        "param([switch]`$Open)"
        "`$argsList = @(`"$claudeServerScript`", `"--serve`", `"--courses-root`", `"$StarterDir`")"
        "if (`$Open) { `$argsList += `"--open`" }"
        "& `"$pyCmd`" @argsList"
    ) -join "`r`n"
    [IO.File]::WriteAllText($claudeLauncherPath, $claudeLauncherBody + "`r`n", $utf8NoBom)
    $chromeExtPath = Join-Path $ClaudePluginDir "extensions\chrome-brightspace-bridge\chrome-extension"
    Write-Host "3-Step Liftoff (Claude Code & Claude Desktop):" -ForegroundColor Yellow
    Write-Host "  1. Skills ready  : " -ForegroundColor Cyan -NoNewline
    Write-Host "Synced to ~/.claude/skills/ (or /plugin marketplace add Pyranpu/brightspace-study-sync)" -ForegroundColor White
    Write-Host "  2. Study Panel   : " -ForegroundColor Cyan -NoNewline
    Write-Host "& `"$claudeLauncherPath`" -Open  (opens http://127.0.0.1:9495)" -ForegroundColor White
    Write-Host "  3. Chrome Bridge : " -ForegroundColor Cyan -NoNewline
    Write-Host "Optional Load unpacked -> $chromeExtPath" -ForegroundColor White
    Write-Host "  4. Start Claude  : " -ForegroundColor Cyan -NoNewline
    Write-Host "Run claude (no folder needed; ~/Downloads default), then /course-init or /setup" -ForegroundColor White
}
if ($resolvedTarget -eq "standalone") {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $launcherPath = Join-Path $StandaloneDir "start-study-panel.ps1"
    $serverScript = Join-Path $StandaloneDir "scripts\study_panel_mcp.py"
    $launcherBody = @(
        "param([switch]`$Open)"
        "`$argsList = @(`"$serverScript`", `"--serve`", `"--courses-root`", `"$StarterDir`")"
        "if (`$Open) { `$argsList += `"--open`" }"
        "& `"$pyCmd`" @argsList"
    ) -join "`r`n"
    [IO.File]::WriteAllText($launcherPath, $launcherBody + "`r`n", $utf8NoBom)

    if ($InstallAutostart) {
        $startupDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
        New-Item -ItemType Directory -Force -Path $startupDir | Out-Null
        $vbsPath = Join-Path $startupDir "BrightspaceStudyPanel.vbs"
        $escapedCmd = "`"$pyCmd`" `"$serverScript`" --serve --courses-root `"$StarterDir`"".Replace('"', '""')
        $vbsBody = @(
            'Set wmi = GetObject("winmgmts:root\cimv2:Win32_Process")'
            "wmi.Create `"$escapedCmd`", `"$StandaloneDir`", Nothing, pid"
        ) -join "`r`n"
        [IO.File]::WriteAllText($vbsPath, $vbsBody + "`r`n", $utf8NoBom)
        Write-Host "  [OK] Autostart installed: $vbsPath" -ForegroundColor Green
    }

    Write-Host "Next in Standalone Browser Mode:" -ForegroundColor Yellow
    Write-Host "  1. Start server : " -ForegroundColor Cyan -NoNewline
    Write-Host "& `"$launcherPath`" -Open" -ForegroundColor White
    Write-Host "  2. Dashboard URL: " -ForegroundColor Cyan -NoNewline
    Write-Host "http://127.0.0.1:9495" -ForegroundColor White

    if ($Open) {
        Start-Process -FilePath $pyCmd -ArgumentList @($serverScript, "--serve", "--courses-root", $StarterDir, "--open") -WindowStyle Hidden
        Write-Host "  [OK] Started standalone server and opened http://127.0.0.1:9495" -ForegroundColor Green
    }
}
Write-Host ""
Write-Host "  Python   : $pyCmd" -ForegroundColor DarkGray
if ($resolvedTarget -in @("antigravity", "both")) {
    Write-Host "  Plugin   : $PluginDir" -ForegroundColor DarkGray
}
if ($resolvedTarget -in @("claude", "both")) {
    Write-Host "  Claude   : $ClaudePluginDir" -ForegroundColor DarkGray
}
if ($resolvedTarget -eq "standalone") {
    Write-Host "  Standalone: $StandaloneDir" -ForegroundColor DarkGray
}
Write-Host "  Courses  : $StarterDir" -ForegroundColor DarkGray
