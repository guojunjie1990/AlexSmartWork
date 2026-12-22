$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Join-Path $ScriptDir "cmd\boardctl"
$BinDir = Join-Path $ScriptDir "bin"
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

Push-Location $SrcDir
try {
    $env:CGO_ENABLED = "0"
    go mod tidy

    # Windows amd64
    $env:GOOS = "windows"; $env:GOARCH = "amd64"
    go build -trimpath -ldflags="-s -w" -o (Join-Path $BinDir "boardctl.exe") .

    # macOS arm64 (Apple Silicon)
    $env:GOOS = "darwin"; $env:GOARCH = "arm64"
    go build -trimpath -ldflags="-s -w" -o (Join-Path $BinDir "boardctl-darwin-arm64") .

    # macOS amd64 (Intel)
    $env:GOOS = "darwin"; $env:GOARCH = "amd64"
    go build -trimpath -ldflags="-s -w" -o (Join-Path $BinDir "boardctl-darwin-amd64") .
} finally {
    Pop-Location
}
Write-Host "Build completed in $BinDir"
