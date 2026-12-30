@echo off
setlocal DisableDelayedExpansion
set "DOTFILES_SCRIPT=%~f0"
set "DOTFILES_COMMAND="
set "DOTFILES_HOME=%USERPROFILE%"
set "DOTFILES_NO_ELEVATE="
set "DOTFILES_AGENTS_ONLY="
set "DOTFILES_GIT_ONLY="

:parse
if "%~1"=="" goto run
if /i "%~1"=="-NoElevate" (
    set "DOTFILES_NO_ELEVATE=1"
    shift
    goto parse
)
if /i "%~1"=="-AgentsOnly" (
    set "DOTFILES_AGENTS_ONLY=1"
    shift
    goto parse
)
if /i "%~1"=="-GitOnly" (
    set "DOTFILES_GIT_ONLY=1"
    shift
    goto parse
)
if /i "%~1"=="-HomeDirectory" (
    if "%~2"=="" goto usage
    set "DOTFILES_HOME=%~f2"
    shift
    shift
    goto parse
)
if /i "%~1"=="-ConfigHome" (
    set "XDG_CONFIG_HOME=%~2"
    shift
    shift
    goto parse
)
if defined DOTFILES_COMMAND goto usage
if /i "%~1"=="-Command" shift
for %%C in (link status unlink help) do if /i "%~1"=="%%C" set "DOTFILES_COMMAND=%%C"
if not defined DOTFILES_COMMAND goto usage
shift
goto parse

:usage
echo Usage: install.cmd [link ^| status ^| unlink ^| help] [-HomeDirectory ^<path^>] [-NoElevate] [-AgentsOnly ^| -GitOnly]
if /i "%DOTFILES_COMMAND%"=="help" exit /b 0
exit /b 1

:run
if defined DOTFILES_AGENTS_ONLY if defined DOTFILES_GIT_ONLY (
    echo Cannot combine -AgentsOnly and -GitOnly. 1>&2
    exit /b 1
)
if /i "%DOTFILES_COMMAND%"=="help" goto usage
if not defined DOTFILES_COMMAND set "DOTFILES_COMMAND=link"
rem Read the PowerShell section of this file. Keep user arguments out of the code.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop'; $source = [IO.File]::ReadAllText($env:DOTFILES_SCRIPT);" ^
    "& ([scriptblock]::Create(($source -split '(?m)^# PowerShell\r?$', 2)[1]))"
exit /b %errorlevel%

# PowerShell
$Command = $env:DOTFILES_COMMAND
$HomeDirectory = $env:DOTFILES_HOME
$ConfigHome = $env:XDG_CONFIG_HOME
$AgentsOnly = [bool]$env:DOTFILES_AGENTS_ONLY
$GitOnly = [bool]$env:DOTFILES_GIT_ONLY
if (!$env:DOTFILES_NO_ELEVATE -and $Command -in 'link', 'unlink') {
    $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        # Preserve the caller's paths even when UAC uses another account.
        foreach ($path in @($env:DOTFILES_SCRIPT, $HomeDirectory, $ConfigHome)) {
            if ($path -match '"|%[^%]+%') { throw "Cannot safely elevate this path: $path" }
        }
        $scope = ''
        if ($AgentsOnly) { $scope = ' -AgentsOnly' }
        elseif ($GitOnly) { $scope = ' -GitOnly' }
        $arguments = '/d /v:off /s /c ""{0}" {1} -NoElevate{4} -HomeDirectory "{2}" -ConfigHome "{3}""' -f
            $env:DOTFILES_SCRIPT, $Command, $HomeDirectory, $ConfigHome, $scope
        $process = Start-Process -FilePath "$env:SystemRoot\System32\cmd.exe" -Verb RunAs -ArgumentList $arguments -Wait -PassThru
        if ($process.ExitCode -ne 0) {
            throw "Elevated installer failed (exit code $($process.ExitCode)). Run with -NoElevate to see details."
        }
        Write-Output "Completed $Command for $HomeDirectory"
        return
    }
}

$root = [IO.Path]::GetDirectoryName($env:DOTFILES_SCRIPT)
$utf8 = [System.Text.UTF8Encoding]::new($false)

function Invoke-ManagedFile([string] $Text, [string] $Path, [string] $Snapshot) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.PSIsContainer -or ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint))) {
        if ($Command -eq 'link') { throw "Refusing to overwrite directory or link at $Path" }
        Write-Output "[SKIPPED] $Path"
        return
    }

    $current = $item -and [System.IO.File]::ReadAllText($Path).Equals($Text)
    if ($Command -eq 'status') {
        if (!$item) { Write-Output "[MISSING] $Path" }
        elseif ($current) { Write-Output "[OK] $Path" }
        else { Write-Output "[DIFFERENT] $Path" }
        return
    }

    $managed = $item -and [System.IO.File]::Exists($Snapshot) -and
        [System.Linq.Enumerable]::SequenceEqual([IO.File]::ReadAllBytes($Path), [IO.File]::ReadAllBytes($Snapshot))
    if ($Command -eq 'unlink') {
        if ($managed) {
            [System.IO.File]::Delete($Path)
            Write-Output "[REMOVED] $Path"
        } else {
            Write-Output "[SKIPPED] $Path"
        }
        return
    }

    if ($current) {
        Write-Output "[OK] $Path"
        return
    }
    [void][System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($Path))
    if ($item -and !$managed) {
        $backup = "$Path.bak-$(Get-Date -Format yyyyMMddHHmmssfff)"
        [System.IO.File]::Move($Path, $backup)
        Write-Output "[BACKUP] $backup"
    }
    [System.IO.File]::WriteAllText($Path, $Text, $utf8)
    Write-Output "[INSTALLED] $Path"
}

function Save-Snapshot([string] $Text, [string] $Snapshot) {
    [void][System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($Snapshot))
    [System.IO.File]::WriteAllText($Snapshot, $Text, $utf8)
}

if (!$GitOnly) {
    $agents = Join-Path $root 'agents'
    $generated = Join-Path $agents 'generated'
    $shared = [System.IO.File]::ReadAllText((Join-Path $agents 'AGENTS.md'))

    function Get-RulePaths($agent, $relative) {
        if ($agent -eq 'opencode' -and [System.IO.Path]::IsPathRooted($ConfigHome)) {
            Join-Path $ConfigHome ($relative -replace '^\.config/', '')
            return
        }
        Join-Path $HomeDirectory $relative
        $international = Join-Path $HomeDirectory '.workbuddy-ai'
        if ($agent -eq 'workbuddy' -and (Test-Path -LiteralPath $international -PathType Container)) {
            Join-Path $international ($relative -replace '^\.workbuddy/', '')
        }
    }

    function Get-RuleText($agent) {
        $prefix = ''
        if ($agent -eq 'workbuddy') {
            $prefix = "---`nalwaysApply: true`n---`n`n"
        }
        $header = "<!-- Run .\install.cmd after editing agents/AGENTS.md or agents/$agent.md. -->"
        $specific = [System.IO.File]::ReadAllText((Join-Path $agents "$agent.md"))
        return "$prefix$header`n`n$shared`n$specific".Replace("`r`n", "`n")
    }

    # Keep the previous generated copy until all destinations have been checked.
    # This lets us recognize unmodified installations even after a git pull.
    foreach ($entry in (Import-Csv -LiteralPath (Join-Path $agents 'targets.csv') -Header Agent, Target)) {
        $agent = $entry.Agent
        $snapshot = Join-Path $generated "$agent.md"
        $text = Get-RuleText $agent
        foreach ($path in (Get-RulePaths $agent $entry.Target)) {
            Invoke-ManagedFile -Text $text -Path $path -Snapshot $snapshot
        }
        if ($Command -eq 'link') {
            Save-Snapshot -Text $text -Snapshot $snapshot
        }
    }
}

if (!$AgentsOnly) {
    $gitSource = Join-Path $root 'git\gitconfig'
    $gitSnapshot = Join-Path $root 'git\generated\gitconfig'
    $gitTarget = Join-Path $HomeDirectory '.gitconfig'
    $gitText = [System.IO.File]::ReadAllText($gitSource).Replace("`r`n", "`n")
    Invoke-ManagedFile -Text $gitText -Path $gitTarget -Snapshot $gitSnapshot
    if ($Command -eq 'link') {
        Save-Snapshot -Text $gitText -Snapshot $gitSnapshot
    }
}
