# Aemeath justfile (https://github.com/casey/just)
# Mirror of the most common commands.  Install with `cargo install just`
# or `apt install just`; see README §1.2.

set dotenv-load

# Dev install (editable + dev extras)
install:
    pip install -e ".[dev]"

# Run the pet
run:
    aemeath

# Run the pet (equivalent, useful when aemeath entry-point not on PATH)
run-py:
    python -m aemeath.main

# Run all tests (CI parity)
test:
    pytest

# Run tests with Qt offscreen (sandboxed / CI friendly)
test-qt:
    QT_QPA_PLATFORM=offscreen pytest

# Run a specific test file in isolation
test-one FILE:
    QT_QPA_PLATFORM=offscreen pytest {{FILE}} -q

# Format imports
fmt:
    python -m isort src tests

# Lint
lint:
    python -m flake8 src tests

# Build a wheel + sdist under dist/
build:
    bash packaging/build.sh

# Clean build artifacts
clean:
    rm -rf build/ dist/ *.egg-info src/*.egg-info
    find . -type d -name __pycache__ -exec rm -rf {} +

# Show help (default recipe)
default:
    @just --list
