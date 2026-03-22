# Makefile for EMR Gossip Network
# Usage: make [target]

.PHONY: help build build-cli clean test test-python test-cli lint install run analyze report graph

# Default target
help:
	@echo "EMR Gossip Network - Makefile"
	@echo ""
	@echo "Available targets:"
	@echo "  install       Install all dependencies (Python + Node.js)"
	@echo "  build         Build TypeScript CLI"
	@echo "  build-cli     Alias for build"
	@echo "  clean         Clean build artifacts and cache"
	@echo "  test          Run all tests (Python + CLI)"
	@echo "  test-python   Run Python unit tests"
	@echo "  test-cli      Run TypeScript CLI tests"
	@echo "  lint          Run code linting"
	@echo "  run           Run CLI with arguments (e.g., make run ARGS=\"--help\")"
	@echo "  analyze       Analyze sample data (e.g., make analyze)"
	@echo "  report        Generate HTML report (e.g., make report)"
	@echo "  graph         Export patient relationship graph"
	@echo ""
	@echo "Examples:"
	@echo "  make install"
	@echo "  make build"
	@echo "  make analyze INPUT=data/sample_patients.csv"
	@echo "  make report INPUT=data/sample_patients.csv OUTPUT=report.html"

# Install all dependencies
install:
	@echo "Installing Python dependencies..."
	@pip install -r requirements.txt
	@echo ""
	@echo "Installing Node.js dependencies..."
	@cd cli && npm install
	@echo ""
	@echo "Build CLI..."
	@$(MAKE) build

# Build TypeScript CLI
build: build-cli

build-cli:
	@echo "Building TypeScript CLI..."
	@cd cli && npm run build
	@echo "Build complete!"

# Clean build artifacts
clean:
	@echo "Cleaning build artifacts..."
	@rm -rf cli/dist
	@rm -rf __pycache__ src/__pycache__ src/*/__pycache__
	@rm -rf .pytest_cache .ruff_cache .mypy_cache
	@rm -rf *.pyc *.pyo
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@echo "Clean complete!"

# Run all tests
test: test-python test-cli

# Run Python unit tests
test-python:
	@echo "Running Python tests..."
	@python -m pytest tests/ -v

# Run TypeScript CLI tests
test-cli:
	@echo "Running CLI tests..."
	@cd cli && npm test

# Run code linting
lint:
	@echo "Running Python lint..."
	@python -m ruff check src/ || true
	@echo ""
	@echo "Running TypeScript lint..."
	@cd cli && npx tsc --noEmit || true

# Run CLI with arguments
# Usage: make run ARGS="--help"
run:
	@./run.sh $(ARGS)

# Analyze EMR data
# Usage: make analyze INPUT=data/sample_patients.csv
analyze:
	@./run.sh analyze $(INPUT)

# Generate HTML report
# Usage: make report INPUT=data/sample_patients.csv OUTPUT=report.html
report:
	@./run.sh analyze $(INPUT) --output $(OUTPUT) --format html

# Export patient relationship graph
# Usage: make graph INPUT=data/sample_patients.csv EXPORT=graph.gexf
graph:
	@./run.sh graph --input $(INPUT) --export $(EXPORT)