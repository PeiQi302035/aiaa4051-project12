#!/usr/bin/env python3
"""Write a credentials-free local environment and model readiness report."""
import importlib.metadata as metadata
import json
import platform
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, upstream_commit, write_json


def main():
    packages = {}
    for name in ["numpy", "rank-bm25", "tqdm", "openai", "torch", "transformers", "huggingface-hub", "safetensors"]:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    torch_info = {"cuda_available": False, "mps_available": False}
    if packages["torch"]:
        import torch
        torch_info.update(cuda_available=torch.cuda.is_available(), mps_available=torch.backends.mps.is_available())
        if torch.cuda.is_available():
            torch_info["cuda_devices"] = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    memory_bytes = None
    if sys.platform == "darwin":
        memory_bytes = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True))
    config = json.loads((ROOT / "configs/baseline.json").read_text())
    model = ROOT / config["embedding"]["local_dir"]
    endpoint = config["qa"]["base_url"]
    qa = {"endpoint": endpoint, "reachable": False, "served_models": [], "check": "GET /models only; no inference"}
    try:
        # A system HTTP proxy must not turn a localhost check into an external request.
        handlers = [urllib.request.ProxyHandler({})] if urlparse(endpoint).hostname in {"localhost", "127.0.0.1", "::1"} else []
        opener = urllib.request.build_opener(*handlers)
        with opener.open(endpoint.rstrip("/") + "/models", timeout=2) as response:
            qa["http_status"] = response.status
            qa["content_type"] = response.headers.get("Content-Type", "")
            try:
                models = json.load(response).get("data")
            except (ValueError, AttributeError):
                models = None
            if isinstance(models, list) and all(isinstance(m, dict) and "id" in m for m in models):
                qa.update(reachable=True, served_models=[m["id"] for m in models])
            else:
                qa["error"] = "Endpoint did not return an OpenAI-compatible JSON model list."
    except (OSError, urllib.error.URLError, ValueError) as error:
        qa["error"] = str(error)
    cache = Path.home() / ".cache/huggingface/hub/models--Qwen--Qwen3-8B/snapshots"
    cached_files = list(cache.glob("*/*")) if cache.exists() else []
    qa["cached_qwen3_8b_has_weights"] = any(p.suffix in (".safetensors", ".bin", ".gguf") for p in cached_files)
    report = {
        "checked_at": now(), "python": sys.version, "python_executable": sys.executable,
        "platform": platform.platform(), "architecture": platform.machine(),
        "memory_gib": memory_bytes / 1024**3 if memory_bytes else None,
        "project_disk_free_gib": round(shutil.disk_usage(ROOT).free / 1024**3, 2),
        "packages": packages, "torch": torch_info, "upstream_commit": upstream_commit(),
        "embedding_model": {
            "model_id": config["embedding"]["model_id"], "revision": config["embedding"]["revision"],
            "weights_present": (model / "model.safetensors").exists(),
        },
        "qa": qa,
        "readiness": {
            "bm25_retrieval_dependencies": all(packages[n] for n in ["numpy", "rank-bm25", "tqdm", "openai"]),
            "dense_retrieval_dependencies_and_weights": all(packages.values()) and (model / "model.safetensors").exists(),
            "full_qa_and_judge": qa["reachable"] and all(config["qa"][n] in qa["served_models"] for n in ["agent_model", "judge_model"]),
        },
    }
    write_json(ROOT / "reports/environment.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
