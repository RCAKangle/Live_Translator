param(
    [string]$Version = "0.1.0",
    [switch]$SkipClean
)

$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$cacheRoot = Join-Path $projectRoot "dev_artifacts\cache\pycache"
$buildRoot = Join-Path $projectRoot "dev_artifacts\releases\build"
$tempBuildRoot = Join-Path $env:TEMP "live_translator_pyinstaller"
$releaseRoot = Join-Path $projectRoot ("dev_artifacts\releases\LiveTranslator_windows_x64_v{0}" -f $Version)
$runToken = (Get-Date -Format "yyyyMMdd_HHmmss")
$workPath = Join-Path $tempBuildRoot ("pyi_work_{0}" -f $runToken)
$distPath = Join-Path $tempBuildRoot ("pyi_dist_{0}" -f $runToken)
$specPath = Join-Path $buildRoot ("pyi_spec_{0}" -f $runToken)
$distDir = Join-Path $distPath "LiveTranslator"
$runtimeConfigSource = Join-Path $projectRoot "runtime\config"

New-Item -ItemType Directory -Force $cacheRoot | Out-Null
New-Item -ItemType Directory -Force $buildRoot | Out-Null
New-Item -ItemType Directory -Force $tempBuildRoot | Out-Null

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
    New-Item -ItemType Directory -Force $specPath | Out-Null

    Remove-Item -Recurse -Force $releaseRoot -ErrorAction SilentlyContinue

    $pyinstallerArgs = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name", "LiveTranslator",
        "--paths", "$projectRoot",
        "--workpath", "$workPath",
        "--distpath", "$distPath",
        "--specpath", "$specPath",
        "--hidden-import", "packages.contracts",
        "--hidden-import", "services.backend.app.run_backend",
        "--hidden-import", "pyaudiowpatch",
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "uvicorn.lifespan.on",
        "--add-data", "$runtimeConfigSource;runtime\config",
        "apps\desktop\portable_app.py"
    )

    Write-Host "[release] Building portable package via PyInstaller..."
    & python @pyinstallerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed with exit code $LASTEXITCODE"
    }

    if (-not (Test-Path $distDir)) {
        throw "Build output missing: $distDir"
    }

    New-Item -ItemType Directory -Force $releaseRoot | Out-Null
    Copy-Item -Path (Join-Path $distDir "*") -Destination $releaseRoot -Recurse -Force

    New-Item -ItemType Directory -Force (Join-Path $releaseRoot "runtime\logs") | Out-Null
    New-Item -ItemType Directory -Force (Join-Path $releaseRoot "runtime\exports\txt") | Out-Null
    New-Item -ItemType Directory -Force (Join-Path $releaseRoot "runtime\exports\sessions") | Out-Null

    $startPs1 = @'
param(
    [string]$Host = "127.0.0.1",
    [int]$Port = 18080,
    [string]$RuntimeRoot = "",
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$exePath = Join-Path $PSScriptRoot "LiveTranslator.exe"
if (-not (Test-Path $exePath)) {
    throw "LiveTranslator.exe not found in release directory."
}

$args = @("--host", $Host, "--port", $Port)
if ($RuntimeRoot -and $RuntimeRoot.Trim()) {
    $args += @("--runtime-root", $RuntimeRoot)
}
if ($NoBrowser) {
    $args += "--no-browser"
}

& $exePath @args
exit $LASTEXITCODE
'@
    Set-Content -Path (Join-Path $releaseRoot "Start-LiveTranslator.ps1") -Value $startPs1 -Encoding UTF8

    $startCmd = @'
@echo off
set EXE=%~dp0LiveTranslator.exe
if not exist "%EXE%" (
  echo [release] LiveTranslator.exe not found.
  exit /b 1
)
"%EXE%" %*
'@
    Set-Content -Path (Join-Path $releaseRoot "Start-LiveTranslator.cmd") -Value $startCmd -Encoding ASCII

    $manifest = [ordered]@{
        package_name = "LiveTranslator"
        version = $Version
        platform = "windows-x64"
        built_at_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        entrypoint = "LiveTranslator.exe"
        launchers = @("Start-LiveTranslator.ps1", "Start-LiveTranslator.cmd")
        runtime_directories = @(
            "runtime\\config",
            "runtime\\logs",
            "runtime\\exports\\txt",
            "runtime\\exports\\sessions"
        )
    }
    $manifest | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $releaseRoot "release_manifest.json") -Encoding UTF8

    [ordered]@{
        temp_build_root = "$tempBuildRoot"
        work_path = "$workPath"
        dist_path = "$distPath"
        spec_path = "$specPath"
        release_root = "$releaseRoot"
    } | ConvertTo-Json -Depth 3 | Set-Content -Path (Join-Path $buildRoot "latest_build_paths.json") -Encoding UTF8

    Write-Host "[release] Package ready: $releaseRoot"
}
finally {
    Pop-Location
    Remove-Item Env:PYTHONPYCACHEPREFIX -ErrorAction SilentlyContinue
    Remove-Item Env:PYTHONUTF8 -ErrorAction SilentlyContinue
}
