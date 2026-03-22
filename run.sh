#!/usr/bin/env bash
# run.sh - Run EMR Gossip Network CLI
# Usage: ./run.sh [arguments]

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI_DIST="$PROJECT_ROOT/cli/dist/index.js"

# Check if CLI is built
if [ ! -f "$CLI_DIST" ]; then
    echo "CLI not built yet. Building now..."
    "$PROJECT_ROOT/build_cli.sh"
fi

# Check Python environment
echo "[ENV] Checking Python..."
if ! command -v python &> /dev/null; then
    echo "  ERROR: Python is not installed or not in PATH"
    echo "  Please install Python 3.8+ and run: pip install -r requirements.txt"
    exit 1
fi
PYTHON_VERSION=$(python --version 2>&1)
echo "  $PYTHON_VERSION"

# Check if Python dependencies are installed
echo "[ENV] Checking Python dependencies..."
if ! python -c "import networkx, pandas, rich" 2>/dev/null; then
    echo "  WARNING: Some Python dependencies may be missing"
    echo "  Run: pip install -r requirements.txt"
fi

# Run CLI with arguments
echo ""
if [ $# -eq 0 ]; then
    # No arguments, show help
    node "$CLI_DIST" --help
else
    node "$CLI_DIST" "$@"
fi