from types import SimpleNamespace

import pytest

from rfc import providers as p
from rfc.schemas import StudentPlan


class FakeProvider(p.BaseProvider):
    name = "fake"
    model = "fake-1"

    def __init__(self):
        self.calls = 0

    def complete(self, system, user, schema, run=0):
        self.calls += 1
        return p.ProviderResponse(text='{"ok": true}', provider=self.name, model=self.model, latency_s=0.01)


def test_recording_then_cached_replay(tmp_path):
    inner = FakeProvider()
    recorder = p.RecordingProvider(inner, cache_dir=tmp_path)
    recorder.complete("sys", "user", StudentPlan, run=1)

    cached = p.CachedProvider(source="fake", cache_dir=tmp_path)
    resp = cached.complete("sys", "user", StudentPlan, run=1)
    assert resp.text == '{"ok": true}'
    assert resp.provider == "cached:fake"
    assert inner.calls == 1  # replay made no live call


def test_cache_miss_raises(tmp_path):
    cached = p.CachedProvider(source="fake", cache_dir=tmp_path)
    with pytest.raises(p.CacheMiss):
        cached.complete("sys", "never recorded", StudentPlan)


def test_cache_key_changes_with_run_and_prompt():
    k = p.cache_key("s", "u", StudentPlan, 0, "gemini")
    assert k != p.cache_key("s", "u", StudentPlan, 1, "gemini")
    assert k != p.cache_key("s", "u2", StudentPlan, 0, "gemini")
    assert k == p.cache_key("s", "u", StudentPlan, 0, "gemini")


def test_default_provider_is_cached(monkeypatch):
    monkeypatch.delenv("FEEDBACK_PROVIDER", raising=False)
    assert isinstance(p.get_provider(), p.CachedProvider)


def test_unknown_provider_rejected():
    with pytest.raises(ValueError):
        p.get_provider("gpt")


def test_ollama_request_shape(monkeypatch):
    captured = {}

    def fake_post(url, json, timeout):
        captured.update(url=url, payload=json)
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"message": {"content": "{}"}, "prompt_eval_count": 120, "eval_count": 40},
        )

    monkeypatch.setattr(p.requests, "post", fake_post)
    resp = p.OllamaProvider(model="qwen2.5:7b", host="http://x:1").complete("S", "U", StudentPlan, run=2)
    assert captured["url"] == "http://x:1/api/chat"
    assert captured["payload"]["format"]["title"] == "StudentPlan"
    assert captured["payload"]["options"]["seed"] == 2
    assert resp.input_tokens == 120 and resp.output_tokens == 40


def test_gemini_uses_injected_client():
    seen = {}

    class Models:
        def generate_content(self, model, contents, config):
            seen.update(model=model, contents=contents, config=config)
            usage = SimpleNamespace(prompt_token_count=10, candidates_token_count=5)
            return SimpleNamespace(text="{}", usage_metadata=usage)

    provider = p.GeminiProvider(model="gemini-test", client=SimpleNamespace(models=Models()))
    resp = provider.complete("S", "U", StudentPlan)
    assert seen["model"] == "gemini-test" and seen["contents"] == "U"
    assert seen["config"].system_instruction == "S"
    assert seen["config"].response_mime_type == "application/json"
    assert resp.output_tokens == 5


def test_gemini_retries_on_503_then_succeeds(monkeypatch):
    monkeypatch.setattr(p.time, "sleep", lambda s: None)
    attempts = {"n": 0}

    class Overloaded(Exception):
        code = 503

    class Models:
        def generate_content(self, model, contents, config):
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise Overloaded("high demand")
            return SimpleNamespace(text="{}", usage_metadata=None)

    provider = p.GeminiProvider(model="g", client=SimpleNamespace(models=Models()))
    assert provider.complete("S", "U", StudentPlan).text == "{}"
    assert attempts["n"] == 3


def test_gemini_does_not_retry_on_400(monkeypatch):
    monkeypatch.setattr(p.time, "sleep", lambda s: None)

    class BadRequest(Exception):
        code = 400

    class Models:
        def generate_content(self, model, contents, config):
            raise BadRequest("bad schema")

    provider = p.GeminiProvider(model="g", client=SimpleNamespace(models=Models()))
    with pytest.raises(BadRequest):
        provider.complete("S", "U", StudentPlan)


def test_gemini_thinking_low_by_default(monkeypatch):
    monkeypatch.delenv("GEMINI_THINKING", raising=False)
    seen = {}

    class Models:
        def generate_content(self, model, contents, config):
            seen["config"] = config
            return SimpleNamespace(text="{}", usage_metadata=None)

    p.GeminiProvider(model="g", client=SimpleNamespace(models=Models())).complete("S", "U", StudentPlan)
    assert seen["config"].thinking_config.thinking_level.lower() == "low"

    p.GeminiProvider(model="g", thinking="default", client=SimpleNamespace(models=Models())).complete("S", "U", StudentPlan)
    assert seen["config"].thinking_config is None
