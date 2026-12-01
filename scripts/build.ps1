# 보안냥이 빌드. 기본은 단일 exe(dist\security-cats.exe), -OneDir 는 폴더형(dist\security-cats\security-cats.exe).
param([switch]$OneDir)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$env:SECCATS_ONEDIR = if ($OneDir) { "1" } else { "0" }
$env:PYTHONPATH = Join-Path $PSScriptRoot "pyi_shim"  # DRM 암호화 메타데이터 우회 (shim 설명 참고)
$venv = @(".venv") | Where-Object { Test-Path "$_\Scripts\pyinstaller.exe" } | Select-Object -First 1
if (-not $venv) { throw "virtualenv (.venv) not found" }
& "$venv\Scripts\pyinstaller" security-cats.spec --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)" }
# 명령줄 도구(security-cats-cli.exe)는 늘 단일 파일
& "$venv\Scripts\pyinstaller" security-cats-cli.spec --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for CLI (exit $LASTEXITCODE)" }

if ($OneDir) {
    $dir = "dist\security-cats"
    $size = (Get-ChildItem $dir -Recurse -File | Measure-Object Length -Sum).Sum
    "{0}: {1:N1} MB" -f $dir, ($size / 1MB)
} else {
    "dist\security-cats.exe: {0:N1} MB" -f ((Get-Item dist\security-cats.exe).Length / 1MB)
}
"dist\security-cats-cli.exe: {0:N1} MB" -f ((Get-Item dist\security-cats-cli.exe).Length / 1MB)
