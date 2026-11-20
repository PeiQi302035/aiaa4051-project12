#!/usr/bin/env python3
"""Start/status/stop only this project's loopback model service."""
import argparse
import json
import os
import signal
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "configs/local_mlx_server.json").read_text())
PID_FILE = ROOT / "logs/mlx_server.pid"


def health():
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{CONFIG['port']}/health", timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "status", "stop"])
    args = parser.parse_args()
    current = health()
    if args.action == "status":
        print(json.dumps(current or {"ready": False}, indent=2))
        return
    if args.action == "stop":
        if current and PID_FILE.exists() and current.get("pid") == int(PID_FILE.read_text()) and current.get("model") == CONFIG["model_id"]:
            os.kill(current["pid"], signal.SIGTERM)
            print("Stopped this project's MLX server")
        else:
            raise SystemExit("No matching project server found; no processes changed")
        return
    if current:
        print(json.dumps({"already_running": True, **current}, indent=2))
        return
    if PID_FILE.exists():
        pid = int(PID_FILE.read_text())
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            pass
        else:
            raise SystemExit("A recorded server process is still starting or unresponsive; inspect its log before starting another")
    with (ROOT / "logs/mlx_server.log").open("a") as log:
        process = subprocess.Popen([str(ROOT / ".venv-mlx/bin/python"), "-u", str(ROOT / "scripts/serve_mlx.py")], cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
    PID_FILE.write_text(str(process.pid) + "\n")
    print(json.dumps({"starting_pid": process.pid, "log": "logs/mlx_server.log"}))


if __name__ == "__main__":
    main()
