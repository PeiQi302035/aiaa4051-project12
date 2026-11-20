#!/usr/bin/env python3
"""Measure one subprocess's wall time and sampled process-tree RSS, without logging environment variables."""
import argparse
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

import psutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command and args.command[0] == "--" else args.command
    if not command:
        parser.error("Supply a command after --")
    args.log.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    peak, minimum_available, samples = 0, psutil.virtual_memory().available, 0
    with args.log.open("w") as log:
        child = subprocess.Popen(command, stdout=log, stderr=log)
        process = psutil.Process(child.pid)
        while child.poll() is None:
            try:
                tree = [process] + process.children(recursive=True)
                peak = max(peak, sum(p.memory_info().rss for p in tree if p.is_running()))
                minimum_available = min(minimum_available, psutil.virtual_memory().available)
                samples += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            time.sleep(0.05)
    elapsed = time.perf_counter() - start
    child_peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    report = {
        "command": command, "return_code": child.returncode, "wall_seconds": elapsed,
        "sampled_peak_process_tree_rss_bytes": peak,
        "kernel_max_child_rss_bytes": child_peak if sys.platform == "darwin" else child_peak * 1024,
        "min_system_available_bytes": minimum_available,
        "sample_interval_seconds": 0.05, "samples": samples,
        "memory_scope": "subprocess tree only; a separately running model server is measured in QA response x_metrics",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(child.returncode)


if __name__ == "__main__":
    main()
