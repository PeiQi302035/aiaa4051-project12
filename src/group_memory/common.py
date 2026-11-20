from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "vendor" / "GroupMemBench"
DOMAINS = ("Finance", "Technology", "Healthcare", "Manufacturing")
QUESTION_TYPES = (
    "abstention", "knowledge_update", "multi_hop", "temporal",
    "term_ambiguity", "user_implicit",
)


def now() -> str:
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def upstream_commit() -> str:
    return subprocess.check_output(
        ["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], text=True,
    ).strip()


def official_modules():
    """Reuse the official loader, formatter and BM25 tokenizer without editing vendor/."""
    if str(UPSTREAM) not in sys.path:
        sys.path.insert(0, str(UPSTREAM))
    from baselines.rag_common import eval_lib
    from baselines.bm25.eval_benchmark import tokenize
    return eval_lib, tokenize


def conversation_path(domain: str) -> Path:
    if domain not in DOMAINS:
        raise ValueError(f"Unknown domain: {domain}")
    return ROOT / "data" / "raw" / "conversations" / domain / f"synthetic_domain_channels_rolevariants_{domain}.json"


def questions_for(domain: str) -> list[dict]:
    questions = []
    for question_type in QUESTION_TYPES:
        path = ROOT / "data" / "raw" / "questions" / domain / f"{question_type}.jsonl"
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            question = json.loads(line)
            question.update(domain=domain, question_type=question_type)
            # Original IDs repeat across domains; preserve them and add a composite ID.
            question["uid"] = f"{domain}/{question_type}/{question['id']}"
            questions.append(question)
    return questions


def search_query(question: dict) -> str:
    # Match the official run_qa query construction. No gold answer or type label.
    asker = question.get("asking_user_id") or ""
    return f"{asker} {question['question']}" if asker else question["question"]


def select_questions(domain: str, split: str, limit: int) -> list[dict]:
    manifest = json.loads((ROOT / "data/splits/split_ids.json").read_text())
    if manifest["upstream_commit"] != upstream_commit():
        raise ValueError("Upstream version changed; inspect data and regenerate split manifests.")
    ids = set(manifest["splits"][split])
    pools = {t: [] for t in QUESTION_TYPES}
    for question in questions_for(domain):
        if question["uid"] in ids:
            pools[question["question_type"]].append(question)
    # Round-robin across types makes a small development smoke test cover all six types.
    result = []
    for index in range(max((len(p) for p in pools.values()), default=0)):
        for pool in pools.values():
            if index < len(pool):
                result.append(pool[index])
    return result[:limit] if limit else result
