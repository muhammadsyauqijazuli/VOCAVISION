$ErrorActionPreference = 'Stop'
$version = (Get-Content (Join-Path $PSScriptRoot '.nvmrc') -Raw).Trim().TrimStart('v')
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid version in .nvmrc' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 is required.' }

$runtime = Join-Path $PSScriptRoot '.runtime'
$directory = "node-v$version-win-x64"
$destination = Join-Path $runtime $directory
$node = Join-Path $destination 'node.exe'
if ((Test-Path $node) -and (Test-Path (Join-Path $destination 'npm.cmd'))) {
    if ((& $node --version).Trim() -eq "v$version") {
        Write-Host "Node.js $version is already installed in $destination"
        return
    }
}
if (Test-Path $destination) { throw "Incomplete runtime directory exists: $destination" }

New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$temporary = Join-Path $runtime ("install-" + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $temporary | Out-Null
try {
    $archiveName = "$directory.zip"
    $archive = Join-Path $temporary $archiveName
    $baseUrl = "https://nodejs.org/dist/v$version"
    $sums = (Invoke-WebRequest -UseBasicParsing "$baseUrl/SHASUMS256.txt").Content
    $line = $sums -split "`n" | Where-Object { $_ -match "\s+$([regex]::Escape($archiveName))\s*$" } | Select-Object -First 1
    if (-not $line) { throw 'Official checksum not found.' }
    $expected = ($line.Trim() -split '\s+')[0]
    Invoke-WebRequest -UseBasicParsing "$baseUrl/$archiveName" -OutFile $archive
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
        throw 'Node.js archive checksum does not match.'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $temporary
    Move-Item -LiteralPath (Join-Path $temporary $directory) -Destination $destination
    & $node --version
    Write-Host 'Run .\use-node.ps1 to activate this version in your terminal.'
} finally {
    $resolved = (Resolve-Path -LiteralPath $temporary).Path
    if ((Split-Path -Parent $resolved) -eq (Resolve-Path -LiteralPath $runtime).Path -and
        (Split-Path -Leaf $resolved) -like 'install-*') {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
