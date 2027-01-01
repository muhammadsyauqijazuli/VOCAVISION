param([switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()

$version = (Get-Content (Join-Path $root '.nvmrc') -Raw).Trim().TrimStart('v')
$nodeDirectory = Join-Path $root ".runtime\node-v$version-win-x64"
if (Test-Path (Join-Path $nodeDirectory 'node.exe')) {
    $env:Path = "$nodeDirectory;$env:Path"
}

$frontendRunning = $false
try {
    $frontendRunning = [bool](Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" |
        Where-Object {
            $_.CommandLine -and
            $_.CommandLine.Replace('/', '\').IndexOf($root, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and
            $_.CommandLine -match 'next[\\/]dist[\\/](server[\\/]lib[\\/]start-server\.js|bin[\\/]next)'
        } | Select-Object -First 1)
} catch {
    Write-Warning 'Process inspection unavailable. Checking the frontend port.'
}

if ($frontendRunning) {
    Write-Host 'VOCAVISION frontend is already running. Skipping startup.'
} elseif ($listeners.Port -contains 3000) {
    Write-Warning 'Port 3000 is already in use. Frontend startup skipped.'
} elseif ($CheckOnly) {
    Write-Host 'Frontend can be started.'
} else {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw 'npm was not found. Run .\install-node.ps1 first.'
    }
    $installedVersion = (& node --version).Trim().TrimStart('v')
    if ([version]$installedVersion -lt [version]$version -or
        ([version]$installedVersion).Major -ne ([version]$version).Major) {
        throw "Node.js $version is required. Run .\install-node.ps1 first."
    }
    Start-Process -FilePath $env:ComSpec -ArgumentList '/k', 'npm run dev' -WorkingDirectory $root
    Write-Host 'Starting frontend on http://localhost:3000'
}

if ($listeners.Port -contains 5000) {
    Write-Host 'Port 5000 is already in use. Backend startup skipped.'
} elseif ($CheckOnly) {
    Write-Host 'Backend can be started bro.'
} else {
    if (Test-Path (Join-Path $backend '.venv\venv312\Scripts\python.exe')) {
        $command = '.venv\venv312\Scripts\python.exe run.py'
    } elseif (Test-Path (Join-Path $backend '.venv\Scripts\python.exe')) {
        $command = '.venv\Scripts\python.exe run.py'
    } else {
        $command = 'python run.py'
    }
    Start-Process -FilePath $env:ComSpec -ArgumentList '/k', $command -WorkingDirectory $backend
    Write-Host 'Starting backend on http://localhost:5000'
}
