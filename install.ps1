# Windows PowerShell 5.1+; only global agent instructions are managed here.
param(
    [ValidateSet('link', 'status', 'unlink', 'help')]
    [string] $Command = 'link',
    [string] $HomeDirectory = $HOME
)

$ErrorActionPreference = 'Stop'
if ($Command -eq 'help') {
    Write-Output 'Usage: .\install.ps1 [link | status | unlink | help] [-HomeDirectory <path>]'
    return
}

$agents = Join-Path $PSScriptRoot 'agents'
$generated = Join-Path $agents 'generated'
$utf8 = [System.Text.UTF8Encoding]::new($false)
$shared = [System.IO.File]::ReadAllText((Join-Path $agents 'AGENTS.md'))

function Get-RulePaths($agent, $relative) {
    if ($agent -eq 'opencode' -and [System.IO.Path]::IsPathRooted($env:XDG_CONFIG_HOME)) {
        Join-Path $env:XDG_CONFIG_HOME ($relative -replace '^\.config/', '')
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
    $header = "<!-- Run .\install.ps1 after editing agents/AGENTS.md or agents/$agent.md. -->"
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
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.PSIsContainer -or ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint))) {
            if ($Command -eq 'link') { throw "Refusing to overwrite directory or link at $path" }
            Write-Output "[SKIPPED] $path"
            continue
        }

        $current = $item -and [System.IO.File]::ReadAllText($path).Equals($text)
        if ($Command -eq 'status') {
            if (!$item) { Write-Output "[MISSING] $path" }
            elseif ($current) { Write-Output "[OK] $path" }
            else { Write-Output "[DIFFERENT] $path" }
            continue
        }

        $managed = $item -and [System.IO.File]::Exists($snapshot) -and
            (Get-FileHash -LiteralPath $path).Hash -eq (Get-FileHash -LiteralPath $snapshot).Hash
        if ($Command -eq 'unlink') {
            if ($managed) {
                [System.IO.File]::Delete($path)
                Write-Output "[REMOVED] $path"
            } else {
                Write-Output "[SKIPPED] $path"
            }
            continue
        }

        if ($current) {
            Write-Output "[OK] $path"
            continue
        }
        [void][System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($path))
        if ($item -and !$managed) {
            $backup = "$path.bak-$(Get-Date -Format yyyyMMddHHmmssfff)"
            [System.IO.File]::Move($path, $backup)
            Write-Output "[BACKUP] $backup"
        }
        [System.IO.File]::WriteAllText($path, $text, $utf8)
        Write-Output "[INSTALLED] $path"
    }
    if ($Command -eq 'link') {
        [void][System.IO.Directory]::CreateDirectory($generated)
        [System.IO.File]::WriteAllText($snapshot, $text, $utf8)
    }
}
