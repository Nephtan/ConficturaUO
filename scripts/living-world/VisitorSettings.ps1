# Format only a newly generated, disposable local login with ClassicUO's own utility.
$ErrorActionPreference = 'Stop'
if ($env:LW_VISIT_SECRET -cnotmatch '^[0-9a-f]{24}$') { throw 'Missing test fixture' }
[void][Reflection.Assembly]::LoadFrom((Join-Path (Get-Location).Path 'ClassicUO.Utility.dll'))
[Console]::Write([ClassicUO.Utility.Crypter]::Encrypt($env:LW_VISIT_SECRET))
