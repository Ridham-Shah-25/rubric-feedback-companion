"""LLM providers behind one interface.

Every provider takes a system prompt, a user prompt and a pydantic schema, and
returns the model's RAW text plus timing/token metadata. Parsing, validation
and the retry live in pipeline.py, so they work the same for every provider.

- GeminiProvider : free-tier cloud API (GEMINI_API_KEY, GEMINI_MODEL)
- OllamaProvider : local model over HTTP (OLLAMA_HOST, OLLAMA_MODEL)
- CachedProvider : replays saved responses from data/cache/ (public demo, CI)
- RecordingProvider : wraps a live provider and saves each response to the
  cache, which is how data/cache/ gets filled (run_eval.py --save-cache)
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from pathlib import Path

import requests
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"
DEFAULT_TEMPERATURE = 0.2


@dataclass
class ProviderResponse:
    text: str
    provider: str
    model: str
    latency_s: float
    input_tokens: int | None = None
    output_tokens: int | None = None


class BaseProvider(ABC):
    name: str = "base"
    model: str = ""

    @abstractmethod
    def complete(
        self, system: str, user: str, schema: type[BaseModel], run: int = 0
    ) -> ProviderResponse:
        """Return the model's raw JSON text for this prompt.

        `run` distinguishes repeated calls with the same prompt (used for the
        consistency metric); it is part of the cache key and the seed.
        """


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        temperature: float = DEFAULT_TEMPERATURE,
        timeout_s: float = 120,
        thinking: str | None = None,
        client=None,  # injectable for tests
    ):
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.temperature = temperature
        # Newer Gemini models "think" before answering by default, which is
        # slow. "low" is enough for this task; "default" keeps the model's own.
        self.thinking = (thinking or os.getenv("GEMINI_THINKING", "low")).lower()
        if client is None:
            from google import genai
            from google.genai import types

            key = api_key or os.getenv("GEMINI_API_KEY")
            if not key:
                raise RuntimeError("GEMINI_API_KEY is not set (see .env.example)")
            # Without a timeout, one hung request blocks forever.
            client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
            )
        self._client = client

    def complete(self, system, user, schema, run=0):
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self.temperature,
            seed=run,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            thinking_config=(
                None if self.thinking == "default"
                else types.ThinkingConfig(thinking_level=self.thinking)
            ),
        )
        start = time.perf_counter()
        resp = self._call_with_retry(user, config)
        latency = time.perf_counter() - start
        usage = getattr(resp, "usage_metadata", None)
        return ProviderResponse(
            text=resp.text or "",
            provider=self.name,
            model=self.model,
            latency_s=round(latency, 3),
            input_tokens=getattr(usage, "prompt_token_count", None),
            output_tokens=getattr(usage, "candidates_token_count", None),
        )

    # Free-tier APIs often return 429 (rate limit), 503 (overloaded) or 504 (timeout).
    RETRY_CODES = {429, 500, 503, 504}
    RETRY_WAITS_S = (2, 5, 10, 20)

    def _call_with_retry(self, user, config):
        for wait in (*self.RETRY_WAITS_S, None):
            try:
                return self._client.models.generate_content(
                    model=self.model, contents=user, config=config
                )
            except Exception as e:
                code = getattr(e, "code", None)
                if code not in self.RETRY_CODES or wait is None:
                    raise
                print(f"[gemini] {code} from {self.model}; retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)


class OllamaProvider(BaseProvider):
    name = "ollama"

    def __init__(
        self,
        model: str | None = None,
        host: str | None = None,
        temperature: float = DEFAULT_TEMPERATURE,
        timeout_s: float = 300,
    ):
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self.temperature = temperature
        self.timeout_s = timeout_s

    def complete(self, system, user, schema, run=0):
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "format": schema.model_json_schema(),  # Ollama structured outputs
            "options": {"temperature": self.temperature, "seed": run},
        }
        start = time.perf_counter()
        try:
            r = requests.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout_s)
        except requests.ConnectionError as e:
            raise RuntimeError(
                f"Cannot reach Ollama at {self.host}. Is `ollama serve` running?"
            ) from e
        r.raise_for_status()
        latency = time.perf_counter() - start
        data = r.json()
        return ProviderResponse(
            text=data["message"]["content"],
            provider=self.name,
            model=self.model,
            latency_s=round(latency, 3),
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )


class CacheMiss(KeyError):
    pass


def cache_key(system: str, user: str, schema: type[BaseModel], run: int, source: str) -> str:
    """Stable hash of everything that determines a response."""
    blob = json.dumps(
        {"system": system, "user": user, "schema": schema.__name__, "run": run, "source": source},
        sort_keys=True,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


class CachedProvider(BaseProvider):
    """Replays responses saved by RecordingProvider. Never calls a live API.

    `source` picks which recorded provider to replay (e.g. "gemini").
    """

    name = "cached"

    def __init__(self, source: str | None = None, cache_dir: Path = CACHE_DIR):
        self.source = source or os.getenv("CACHE_SOURCE", "gemini")
        self.cache_dir = Path(cache_dir)
        self.model = f"cache:{self.source}"

    def path_for(self, key: str) -> Path:
        return self.cache_dir / self.source / f"{key}.json"

    def complete(self, system, user, schema, run=0):
        key = cache_key(system, user, schema, run, self.source)
        path = self.path_for(key)
        if not path.exists():
            raise CacheMiss(
                f"No cached response for this prompt ({path.name}). "
                "Live providers are disabled in cached mode."
            )
        saved = json.loads(path.read_text(encoding="utf-8"))
        saved["provider"] = f"cached:{saved['provider']}"
        return ProviderResponse(**saved)


class RecordingProvider(BaseProvider):
    """Calls a live provider and saves every response to the cache."""

    def __init__(self, inner: BaseProvider, cache_dir: Path = CACHE_DIR):
        self.inner = inner
        self.name = inner.name
        self.model = inner.model
        self._cache = CachedProvider(source=inner.name, cache_dir=cache_dir)

    def complete(self, system, user, schema, run=0):
        resp = self.inner.complete(system, user, schema, run=run)
        key = cache_key(system, user, schema, run, self.inner.name)
        path = self._cache.path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(resp), indent=2), encoding="utf-8")
        return resp


class CacheFirstProvider(BaseProvider):
    """Replay a saved response if one exists, otherwise call live and save it.

    Makes long evaluation runs resumable: re-running after a crash or rate
    limit only calls the API for prompts not answered yet. Latency and token
    counts come from the original live call.
    """

    def __init__(self, inner: BaseProvider, cache_dir: Path = CACHE_DIR):
        self.inner = inner
        self.name = inner.name
        self.model = inner.model
        self._cache = CachedProvider(source=inner.name, cache_dir=cache_dir)
        self._recorder = RecordingProvider(inner, cache_dir=cache_dir)
        self.hits = 0
        self.misses = 0

    def complete(self, system, user, schema, run=0):
        try:
            resp = self._cache.complete(system, user, schema, run=run)
            self.hits += 1
            resp.provider = self.inner.name
            return resp
        except CacheMiss:
            self.misses += 1
            return self._recorder.complete(system, user, schema, run=run)


def get_provider(name: str | None = None, record: bool = False) -> BaseProvider:
    """Build a provider by name ('gemini' | 'ollama' | 'cached').

    Defaults to FEEDBACK_PROVIDER, then 'cached', so nothing calls a paid or
    rate-limited API unless explicitly asked to.
    """
    name = (name or os.getenv("FEEDBACK_PROVIDER") or "cached").lower()
    if name == "cached":
        return CachedProvider()
    providers = {"gemini": GeminiProvider, "ollama": OllamaProvider}
    if name not in providers:
        raise ValueError(f"Unknown provider {name!r}; use gemini, ollama or cached")
    provider = providers[name]()
    return RecordingProvider(provider) if record else provider
