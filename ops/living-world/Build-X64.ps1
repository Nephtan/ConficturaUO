# Build an isolated comparison image. Never overwrite the approved root program.
[CmdletBinding()]
param([string]$MSBuild)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$project = Join-Path $root 'Data\System\Source\Server.csproj'
if (!$MSBuild) {
    $finder = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    $MSBuild = & $finder -latest -version '[17.0,18.0)' -products '*' -requires Microsoft.Component.MSBuild -find 'MSBuild\Current\Bin\MSBuild.exe' | Select-Object -First 1
}
if (!$MSBuild -or !(Test-Path -LiteralPath $MSBuild -PathType Leaf)) { throw 'Install VS 2022 Build Tools with .NET Framework 4.8 targeting pack.' }
$dest = Join-Path $root ('output\living-world\build-' + [Guid]::NewGuid().ToString('N'))
$build = $dest.Replace('\','/')
# Mirror Release|x86 in Server.csproj except for the isolated paths and x64.
& $MSBuild $project /nologo /v:minimal /noAutoResponse /nr:false /t:Rebuild /p:UseSharedCompilation=false `
    /p:ImportDirectoryBuildProps=false /p:ImportDirectoryBuildTargets=false /p:Configuration=Release `
    /p:Platform=x64 /p:PlatformTarget=x64 /p:Prefer32Bit=false /p:Optimize=true /p:DebugType=pdbonly `
    /p:DefineConstants=TRACE /p:ErrorReport=prompt /p:WarningLevel=4 /p:AllowUnsafeBlocks=true `
    "/p:OutputPath=$build/bin/" "/p:BaseIntermediateOutputPath=$build/obj/" "/p:IntermediateOutputPath=$build/obj/"
if ($LASTEXITCODE -ne 0) { throw 'MSBuild failed.' }
$program = Join-Path $dest 'bin\ConficturaServer.exe'
$bytes = [IO.File]::ReadAllBytes($program)
$offset = [BitConverter]::ToInt32($bytes,60)
if ([BitConverter]::ToUInt16($bytes,$offset+4) -ne 0x8664 -or [BitConverter]::ToUInt16($bytes,$offset+24) -ne 0x20b) { throw 'Expected AMD64 PE32+.' }
if ((Get-FileHash -LiteralPath "$program.config").Hash -ne (Get-FileHash -LiteralPath (Join-Path $root 'ConficturaServer.exe.config')).Hash) { throw 'Config mismatch.' }
Write-Output "Isolated x64 comparison build at $program"
Write-Output (Get-FileHash -LiteralPath $program).Hash
