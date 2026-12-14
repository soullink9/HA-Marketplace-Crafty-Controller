#!/usr/bin/env bash
# Every check a change must pass, in one place, so the Gitea and GitHub workflows run the same code:
#   scripts/check.sh lint    ruff (lint and format), installed from requirements-ci.txt by hash
#   scripts/check.sh tests   the tests (pytest, with a real Home Assistant from requirements_test.txt), the strict
#                            type check (mypy, settings in pyproject.toml), then build dist/crafty_controller.zip and
#                            check it installs
#   scripts/check.sh         both
# It installs what it needs with the Python it runs with (a fresh CI job). On your own machine, use a virtual
# environment (CONTRIBUTING.md shows how) so nothing lands in your system Python.
set -euo pipefail
cd "$(dirname "$0")/.."

# pip checks PyPI for a newer pip on every run; that's a request nothing here needs.
export PIP_DISABLE_PIP_VERSION_CHECK=1

lint() {
  python -m pip install --quiet --require-hashes --only-binary=:all: -r requirements-ci.txt
  ruff check
  ruff format --check
}

tests() {
  python -m pip install --quiet -r requirements_test.txt
  python -m pytest -p no:cacheprovider
  python -m mypy
  python scripts/build_package.py
}

case "${1:-all}" in
  lint) lint ;;
  tests) tests ;;
  all) lint && tests ;;
  *)
    echo "usage: scripts/check.sh [lint|tests|all]" >&2
    exit 2
    ;;
esac
