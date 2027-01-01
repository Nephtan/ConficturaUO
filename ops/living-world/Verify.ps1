# Check a stopped stock installation. This command never launches the program.
[CmdletBinding()]
param([switch]$With400)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$plans = Join-Path $PSScriptRoot 'manifests'
function Read-Inventory([string]$Name) {
    return Get-Content -Raw -LiteralPath (Join-Path $plans "$Name.json") | ConvertFrom-Json
}
$original = Read-Inventory 'm4-242-x64'
if ((Get-FileHash -LiteralPath (Join-Path $plans 'accepted.json')).Hash -ne $original.package.sha256) {
    throw 'Base distribution manifest mismatch.'
}
$checks = @{}
foreach ($entry in @((Read-Inventory 'accepted'), (Read-Inventory 'selected').members, $original.dependencies)) {
    foreach ($field in $entry.PSObject.Properties) { $checks[$field.Name] = $field.Value }
}
if ($With400) {
    foreach ($entry in (Read-Inventory 'roster').PSObject.Properties) {
        $checks['Data/Shardfolk/' + $entry.Name + '.cfg'] = $entry.Value.launch
    }
}
foreach ($name in $checks.Keys) {
    $path = Join-Path $root $name
    if (((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash -ne $checks[$name]) {
        throw "Review the installed file before starting: $name"
    }
}
Write-Output ("Verified {0} distributed files and four base libraries. Launch profile = {1}." -f ($checks.Count-4),$With400.IsPresent)
