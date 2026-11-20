#!/usr/bin/env python3
"""Download only the small public embedding model, pinning its exact upstream revision."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, sha256, write_json


def main():
    from huggingface_hub import HfApi, snapshot_download

    config_path = ROOT / "configs/baseline.json"
    config = json.loads(config_path.read_text())
    embedding = config["embedding"]
    revision = embedding["revision"] or HfApi().model_info(embedding["model_id"], token=False).sha
    target = ROOT / embedding["local_dir"]
    snapshot_download(
        repo_id=embedding["model_id"], revision=revision, local_dir=target, token=False,
        allow_patterns=["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.txt"],
        max_workers=2,
    )
    for name in ["config.json", "model.safetensors", "tokenizer_config.json", "vocab.txt"]:
        if not (target / name).is_file():
            raise FileNotFoundError(f"Incomplete download: {target / name}")
    embedding["revision"] = revision
    write_json(config_path, config)
    write_json(ROOT / "models/embedding_manifest.json", {
        "model_id": embedding["model_id"], "revision": revision, "downloaded_at": now(),
        "files": [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha256(p)} for p in sorted(target.iterdir()) if p.is_file()],
    })
    print(f"Ready: {embedding['model_id']} @ {revision}")


if __name__ == "__main__":
    main()
