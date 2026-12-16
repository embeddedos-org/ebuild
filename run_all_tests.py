#!/usr/bin/env python3
import sys
import subprocess
from pathlib import Path

def main():
    print("=== Running all production-ready tests via pytest ===")
    # This interpreter's pytest, from the repository root: a bare "pytest" is
    # not on PATH when a virtualenv is not activated, or belongs to another
    # Python, and the test paths only exist relative to the root.
    result = subprocess.run([sys.executable, "-m", "pytest", "tests/unit", "tests/functional", "tests/ebuild", "tests/performance", "tests/simulation", "-v"], cwd=Path(__file__).resolve().parent)
    sys.exit(result.returncode)

if __name__ == "__main__":
    main()
