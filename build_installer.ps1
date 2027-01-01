param(
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string]$Version = "0.1.0"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) {
    $compilerPath = $compiler.Source
} else {
    $compilerPath = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    if (-not (Test-Path $compilerPath)) {
        $compilerPath = Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"
    }
}
if (-not (Test-Path $compilerPath)) {
    throw "Inno Setup 6 is required. Install it from https://jrsoftware.org/isinfo.php."
}

& (Join-Path $PSScriptRoot "build_windows.ps1")
if (-not (Test-Path (Join-Path $PSScriptRoot "dist\TandaoFileIntelligence.exe"))) {
    throw "The desktop application build did not produce dist\TandaoFileIntelligence.exe."
}

& $compilerPath "/DAppVersion=$Version" (Join-Path $PSScriptRoot "installer\TandaoFileIntelligence.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed to create the installer."
}

$installerPath = Join-Path $PSScriptRoot "dist\TandaoFileIntelligence-Setup.exe"
if (-not (Test-Path $installerPath)) {
    throw "Inno Setup completed without creating dist\TandaoFileIntelligence-Setup.exe."
}

Write-Host "Installer complete: $installerPath"
