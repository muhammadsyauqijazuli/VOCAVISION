$version = (Get-Content (Join-Path $PSScriptRoot '.nvmrc') -Raw).Trim().TrimStart('v')
$nodeDirectory = Join-Path $PSScriptRoot ".runtime\node-v$version-win-x64"
if (-not (Test-Path (Join-Path $nodeDirectory 'node.exe'))) {
    throw 'Project Node.js is missing. Run .\install-node.ps1 first.'
}
$env:Path = "$nodeDirectory;$env:Path"
Write-Host "Using Node.js $(& (Join-Path $nodeDirectory 'node.exe') --version)"
