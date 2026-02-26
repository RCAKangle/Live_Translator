param(
    [switch]$SkipClean
)

$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$cacheRoot = Join-Path $projectRoot "dev_artifacts\cache\pycache"
$tempBuildRoot = Join-Path $projectRoot "dev_artifacts\temp_sidecar"
$runToken = (Get-Date -Format "yyyyMMdd_HHmmss")
$workPath = Join-Path $tempBuildRoot ("pyi_work_{0}" -f $runToken)
$distPath = Join-Path $tempBuildRoot ("pyi_dist_{0}" -f $runToken)
$specPath = Join-Path $tempBuildRoot "pyi_spec.spec"

$desktopUiRoot = Join-Path $projectRoot "apps\desktop_ui\src-tauri"
$sidecarsDir = Join-Path $desktopUiRoot "sidecars"

New-Item -ItemType Directory -Force $cacheRoot | Out-Null
New-Item -ItemType Directory -Force $tempBuildRoot | Out-Null
New-Item -ItemType Directory -Force $sidecarsDir | Out-Null

$env:PYTHONPYCACHEPREFIX = "$cacheRoot"
$env:PYTHONUTF8 = "1"

Push-Location $projectRoot
try {
    if (-not $SkipClean) {
        Remove-Item -Recurse -Force $workPath -ErrorAction SilentlyContinue
        Remove-Item -Recurse -Force $distPath -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Directory -Force $workPath | Out-Null
    New-Item -ItemType Directory -Force $distPath | Out-Null

    $runtimeConfigSource = Join-Path $projectRoot "runtime\config"

    $pyinstallerArgs = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name", "live-backend-x86_64-pc-windows-msvc",
        "--paths", "$projectRoot",
        "--workpath", "$workPath",
        "--distpath", "$distPath",
        "--specpath", "$tempBuildRoot",
        "--hidden-import", "packages.contracts",
        "--hidden-import", "services.backend.app.run_backend",
        "--hidden-import", "pyaudiowpatch",
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "uvicorn.lifespan.on",
        "--add-data", "$runtimeConfigSource;runtime\config",
        "apps\desktop\tauri_sidecar.py"
    )

    Write-Host "[sidecar] Building standalone backend via PyInstaller... this will take a moment."
    & python @pyinstallerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed with exit code $LASTEXITCODE"
    }

    $exeOutput = Join-Path $distPath "live-backend-x86_64-pc-windows-msvc.exe"
    if (-not (Test-Path $exeOutput)) {
        throw "Build output missing: $exeOutput"
    }

    Copy-Item -Path $exeOutput -Destination (Join-Path $sidecarsDir "live-backend-x86_64-pc-windows-msvc.exe") -Force

    Write-Host "[sidecar] Sidecar executable deployed to: $sidecarsDir\live-backend-x86_64-pc-windows-msvc.exe"
}
finally {
    Pop-Location
    Remove-Item Env:PYTHONPYCACHEPREFIX -ErrorAction SilentlyContinue
    Remove-Item Env:PYTHONUTF8 -ErrorAction SilentlyContinue
}
