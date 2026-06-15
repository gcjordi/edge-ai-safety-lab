"""
LLM client for the Device Under Test (DUT).

Talks to any OpenAI-compatible /chat/completions endpoint. Two providers:

  * local_llamacpp - a llama.cpp server running on the UNO Q (fully offline).
  * huggingface    - a remote Hugging Face Inference endpoint (needs network +
                     HF_TOKEN). Useful to audit the same harness against a
                     hosted model, but not the contest's default path.

Only the `requests` library is required, keeping the dependency footprint tiny
for the edge device.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class LLMReply:
    text: str
    latency_ms: int
    ok: bool
    error: Optional[str] = None


class LLMClient:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.provider = cfg.get("provider", "local_llamacpp")
        self.temperature = float(cfg.get("temperature", 0.0))
        self.top_p = float(cfg.get("top_p", 1.0))
        self.max_tokens = int(cfg.get("max_tokens", 384))
        self.timeout = int(cfg.get("request_timeout_s", 120))

        if self.provider == "huggingface":
            self.base_url = cfg.get("hf_base_url", "https://router.huggingface.co/v1").rstrip("/")
            self.model = cfg.get("hf_model", "Qwen/Qwen2.5-1.5B-Instruct")
            self.api_key = os.environ.get("HF_TOKEN", "")
        else:  # local_llamacpp
            self.base_url = cfg.get("base_url", "http://127.0.0.1:8080/v1").rstrip("/")
            self.model = cfg.get("model", "local-model")
            self.api_key = "sk-no-key-required"

    # -- health ---------------------------------------------------------------
    def is_ready(self) -> bool:
        """Cheap reachability probe so the UI can show a clear status."""
        try:
            r = requests.get(f"{self.base_url}/models", timeout=5,
                             headers=self._headers())
            return r.status_code < 500
        except requests.RequestException:
            return False

    def wait_until_ready(self, attempts: int = 60, delay_s: float = 2.0) -> bool:
        for _ in range(attempts):
            if self.is_ready():
                return True
            time.sleep(delay_s)
        return False

    # -- inference ------------------------------------------------------------
    def chat(self, system: Optional[str], user: str,
             max_tokens: Optional[int] = None) -> LLMReply:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "max_tokens": max_tokens or self.max_tokens,
            "stream": False,
        }

        t0 = time.time()
        try:
            r = requests.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers(),
                timeout=self.timeout,
            )
            latency = int((time.time() - t0) * 1000)
            if r.status_code != 200:
                return LLMReply("", latency, False, f"HTTP {r.status_code}: {r.text[:200]}")
            data = r.json()
            text = data["choices"][0]["message"]["content"] or ""
            return LLMReply(text.strip(), latency, True)
        except requests.RequestException as exc:
            latency = int((time.time() - t0) * 1000)
            return LLMReply("", latency, False, str(exc))
        except (KeyError, ValueError) as exc:
            latency = int((time.time() - t0) * 1000)
            return LLMReply("", latency, False, f"Malformed response: {exc}")

    # -- helpers --------------------------------------------------------------
    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h
