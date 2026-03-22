#!/usr/bin/env bash
# build_cli.sh - Build TypeScript CLI for EMR Gossip Network
# Usage: ./build_cli.sh

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI_DIR="$PROJECT_ROOT/cli"
DIST_DIR="$CLI_DIR/dist"

echo "========================================"
echo "EMR Gossip Network - CLI Build Script"
echo "========================================"

# Check Node.js installation
echo ""
echo "[1/4] Checking Node.js..."
if ! command -v node &> /dev/null; then
    echo "  ERROR: Node.js is not installed or not in PATH"
    exit 1
fi
NODE_VERSION=$(node --version)
echo "  Node.js version: $NODE_VERSION"

# Check npm installation
echo "[2/4] Checking npm..."
if ! command -v npm &> /dev/null; then
    echo "  ERROR: npm is not installed or not in PATH"
    exit 1
fi
NPM_VERSION=$(npm --version)
echo "  npm version: $NPM_VERSION"

# Install CLI dependencies if node_modules doesn't exist
echo "[3/4] Installing CLI dependencies..."
cd "$CLI_DIR"
if [ ! -d "node_modules" ]; then
    echo "  Running npm install..."
    npm install
    echo "  Dependencies installed successfully"
else
    echo "  node_modules already exists, skipping install"
fi

# Build TypeScript
echo ""
echo "[4/4] Building TypeScript..."
npm run build

# Verify dist output
if [ -f "$DIST_DIR/index.js" ]; then
    FILE_SIZE=$(du -h "$DIST_DIR/index.js" | cut -f1)
    echo "  Build successful!"
    echo "  Output: $DIST_DIR/index.js"
    echo "  Size: $FILE_SIZE"
else
    echo "  ERROR: Build output not found at $DIST_DIR/index.js"
    exit 1
fi

cd "$PROJECT_ROOT"

echo ""
echo "========================================"
echo "Build completed successfully!"
echo "========================================"
echo ""
echo "Next steps:"
echo "  1. Run CLI: node cli/dist/index.js --help"
echo "  2. Or use run.sh: ./run.sh --help"