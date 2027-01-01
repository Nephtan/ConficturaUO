# Protect the three existing disposable LivingWorld logins in the reviewed worker fixture format.
$ErrorActionPreference = 'Stop'
$folder = (Get-Location).Path
if ($folder -cne 'D:\ConficturaUOTestTools\Research\Shardfolk\Runs\lw477' -or
    $env:SF_LAB_FIXTURE -cne 'synthetic' -or -not [Console]::IsInputRedirected -or
    -not [Console]::IsOutputRedirected -or (Test-Path -LiteralPath '_lab\origin') -or
    (Test-Path -LiteralPath 'Saves') -or (Test-Path -LiteralPath 'ShardfolkState')) {
    throw 'Fresh synthetic fixture required.'
}
$text = [Console]::In.ReadToEnd()
$data = $text | ConvertFrom-Json
if (@($data.PSObject.Properties).Count -ne 3) { throw 'Three seats required.' }
foreach ($role in @('player','player2','owner')) {
    $seat = $data.$role
    if (@($seat.PSObject.Properties).Count -ne 2 -or $seat.login -cnotmatch '^lw-[0-9a-f]{16}$' -or
        $seat.pass -cnotmatch '^[0-9a-f]{24}$') { throw 'Invalid synthetic seat.' }
}
Add-Type -AssemblyName System.Security
$bytes = [Text.Encoding]::UTF8.GetBytes($text)
$entropy = [Text.Encoding]::UTF8.GetBytes("Shardfolk test lw477")
$scope = [Security.Cryptography.DataProtectionScope]::CurrentUser
$protected = [Security.Cryptography.ProtectedData]::Protect($bytes, $entropy, $scope)
$stream = [IO.File]::Open((Join-Path $folder '_lab\synthetic.dpapi'), [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
try { $stream.Write($protected, 0, $protected.Length) } finally { $stream.Dispose() }
