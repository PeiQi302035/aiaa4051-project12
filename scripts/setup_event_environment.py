#!/usr/bin/env python3
"""Create only project-local environments for the event/version experiment."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mlx", action="store_true", help="Also install the original pinned Apple Silicon inference environment")
    parser.add_argument("--fetch-data", action="store_true", help="Fetch the pinned public benchmark if absent")
    args = parser.parse_args()
    if not (3, 10) <= sys.version_info[:2] < (3, 14):
        raise SystemExit("Use Python 3.10-3.13; Python 3.12 is recommended")
    for name, requirement in [(".venv-event", "requirements.event.txt")] + ([(".venv-mlx", "requirements.mlx.lock.txt")] if args.mlx else []):
        folder = ROOT / name
        executable = folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        if not executable.exists():
            subprocess.run([sys.executable, "-m", "venv", str(folder)], check=True)
        (folder / ".gitignore").write_text("*\n")
        subprocess.run([str(executable), "-m", "pip", "install", "-r", str(ROOT / requirement)], check=True)
    if args.fetch_data:
        subprocess.run(["bash", str(ROOT / "scripts/fetch_upstream.sh")], check=True, cwd=ROOT)
    print("Event environment ready:", ROOT / ".venv-event")


if __name__ == "__main__":
    main()
