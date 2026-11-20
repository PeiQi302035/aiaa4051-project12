#!/usr/bin/env python3
"""Download the pinned public MLX quantization and record its provenance, without account credentials."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, sha256, write_json


def main():
    from huggingface_hub import snapshot_download
    config = json.loads((ROOT / "configs/local_mlx_server.json").read_text())
    target = ROOT / config["model_path"]
    snapshot_download(config["model_id"], revision=config["revision"], local_dir=target, token=False,
                      allow_patterns=["*.json", "*.safetensors", "*.txt", "README.md"], max_workers=2)
    downloaded = json.loads((target / "config.json").read_text())
    assert downloaded["quantization"]["bits"] == config["quantization_bits"]
    assert downloaded["quantization"]["group_size"] == config["quantization_group_size"]
    write_json(ROOT / "models/quantized_model_manifest.json", {
        "model_id": config["model_id"], "base_model": config["base_model"],
        "revision": config["revision"], "quantization": downloaded["quantization"], "recorded_at": now(),
        "files": [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha256(p)}
                  for p in sorted(target.iterdir()) if p.is_file()],
    })
    print(f"Ready: {config['model_id']} @ {config['revision']}")


if __name__ == "__main__":
    main()
