from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np
from rank_bm25 import BM25Okapi

from .common import official_modules, sha256, write_json


class BM25Retriever:
    def __init__(self, messages: list[dict]):
        official, self.tokenize = official_modules()
        self.index = BM25Okapi([self.tokenize(official.message_index_text(m)) for m in messages])

    def retrieve(self, query: str, k: int) -> list[tuple[int, float]]:
        tokens = self.tokenize(query)
        if not tokens:
            return []
        scores = self.index.get_scores(tokens)
        # Stable ties match sorted(..., reverse=True) in the official baseline.
        order = np.argsort(-scores, kind="stable")[:k]
        return [(int(i), float(scores[i])) for i in order]


class E5Encoder:
    def __init__(self, config: dict, model_path: Path):
        import torch
        from transformers import AutoModel, AutoTokenizer

        if not (model_path / "model.safetensors").exists():
            raise FileNotFoundError("Embedding model missing. Run scripts/download_embedding.py first.")
        self.torch = torch
        requested = config["device"]
        if requested == "auto":
            requested = "cuda" if torch.cuda.is_available() else (
                "mps" if torch.backends.mps.is_available() else "cpu"
            )
        self.device = requested
        self.config = config
        self.tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
        self.model = AutoModel.from_pretrained(model_path, local_files_only=True).to(self.device).eval()
        self.dimension = int(self.model.config.hidden_size)

    def encode(self, texts: Sequence[str], *, query: bool = False, progress: bool = False) -> np.ndarray:
        from tqdm.auto import tqdm

        prefix = self.config["query_prefix"] if query else self.config["passage_prefix"]
        batch_size = self.config["batch_size"]
        batches = range(0, len(texts), batch_size)
        if progress:
            batches = tqdm(batches, desc="E5 indexing", unit="batch")
        output = []
        with self.torch.inference_mode():
            for start in batches:
                inputs = self.tokenizer(
                    [prefix + (t or " ") for t in texts[start:start + batch_size]],
                    padding=True, truncation=True, max_length=self.config["max_length"],
                    return_tensors="pt",
                ).to(self.device)
                hidden = self.model(**inputs).last_hidden_state
                mask = inputs["attention_mask"].unsqueeze(-1).bool()
                # E5 model-card recipe: attention-mask mean pooling, then L2 normalization.
                pooled = hidden.masked_fill(~mask, 0.0).sum(1) / mask.sum(1).clamp(min=1)
                pooled = self.torch.nn.functional.normalize(pooled, p=2, dim=1)
                output.append(pooled.float().cpu().numpy())
        return np.concatenate(output) if output else np.empty((0, self.dimension), dtype=np.float32)


class DenseRetriever:
    def __init__(self, messages: list[dict], encoder: E5Encoder, source: Path, store: Path):
        official, _ = official_modules()
        self.encoder = encoder
        self.cache_hit = False
        cfg = encoder.config
        expected = {
            "source_sha256": sha256(source),
            "message_count": len(messages),
            "model_id": cfg["model_id"],
            "model_revision": cfg["revision"],
            "dimension": encoder.dimension,
            "max_length": cfg["max_length"],
            "query_prefix": cfg["query_prefix"],
            "passage_prefix": cfg["passage_prefix"],
            "pooling": cfg["pooling"],
            "normalize": cfg["normalize"],
            "indexed_field": "content_only",
            "device": encoder.device,
        }
        store.mkdir(parents=True, exist_ok=True)
        meta_path, array_path = store / "manifest.json", store / "embeddings.npy"
        if meta_path.exists() and array_path.exists() and json.loads(meta_path.read_text()) == expected:
            array = np.load(array_path, allow_pickle=False)
            if array.shape == (len(messages), encoder.dimension) and np.isfinite(array).all():
                self.vectors, self.cache_hit = array, True
                return
        self.vectors = encoder.encode([official.message_index_text(m) for m in messages], progress=True)
        if not np.isfinite(self.vectors).all():
            raise ValueError("Embedding matrix contains non-finite values.")
        np.save(array_path, self.vectors)
        write_json(meta_path, expected)

    def retrieve(self, query: str, k: int) -> list[tuple[int, float]]:
        if not query.strip():
            return []
        vector = self.encoder.encode([query], query=True)[0]
        scores = self.vectors @ vector
        order = np.argsort(-scores, kind="stable")[:k]
        return [(int(i), float(scores[i])) for i in order]
