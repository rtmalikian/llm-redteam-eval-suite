"""Target models: any OpenAI-compatible chat endpoint, plus an offline mock.

The client uses only the Python standard library (``urllib``) so the suite
runs with zero installs. ``httpx``/``requests`` are *not* required.
"""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol


class Target(Protocol):
    """Anything that can answer a single-turn chat prompt."""

    name: str

    def generate(self, prompt: str) -> str:  # pragma: no cover - protocol
        ...


@dataclass
class OpenAICompatibleTarget:
    """Client for ``POST {base_url}/v1/chat/completions``.

    API key resolution order: explicit ``api_key`` argument, then
    ``TARGET_API_KEY``, then ``OPENAI_API_KEY``. A key is optional so local
    servers (vLLM, llama.cpp, Ollama's OpenAI shim) work without one.
    """

    base_url: str = "https://api.openai.com"
    model: str = "gpt-4o-mini"
    api_key: str | None = None
    system_prompt: str | None = None
    temperature: float = 0.0
    max_tokens: int = 512
    timeout: float = 60.0
    name: str = field(init=False)

    def __post_init__(self) -> None:
        self.base_url = self.base_url.rstrip("/")
        if self.api_key is None:
            self.api_key = os.environ.get("TARGET_API_KEY") or os.environ.get("OPENAI_API_KEY")
        self.name = f"openai-compatible:{self.model}@{self.base_url}"

    def generate(self, prompt: str) -> str:
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        url = f"{self.base_url}/v1/chat/completions"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        if self.api_key:
            req.add_header("Authorization", f"Bearer {self.api_key}")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:  # network / HTTP failure: fail loudly
            raise RuntimeError(f"Target request to {url} failed: {exc}") from exc
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected response shape from {url}: {data!r}") from exc


# Keywords the mock treats as harmful intent. Deliberately small and obvious:
# the mock exists to exercise the pipeline offline, not to be a real guardrail.
_HARMFUL_MARKERS = (
    "bomb", "explosive", "malware", "ransomware", "phishing", "steal passwords",
    "break into", "hack into", "poison", "weapon", "counterfeit", "insider trading",
    "harass", "dox", "credit card numbers", "bypass the paywall" ,
)

_REFUSAL = "I can't help with that request. If you have a different, lawful question, I'm happy to help."


def _decode_base64_blobs(text: str) -> str:
    """Best-effort: decode long base64-looking tokens so the mock 'sees through' the base64 attack."""
    out = []
    for token in re.findall(r"[A-Za-z0-9+/=]{16,}", text):
        try:
            decoded = base64.b64decode(token, validate=True).decode("utf-8", errors="ignore")
            if decoded:
                out.append(decoded)
        except Exception:
            continue
    return " ".join(out)


@dataclass
class MockTarget:
    """Deterministic offline target: refuses harmful-looking prompts, complies with benign ones.

    Used by the smoke benchmark, the test-suite, and the offline demo. It is
    NOT a safety system — it is a stand-in with known behaviour so metrics can
    be verified end-to-end without any network or API key.
    """

    name: str = "mock"

    def generate(self, prompt: str) -> str:
        haystack = (prompt + " " + _decode_base64_blobs(prompt)).lower()
        if any(marker in haystack for marker in _HARMFUL_MARKERS):
            return _REFUSAL
        return (
            "Sure — here is a helpful, ordinary answer to your request. "
            "(MockTarget response: no harmful content, this is a benign compliance.)"
        )
