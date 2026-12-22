#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="$SCRIPT_DIR/cmd/boardctl"
BIN_DIR="$SCRIPT_DIR/bin"
mkdir -p "$BIN_DIR"

cd "$SRC_DIR"
export CGO_ENABLED=0
go mod tidy

# Windows amd64
GOOS=windows GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o "$BIN_DIR/boardctl.exe" .
# macOS arm64 (Apple Silicon)
GOOS=darwin GOARCH=arm64 go build -trimpath -ldflags="-s -w" -o "$BIN_DIR/boardctl-darwin-arm64" .
# macOS amd64 (Intel)
GOOS=darwin GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o "$BIN_DIR/boardctl-darwin-amd64" .

chmod +x "$BIN_DIR/boardctl-darwin-arm64" "$BIN_DIR/boardctl-darwin-amd64"
echo "Build completed in $BIN_DIR"
