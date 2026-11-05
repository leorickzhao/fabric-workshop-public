<#
.SYNOPSIS
仅离线编译 Bicep 与匿名参数；不登录、不选择订阅、不执行 what-if 或 deployment。
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$localCompiler = Join-Path $root '.tools\azure-cli\bin\bicep.exe'
$output = Join-Path $root '.tools\infra-build'
New-Item -ItemType Directory -Force -Path $output | Out-Null

if (Test-Path -LiteralPath $localCompiler) {
    $compiler = $localCompiler
} elseif (Get-Command bicep -ErrorAction SilentlyContinue) {
    $compiler = (Get-Command bicep).Source
} else {
    throw 'Bicep CLI missing. Install it first; see docs\environment-setup.md. No cloud action was taken.'
}

& $compiler build (Join-Path $root 'infra\main.bicep') --outfile (Join-Path $output 'main.json')
if ($LASTEXITCODE -ne 0) { throw "Bicep build failed: $LASTEXITCODE" }
& $compiler build-params (Join-Path $root 'infra\main.example.bicepparam') --outfile (Join-Path $output 'main.parameters.json')
if ($LASTEXITCODE -ne 0) { throw "Parameter compilation failed: $LASTEXITCODE" }
Write-Output 'PASS: offline Bicep and example parameter compilation; no Azure deployment was executed.'
