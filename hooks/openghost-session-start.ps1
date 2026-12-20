# Native PowerShell equivalent of hooks/openghost-session-start.sh for Windows
# installs. OpenGhost runs a command action through Git Bash when it is there
# and through PowerShell otherwise, so both halves must exist.
#
#   openghost-session-start.ps1 prepare     build the payload and split it into chunks
#   openghost-session-start.ps1 chunk <i>   chunk i of the payload (empty when out of range)
#   openghost-session-start.ps1 status      the short status line (Claude Code style)
#
# Set CHOIRBOY_OPENGHOST_MODE=status to deliver only the short status.
#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'powershell-common.ps1')

$pluginRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$sessionStart = Join-Path $pluginRoot 'hooks/session-start.ps1'
$chunks = Join-Path $pluginRoot 'scripts/openghost-chunks.py'

if ($env:CHOIRBOY_OPENGHOST_CACHE) {
    $cacheRoot = $env:CHOIRBOY_OPENGHOST_CACHE
} elseif ($env:LOCALAPPDATA) {
    $cacheRoot = Join-Path $env:LOCALAPPDATA 'choirboy-prompt/openghost'
} elseif ($env:XDG_CACHE_HOME) {
    $cacheRoot = Join-Path $env:XDG_CACHE_HOME 'choirboy-prompt/openghost'
} else {
    $cacheRoot = Join-Path $HOME '.cache/choirboy-prompt/openghost'
}
$mode = if ($env:CHOIRBOY_OPENGHOST_MODE) { $env:CHOIRBOY_OPENGHOST_MODE } else { 'full' }
$chunkUnits = 9000
$slots = 24
$ttlSeconds = 120

$requested = if ($args.Count -gt 0) { [string]$args[0] } else { 'chunk' }
$index = if ($args.Count -gt 1) { [string]$args[1] } else { '0' }

function Invoke-SessionStart([string[]] $FormatArguments) {
    # The child inherits powershell-common's UTF-8 console encoding, and its
    # stdout is decoded as UTF-8 here, so Cyrillic lore survives the pipe.
    $lines = & (Get-Process -Id $PID).Path -NoProfile -ExecutionPolicy Bypass -File $sessionStart @FormatArguments
    return (@($lines) -join "`n")
}

function Get-StatusText {
    try {
        $raw = Invoke-SessionStart @('--format', 'claude')
        $parsed = $raw | ConvertFrom-Json -AsHashtable
        return [string]$parsed['hookSpecificOutput']['additionalContext']
    } catch { return '' }
}

if ($requested -eq 'status' -or $mode -eq 'status') {
    [Console]::Out.Write((Get-StatusText))
    exit 0
}

# session_id comes from the hook JSON on stdin, the same for every action of a turn.
$sessionId = 'default'
try {
    $inputText = [Console]::In.ReadToEnd()
    if ($inputText) {
        $event = $inputText | ConvertFrom-Json -AsHashtable
        if ($event.session_id) { $sessionId = [string]$event.session_id }
    }
} catch { }
$sessionId = -join ($sessionId.ToCharArray() | ForEach-Object {
    if ($_ -match '[A-Za-z0-9_.-]') { [string]$_ } else { '_' }
})
$directory = Join-Path $cacheRoot $sessionId

function Invoke-Prepare {
    [IO.Directory]::CreateDirectory($directory) | Out-Null
    $payload = Join-Path $directory 'payload.txt'
    try {
        $text = Invoke-SessionStart @('--format', 'plain')
        if ($text) { Write-ChoirboyAtomicText $payload ($text + "`n") }
    } catch { [Console]::Error.WriteLine('agent-plugin: OpenGhost payload preparation failed') }
    if (Test-Path -LiteralPath $chunks -PathType Leaf) {
        $null = Invoke-ChoirboyPython $chunks @($payload, $directory, [string]$chunkUnits, [string]$slots)
    }
    Write-ChoirboyAtomicText (Join-Path $directory '.ready') ''
}

if ($requested -eq 'prepare') {
    Invoke-Prepare
    exit 0
}

$ready = Join-Path $directory '.ready'
$stale = $true
if (Test-Path -LiteralPath $ready -PathType Leaf) {
    $age = (New-TimeSpan -Start ([IO.File]::GetLastWriteTime($ready).ToUniversalTime()) -End ([DateTime]::UtcNow)).TotalSeconds
    $stale = $age -gt $ttlSeconds
}
if ($stale) { Invoke-Prepare }

$chunkFile = Join-Path $directory ('chunk-' + ([int]::Parse($index)).ToString('000') + '.txt')
if (Test-Path -LiteralPath $chunkFile -PathType Leaf) {
    [Console]::Out.Write([IO.File]::ReadAllText($chunkFile, [Text.UTF8Encoding]::new($false)))
}
exit 0
