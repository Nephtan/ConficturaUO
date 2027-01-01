# Windows PowerShell 5.1 or PowerShell 7. Never starts a server or changes a save.
[CmdletBinding()]
param([ValidateSet('Status','Enable400','PreparePull')][string]$Action='Status')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$folder = Join-Path $root 'Data\Shardfolk'
$rules = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'manifests\roster.json') | ConvertFrom-Json
$utf8 = New-Object System.Text.UTF8Encoding($false, $true)
$paths = @('Population','Settlements','HomeQuotas','Places')
$before = @{}
$changes = @{}
$ready = @{}
$done = @()
$run = [Guid]::NewGuid().ToString('N')

function Assert-OrdinaryPath([string]$Path) {
    if ((Get-Item -Force -LiteralPath $Path).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Linked path refused at $Path"
    }
}

function Assert-StoppedShard {
    if (Get-Process -Name ConficturaServer -ErrorAction SilentlyContinue) {
        throw 'Stop ConficturaServer before changing the four population files.'
    }
}

function Read-ProfileHash([string]$Path) {
    Assert-OrdinaryPath $Path
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

function Get-ConfigPath([string]$Key) { return (Join-Path $folder "$Key.cfg") }

Assert-OrdinaryPath (Join-Path $root 'Data')
Assert-OrdinaryPath $folder
$desired = if ($Action -eq 'PreparePull') { 'stock' } else { 'launch' }
if ($Action -ne 'Status') { Assert-StoppedShard }
foreach ($key in $paths) {
    $path = Get-ConfigPath $key
    $sha = Read-ProfileHash $path
    $before[$key] = $sha
    $policy = $rules.$key
    if ($sha -eq $policy.stock) { $mode = 'stock' }
    elseif ($sha -eq $policy.launch) { $mode = 'launch' }
    else { throw "Private or unknown $key.cfg. No changes made. Preserve it for review." }
    Write-Output "$key.cfg  $mode"
    if ($mode -eq $desired) { continue }
    $lines = [IO.File]::ReadAllLines($path, $utf8)
    foreach ($edit in $policy.edits) {
        if ($lines[$edit.row] -cne $edit.$mode) { throw "Unexpected $key row" }
        $lines[$edit.row] = $edit.$desired
    }
    $end = if ($desired -eq 'stock') { "`r`n" } else { "`n" }
    $changes[$key] = $utf8.GetBytes(($lines -join $end) + $end)
}
if ($Action -eq 'Status') {
    if ($changes.Count -eq 0) { Write-Output 'Launch profile verified. Target 400.' }
    elseif ($changes.Count -eq 4) { Write-Output 'Stock. Target 0, ceiling 32. Do not start an existing 400-person world.' }
    else { throw 'Incomplete transition. Keep stopped and finish Enable400 or PreparePull.' }
    return
}

# Write and check every candidate before the first replacement. NTFS replacement
# is atomic for each file. An interrupted sequence can resume from either known set.
try {
    foreach ($key in $changes.Keys) {
        $stage = (Get-ConfigPath $key) + ".$run.new"
        $stream = [IO.File]::Open($stage, 'CreateNew', 'Write', 'None')
        try {
            $ready[$key] = $stage
            $stream.Write($changes[$key], 0, $changes[$key].Length)
            $stream.Flush($true)
        } finally { $stream.Dispose() }
        if ((Read-ProfileHash $stage) -ne $rules.$key.$desired) { throw "Unexpected output for $key" }
    }
    Assert-StoppedShard
    foreach ($key in $paths) {
        $path = Get-ConfigPath $key
        if ((Read-ProfileHash $path) -ne $before[$key]) { throw "$key changed concurrently" }
        if ($ready.ContainsKey($key)) {
            [IO.File]::Replace($ready[$key], $path, "$path.$run.prior")
            $done += $key
        }
    }
    foreach ($key in $paths) {
        if ((Read-ProfileHash (Get-ConfigPath $key)) -ne $rules.$key.$desired) { throw "Check $key" }
    }
} catch {
    foreach ($key in $done) {
        $path = Get-ConfigPath $key
        if ((Read-ProfileHash $path) -eq $rules.$key.$desired -and
            (Read-ProfileHash "$path.$run.prior") -eq $before[$key]) {
            [IO.File]::Replace("$path.$run.prior", $path, "$path.$run.failed")
        }
    }
    throw
} finally {
    foreach ($stage in $ready.Values) {
        if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage }
    }
}
foreach ($key in $done) {
    $prior = (Get-ConfigPath $key) + ".$run.prior"
    if ((Read-ProfileHash $prior) -eq $before[$key]) { Remove-Item -LiteralPath $prior }
}
if ($desired -eq 'stock') { Write-Output 'Stock verified for pull. Keep stopped until Enable400 succeeds.' }
else { Write-Output 'Verified launch profile. Target 400, six recruiting facets. Atlantis unchanged.' }
