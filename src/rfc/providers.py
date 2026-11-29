"""LLM providers behind one interface.

TODO:
- BaseProvider.complete(system, user, schema) -> dict
- GeminiProvider: free-tier cloud API (GEMINI_API_KEY, GEMINI_MODEL)
- OllamaProvider: local HTTP API (OLLAMA_HOST, OLLAMA_MODEL), free
- CachedProvider: replays saved outputs from data/cache/. Default for the public demo and CI
- get_provider(name) picks one from FEEDBACK_PROVIDER
"""
