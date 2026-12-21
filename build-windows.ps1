<#
.SYNOPSIS
    Libretto Windows derleme betiği (PackPilot uyumlu).
    dist\ kökünde Libretto.exe ve _internal\ klasörünü üretir.
.EXAMPLE
    .\build-windows.ps1 -Version "1.0.0"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^\d+\.\d+\.\d+(\.\d+)?$')]
    [string]$Version,
    [string]$PythonPath = ''
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot

# Resolve Python interpreter
if (-not $PythonPath) { $PythonPath = $env:PILOTAGE_BUILD_PYTHON }
if (-not $PythonPath) {
    $venvPy = Join-Path $Root '.venv\Scripts\python.exe'
    if (Test-Path $venvPy) { $PythonPath = $venvPy }
}
if (-not $PythonPath) { $PythonPath = (Get-Command python.exe -ErrorAction Stop).Source }

Write-Host "Libretto v$Version derleniyor (Python: $PythonPath)..." -ForegroundColor Cyan

# Write VERSION.txt
Set-Content -Path (Join-Path $Root 'VERSION.txt') -Value $Version -Encoding UTF8 -NoNewline

# Ensure PyInstaller is available
& $PythonPath -m pip show pyinstaller *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "PyInstaller kuruluyor..." -ForegroundColor Yellow
    & $PythonPath -m pip install -r (Join-Path $Root 'requirements-build.txt')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# Prepare clean staging & dist directories
$DistDir = Join-Path $Root 'dist'
$BuildDir = Join-Path $Root 'build'
$StageDist = Join-Path $BuildDir 'pyi-dist'
if (Test-Path $DistDir) { Remove-Item -Recurse -Force $DistDir }
if (Test-Path $BuildDir) { Remove-Item -Recurse -Force $BuildDir }
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null

# Generate Windows PE version file for Libretto.exe
$vParts = $Version.Split('.') | ForEach-Object { [int]$_ }
while ($vParts.Count -lt 4) { $vParts += 0 }
$vTuple = ($vParts[0..3] -join ', ')
$VersionInfoFile = Join-Path $BuildDir 'version_info.txt'
@"
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($vTuple),
    prodvers=($vTuple),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'mburakharput'),
          StringStruct('FileDescription', 'Libretto — Kişisel Kütüphane ve Dizi Takipçisi'),
          StringStruct('FileVersion', '$Version'),
          StringStruct('InternalName', 'Libretto'),
          StringStruct('OriginalFilename', 'Libretto.exe'),
          StringStruct('ProductName', 'Libretto'),
          StringStruct('ProductVersion', '$Version')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@ | Set-Content -Path $VersionInfoFile -Encoding UTF8

$IconPath = Join-Path $Root 'static\libretto.ico'
$StaticSrc = Join-Path $Root 'static'
$VerSrc = Join-Path $Root 'VERSION.txt'

& $PythonPath -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name Libretto `
    --icon "$IconPath" `
    --version-file "$VersionInfoFile" `
    --distpath "$StageDist" `
    --workpath "$BuildDir\pyi-work" `
    --specpath "$BuildDir" `
    --add-data "$StaticSrc;static" `
    --add-data "$VerSrc;." `
    --hidden-import uvicorn.logging `
    --hidden-import uvicorn.loops.auto `
    --hidden-import uvicorn.protocols.http.auto `
    --hidden-import uvicorn.protocols.websockets.auto `
    --hidden-import uvicorn.lifespan.on `
    --hidden-import lxml.etree `
    --hidden-import lxml._elementpath `
    (Join-Path $Root 'run.py')

if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Move payload to dist\ root (dist\Libretto.exe + dist\_internal\) for PackPilot compatibility
New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
Get-ChildItem -Path (Join-Path $StageDist 'Libretto') -Force | Move-Item -Destination $DistDir -Force
Remove-Item -Recurse -Force $BuildDir -ErrorAction SilentlyContinue

$ExeOut = Join-Path $DistDir 'Libretto.exe'
if (-not (Test-Path $ExeOut)) {
    Write-Error "Derleme tamamlandı ama Libretto.exe bulunamadı!"
    exit 1
}

Write-Host "Derleme başarılı: $ExeOut (v$Version)" -ForegroundColor Green
