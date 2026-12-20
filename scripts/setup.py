"""Set up the repository with the selected Python interpreter on Windows or Linux."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--collect", action="store_true", help="Also collect registered PDF snapshots"
    )
    options = parser.parse_args()
    if not (3, 11) <= sys.version_info[:2] < (3, 15):
        sys.exit("Use Python 3.11 through 3.14. Python 3.12 is recommended.")
    if not PYTHON.exists():
        if ENV.exists() and any(ENV.iterdir()):
            sys.exit("Existing .venv is incomplete. Move it aside before setup.")
        run(sys.executable, "-m", "venv", str(ENV))
    run(
        PYTHON,
        "-c",
        "import sys; sys.exit(0 if (3,11)<=sys.version_info[:2]<(3,15) else 'Incompatible .venv')",
    )
    run(PYTHON, "-m", "pip", "install", "--only-binary=:all:", "-r", "requirements-dev.txt")
    run(PYTHON, "-m", "pip", "check")
    run(PYTHON, "-m", "bankassist", "catalog")
    run(PYTHON, "-m", "pytest", "-q")
    if options.collect:
        run(PYTHON, "-m", "bankassist", "collect")
    print("Ready. Start the local API with", PYTHON.relative_to(ROOT), "-m bankassist serve")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
