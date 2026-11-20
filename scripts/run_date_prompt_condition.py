#!/usr/bin/env python3
"""Run the frozen QA protocol with a replacement answering system prompt."""
import argparse
import json
from pathlib import Path
import sys

import run_soft_qa
from group_memory.common import UPSTREAM, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--variant", required=True)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    manifest = json.loads((run / "run_manifest.json").read_text())
    baseline_reference = Path(manifest["baseline_reference"])
    if any(baseline_reference.glob("qa_*/*.jsonl")):
        raise ValueError("Use a metadata-only baseline reference for a changed answer prompt.")
    prompt_root = run / "frozen_prompt_root"
    judge_relative = Path("prompts/hipporag_judge_system.txt")
    if sha256(prompt_root / judge_relative) != sha256(UPSTREAM / judge_relative):
        raise ValueError("The prompt comparison must use the original judge prompt.")
    run_soft_qa.UPSTREAM = prompt_root
    sys.argv = [sys.argv[0], "--run-dir", str(run), "--variant", args.variant]
    run_soft_qa.main()


if __name__ == "__main__":
    main()
