# Aemeath justfile (https://github.com/casey/just)
set dotenv-load

# Run all tests
test:
    pytest

# Run tests with Qt offscreen
test-qt:
    QT_QPA_PLATFORM=offscreen pytest

# Format imports
fmt:
    python -m isort src tests

# Lint
lint:
    python -m flake8 src tests

# Dev install
install:
    pip install -e ".[dev]"

# Run the pet
run:
    python -m src.main
