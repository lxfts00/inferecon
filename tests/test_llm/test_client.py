"""LLM client tests"""

from src.llm.client import (
    resolve_model,
    Provider,
    PROVIDERS,
    _parse_json_response,
)


class TestResolveModel:
    def test_claude_alias(self):
        prov, cfg, model = resolve_model("claude")
        assert prov == Provider.ANTHROPIC
        assert "claude-sonnet" in model

    def test_kimi_alias(self):
        prov, cfg, model = resolve_model("kimi")
        assert prov == Provider.KIMI
        assert model == "moonshot-v1-128k"

    def test_deepseek_alias(self):
        prov, cfg, model = resolve_model("deepseek")
        assert prov == Provider.DEEPSEEK
        assert model == "deepseek-chat"

    def test_deepseek_reasoner(self):
        prov, cfg, model = resolve_model("deepseek-reasoner")
        assert prov == Provider.DEEPSEEK
        assert model == "deepseek-reasoner"

    def test_glm_alias(self):
        prov, cfg, model = resolve_model("glm")
        assert prov == Provider.GLM
        assert model == "glm-4-plus"

    def test_glm_flash(self):
        prov, cfg, model = resolve_model("glm-4-flash")
        assert prov == Provider.GLM
        assert model == "glm-4-flash"

    def test_prefix_anthropic(self):
        prov, cfg, model = resolve_model("anthropic/claude-opus-4-8")
        assert prov == Provider.ANTHROPIC
        assert model == "claude-opus-4-8"

    def test_prefix_kimi(self):
        prov, cfg, model = resolve_model("kimi/moonshot-v1-8k")
        assert prov == Provider.KIMI
        assert model == "moonshot-v1-8k"

    def test_prefix_deepseek(self):
        prov, cfg, model = resolve_model("deepseek/deepseek-chat")
        assert prov == Provider.DEEPSEEK
        assert model == "deepseek-chat"

    def test_prefix_glm(self):
        prov, cfg, model = resolve_model("glm/glm-4-flash")
        assert prov == Provider.GLM
        assert model == "glm-4-flash"

    def test_unknown_model_defaults_to_anthropic(self):
        prov, cfg, model = resolve_model("some-random-model")
        assert prov == Provider.ANTHROPIC
        assert model == "some-random-model"

    def test_hash_kimi_alias(self):
        prov, cfg, model = resolve_model("kimi-128k")
        assert prov == Provider.KIMI
        assert model == "moonshot-v1-128k"


class TestProviders:
    def test_primary_providers_have_config(self):
        """Anthropic, Kimi, DeepSeek, GLM all have configs. OPENAI is a fallback."""
        primary = {Provider.ANTHROPIC, Provider.KIMI, Provider.DEEPSEEK, Provider.GLM}
        for p in primary:
            assert p in PROVIDERS, f"Missing config for {p}"

    def test_all_configured_providers_have_default_model(self):
        for p, cfg in PROVIDERS.items():
            assert cfg.default_model, f"{p} missing default_model"


class TestParseJsonResponse:
    def test_plain_json(self):
        result = _parse_json_response('{"key": "value"}', "test-model", 100, 50)
        assert result["key"] == "value"
        assert result["_model"] == "test-model"
        assert result["_tokens_input"] == 100
        assert result["_tokens_output"] == 50

    def test_json_with_markdown_fence(self):
        result = _parse_json_response('```json\n{"a": 1}\n```', "m", 0, 0)
        assert result["a"] == 1

    def test_json_with_generic_fence(self):
        result = _parse_json_response('```\n{"b": 2}\n```', "m", 0, 0)
        assert result["b"] == 2

    def test_json_with_whitespace(self):
        result = _parse_json_response('\n\n  {"c": 3}  \n', "m", 0, 0)
        assert result["c"] == 3
