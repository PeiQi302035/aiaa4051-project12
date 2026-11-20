#!/usr/bin/env python3
"""Loopback-only, serialized MLX inference with per-request time and memory measurements."""
from __future__ import annotations

import importlib.metadata
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import mlx.core as mx
import psutil
from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "configs/local_mlx_server.json").read_text())
LOCK = threading.Lock()
MODEL = TOKENIZER = None
LOAD_METRICS = {}
PROCESS = psutil.Process()


class MemorySample:
    def __init__(self):
        self.stop = threading.Event()
        self.peak_rss = 0
        self.min_available = psutil.virtual_memory().available
        self.thread = threading.Thread(target=self.run, daemon=True)

    def sample(self):
        self.peak_rss = max(self.peak_rss, PROCESS.memory_info().rss)
        self.min_available = min(self.min_available, psutil.virtual_memory().available)

    def run(self):
        while not self.stop.wait(CONFIG["memory_sampling_interval_seconds"]):
            self.sample()

    def __enter__(self):
        self.sample()
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.sample()
        self.stop.set()
        self.thread.join()


def generate(request):
    if request.get("model") != CONFIG["model_id"]:
        raise ValueError("Requested model is not served here")
    if request.get("stream"):
        raise ValueError("This measurement endpoint accepts non-streaming requests only")
    messages = request.get("messages", [])
    if not messages or any(m.get("role") not in {"system", "user", "assistant"} or not isinstance(m.get("content"), str) for m in messages):
        raise ValueError("Expected nonempty text chat messages")
    requested_thinking = request.get("chat_template_kwargs", {}).get("enable_thinking", False)
    if requested_thinking:
        raise ValueError("The fixed pilot uses non-thinking mode")
    max_tokens = int(request.get("max_tokens", 512))
    if not 0 < max_tokens <= CONFIG["max_output_tokens"]:
        raise ValueError("Output budget outside the configured limit")
    with LOCK:
        mx.synchronize()
        # Fresh KV and no cross-question prompt reuse make both retrieval conditions comparable.
        mx.clear_cache()
        mx.reset_peak_memory()
        seed = int(request.get("seed", 42))
        mx.random.seed(seed)
        started = time.perf_counter()
        prompt = TOKENIZER.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, enable_thinking=False)
        if len(prompt) + max_tokens > CONFIG["max_context_tokens"]:
            raise ValueError("Input plus output exceeds the context limit; no silent truncation performed")
        fragments, first_token, last = [], None, None
        rss_before = PROCESS.memory_info().rss
        with MemorySample() as memory:
            for response in stream_generate(
                MODEL, TOKENIZER, prompt=prompt, max_tokens=max_tokens,
                sampler=make_sampler(temp=float(request.get("temperature", 0.2))),
                prefill_step_size=CONFIG["prefill_step_size"],
            ):
                if first_token is None:
                    first_token = time.perf_counter() - started
                fragments.append(response.text)
                last = response
            mx.synchronize()
        if last is None:
            raise RuntimeError("The model produced no generation event")
        metrics = {
            "generation_wall_seconds": time.perf_counter() - started,
            "time_to_first_token_seconds": first_token,
            "process_rss_before_bytes": rss_before,
            "process_rss_after_bytes": PROCESS.memory_info().rss,
            "sampled_peak_process_rss_bytes": memory.peak_rss,
            "mlx_peak_allocated_bytes": mx.get_peak_memory(),
            "mlx_active_bytes_after": mx.get_active_memory(),
            "mlx_cache_bytes_after": mx.get_cache_memory(),
            "min_system_available_bytes": memory.min_available,
            "memory_sampling_interval_seconds": CONFIG["memory_sampling_interval_seconds"],
            "prompt_tokens_per_second": last.prompt_tps,
            "generation_tokens_per_second": last.generation_tps,
            "seed": seed,
        }
        output = {
            "id": "chatcmpl-" + uuid.uuid4().hex, "object": "chat.completion", "created": int(time.time()),
            "model": CONFIG["model_id"],
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "".join(fragments)}, "finish_reason": last.finish_reason or "stop"}],
            "usage": {"prompt_tokens": len(prompt), "completion_tokens": last.generation_tokens, "total_tokens": len(prompt) + last.generation_tokens},
            "x_metrics": metrics,
        }
        # Only numeric metadata, never prompts, answers, credentials or account information.
        with (ROOT / "logs/mlx_requests.jsonl").open("a") as log:
            log.write(json.dumps({"id": output["id"], "time": int(time.time()), "usage": output["usage"], "metrics": metrics}) + "\n")
        return output


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        raw = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/v1/models":
            return self.reply(200, {"object": "list", "data": [{"id": CONFIG["model_id"], "object": "model", "owned_by": "local"}]})
        if self.path == "/health":
            return self.reply(200, {"ready": MODEL is not None, "pid": os.getpid(), "model": CONFIG["model_id"], "revision": CONFIG["revision"], "load_metrics": LOAD_METRICS})
        self.reply(404, {"error": {"message": "Unknown endpoint"}})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.reply(404, {"error": {"message": "Unknown endpoint"}})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1024 * 1024:
                raise ValueError("Invalid request size")
            output = generate(json.loads(self.rfile.read(size)))
            self.reply(200, output)
        except ValueError as error:
            self.reply(400, {"error": {"message": str(error), "type": "invalid_request"}})
        except Exception as error:
            print(f"Inference failed: {type(error).__name__}", flush=True)
            self.reply(500, {"error": {"message": type(error).__name__}})

    def log_message(self, fmt, *args):
        print(self.log_date_time_string(), fmt % args, flush=True)


def main():
    global MODEL, TOKENIZER, LOAD_METRICS
    if CONFIG["host"] != "127.0.0.1":
        raise ValueError("This local development service must bind to loopback")
    server = ThreadingHTTPServer((CONFIG["host"], CONFIG["port"]), Handler)
    mx.set_memory_limit(CONFIG["memory_limit_gib"] * 1024**3)
    mx.set_cache_limit(CONFIG["cache_limit_mib"] * 1024**2)
    started = time.perf_counter()
    mx.reset_peak_memory()
    with MemorySample() as memory:
        MODEL, TOKENIZER = load(str(ROOT / CONFIG["model_path"]), trust_remote_code=False)
        mx.eval(MODEL.parameters())
        mx.synchronize()
    LOAD_METRICS = {
        "load_seconds": time.perf_counter() - started,
        "sampled_peak_process_rss_bytes": memory.peak_rss,
        "mlx_peak_allocated_bytes": mx.get_peak_memory(),
        "mlx_active_bytes": mx.get_active_memory(),
        "pid": os.getpid(), "config": CONFIG,
        "packages": {name: importlib.metadata.version(name) for name in ["mlx", "mlx-lm", "transformers", "psutil"]},
    }
    (ROOT / "reports/mlx_server_load.json").write_text(json.dumps(LOAD_METRICS, indent=2) + "\n")
    print(json.dumps({"ready": True, "model": CONFIG["model_id"], "pid": os.getpid(), "load_metrics": LOAD_METRICS}), flush=True)
    server.serve_forever(poll_interval=0.25)


if __name__ == "__main__":
    main()
