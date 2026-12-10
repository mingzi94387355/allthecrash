# Build the allthecrash chain and collect the jars into .\dist
#
#   .\build.ps1                 # fast build (python massbuild.py) -> dist\
#   .\build.ps1 -Levels 16      # build levels 0..16 (supersupercrash)
#   .\build.ps1 -Gradle         # let Gradle build every level module instead
#   .\build.ps1 -Clean          # wipe dist\ before building
#
# Gradle itself must run on a JDK 21, so this script locates one and points
# JAVA_HOME at it for the duration of the build.

[CmdletBinding()]
param(
    [switch]$Clean,
    [switch]$Gradle,
    [int]$Levels = -1
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

function Find-Jdk21 {
    $candidates = [System.Collections.Generic.List[string]]::new()
    if ($env:JAVA_HOME) { $candidates.Add($env:JAVA_HOME) }

    $searchRoots = @(
        'C:\Program Files\Java',
        'C:\Program Files\Eclipse Adoptium',
        'C:\Program Files\Microsoft',
        'C:\Program Files\Zulu',
        "$env:LOCALAPPDATA\Programs\Eclipse Adoptium"
    )
    foreach ($dir in $searchRoots) {
        if (-not (Test-Path $dir)) { continue }
        Get-ChildItem $dir -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '21' } |
            Sort-Object Name -Descending |
            ForEach-Object { $candidates.Add($_.FullName) }
    }

    foreach ($candidate in $candidates) {
        $java = Join-Path $candidate 'bin\java.exe'
        if (-not (Test-Path $java)) { continue }

        $releaseFile = Join-Path $candidate 'release'
        if (Test-Path $releaseFile) {
            if ((Get-Content $releaseFile -Raw) -match 'JAVA_VERSION="21') {
                return $candidate
            }
            continue
        }

        $previous = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            $output = (& $java -version 2>&1 | Out-String)
        } finally {
            $ErrorActionPreference = $previous
        }
        if ($output -match 'version "21\.') {
            return $candidate
        }
    }
    return $null
}

$jdk = Find-Jdk21
if (-not $jdk) {
    throw 'JDK 21 not found. Install a JDK 21 and/or set JAVA_HOME to it.'
}

Write-Host "Using JDK: $jdk"
$env:JAVA_HOME = $jdk
$env:PATH = (Join-Path $jdk 'bin') + ';' + $env:PATH

$dist = Join-Path $root 'dist'

if ($Clean -and (Test-Path $dist)) {
    Remove-Item $dist -Recurse -Force
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command py -ErrorAction SilentlyContinue }
if (-not $python) {
    throw 'Python 3 not found on PATH. Install Python 3 or run .\gradlew.bat build manually.'
}

$argsList = @('massbuild.py', '--force')
if ($Levels -ge 0) { $argsList += @('--levels', "$Levels") }

if (-not $Gradle) {
    Write-Host "Fast build via massbuild.py ..."
    & $python.Source @argsList
    if ($LASTEXITCODE -ne 0) {
        throw "massbuild.py failed (exit code $LASTEXITCODE)."
    }
    $jars = Get-ChildItem $dist -Filter '*.jar' -ErrorAction SilentlyContinue
    Write-Host ("Collected {0} jar(s) into {1}" -f $jars.Count, $dist)
    Write-Host "Install single jars from dist\ into the mods folder; install levels one at a time."
    exit 0
}

# Gradle path: generate, then build every level module and collect the jars.
& $python.Source @('generate.py', '--levels', "$([Math]::Max($Levels, 0))")
if ($LASTEXITCODE -ne 0) {
    throw "generate.py failed (exit code $LASTEXITCODE)."
}

& (Join-Path $root 'gradlew.bat') build --console=plain
if ($LASTEXITCODE -ne 0) {
    throw "Gradle build failed (exit code $LASTEXITCODE)."
}

$dist = Join-Path $root 'dist'
New-Item -ItemType Directory -Path $dist -Force | Out-Null
$jars = @(Get-ChildItem $root -Directory | Where-Object {
    Test-Path (Join-Path $_.FullName 'build\libs')
} | ForEach-Object {
    Get-ChildItem (Join-Path $_.FullName 'build\libs') -Filter '*.jar' |
        Where-Object { $_.Name -notmatch '-(sources|javadoc)\.jar$' }
})
foreach ($jar in $jars) {
    Copy-Item $jar.FullName $dist -Force
}
if ($jars.Count -eq 0) {
    Write-Warning 'No jars found. Did the build actually produce any module jars?'
} else {
    Write-Host ("Collected {0} jar(s) into {1}" -f $jars.Count, $dist)
}
