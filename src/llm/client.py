"""LLM 客户端 — 多模型统一接口

支持: Anthropic (native) + OpenAI-compatible (Kimi/DeepSeek/GLM/...)

API Key 配置（环境变量 或 .env 文件）:
    ANTHROPIC_API_KEY       Anthropic API key
    KIMI_API_KEY            Kimi (Moonshot) API key
    DEEPSEEK_API_KEY        DeepSeek API key
    GLM_API_KEY             GLM (ZhipuAI) API key
"""

import json
import os
from pathlib import Path
from dataclasses import dataclass
from enum import Enum

# Auto-load .env from project root, then from home directory
try:
    from dotenv import load_dotenv
    # Project root .env (highest priority)
    _project_env = Path(__file__).parent.parent.parent / ".env"
    if _project_env.exists():
        load_dotenv(_project_env)
    # Home directory .env (fallback)
    _home_env = Path.home() / ".inferecon.env"
    if _home_env.exists():
        load_dotenv(_home_env, override=False)  # don't override project .env
except ImportError:
    pass

import httpx


# ── Provider definitions ──────────────────────────────────────────────

class Provider(str, Enum):
    ANTHROPIC = "anthropic"
    KIMI = "kimi"
    DEEPSEEK = "deepseek"
    GLM = "glm"
    OPENAI = "openai"  # generic OpenAI-compatible fallback


@dataclass
class ProviderConfig:
    """Configuration for each LLM provider."""

    provider: Provider
    api_key_env: str
    base_url: str
    default_model: str
    model_prefix: str | None = None  # prefix to strip from model id
    extra_headers: dict | None = None


# Central provider registry — add new providers here
PROVIDERS: dict[Provider, ProviderConfig] = {
    Provider.ANTHROPIC: ProviderConfig(
        provider=Provider.ANTHROPIC,
        api_key_env="ANTHROPIC_API_KEY",
        base_url="https://api.anthropic.com",
        default_model="claude-sonnet-4-5-20250929",
    ),
    Provider.KIMI: ProviderConfig(
        provider=Provider.KIMI,
        api_key_env="KIMI_API_KEY",
        base_url="https://api.moonshot.cn/v1",
        default_model="moonshot-v1-128k",
    ),
    Provider.DEEPSEEK: ProviderConfig(
        provider=Provider.DEEPSEEK,
        api_key_env="DEEPSEEK_API_KEY",
        base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
    ),
    Provider.GLM: ProviderConfig(
        provider=Provider.GLM,
        api_key_env="GLM_API_KEY",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        default_model="glm-4-plus",
    ),
}


# ── Model alias → (provider, actual_model) mapping ───────────────────

MODEL_ALIASES: dict[str, tuple[Provider, str]] = {
    # Anthropic
    "claude": (Provider.ANTHROPIC, "claude-sonnet-4-5-20250929"),
    "claude-sonnet": (Provider.ANTHROPIC, "claude-sonnet-4-5-20250929"),
    "claude-haiku": (Provider.ANTHROPIC, "claude-haiku-4-5-20251001"),
    # Kimi
    "kimi": (Provider.KIMI, "moonshot-v1-128k"),
    "kimi-128k": (Provider.KIMI, "moonshot-v1-128k"),
    "kimi-32k": (Provider.KIMI, "moonshot-v1-32k"),
    # DeepSeek
    "deepseek": (Provider.DEEPSEEK, "deepseek-chat"),
    "deepseek-chat": (Provider.DEEPSEEK, "deepseek-chat"),
    "deepseek-reasoner": (Provider.DEEPSEEK, "deepseek-reasoner"),
    # GLM
    "glm": (Provider.GLM, "glm-4-plus"),
    "glm-4": (Provider.GLM, "glm-4-plus"),
    "glm-4-flash": (Provider.GLM, "glm-4-flash"),
}


def resolve_model(model: str) -> tuple[Provider, ProviderConfig, str]:
    """Resolve a model name/alias to (provider, config, actual_model)."""
    if model in MODEL_ALIASES:
        provider, actual = MODEL_ALIASES[model]
        return provider, PROVIDERS[provider], actual

    # Try to match by prefix (e.g., "anthropic/claude-..." or "openai/gpt-4")
    if model.startswith("anthropic/"):
        return Provider.ANTHROPIC, PROVIDERS[Provider.ANTHROPIC], model[len("anthropic/"):]
    if model.startswith("kimi/"):
        return Provider.KIMI, PROVIDERS[Provider.KIMI], model[len("kimi/"):]
    if model.startswith("deepseek/"):
        return Provider.DEEPSEEK, PROVIDERS[Provider.DEEPSEEK], model[len("deepseek/"):]
    if model.startswith("glm/"):
        return Provider.GLM, PROVIDERS[Provider.GLM], model[len("glm/"):]
    if model.startswith("openai/"):
        return Provider.OPENAI, PROVIDERS[Provider.ANTHROPIC], model[len("openai/"):]

    # Unknown model — default to Anthropic
    return Provider.ANTHROPIC, PROVIDERS[Provider.ANTHROPIC], model


def list_available_providers() -> list[dict]:
    """List providers with available API keys."""
    result = []
    for p, cfg in PROVIDERS.items():
        key = os.environ.get(cfg.api_key_env)
        result.append({
            "provider": p.value,
            "model": cfg.default_model,
            "available": bool(key),
            "api_key_env": cfg.api_key_env,
        })
    return result


# ── Unified LLM client ────────────────────────────────────────────────


async def structured_completion(
    system_prompt: str,
    user_message: str,
    model: str = "claude",
    temperature: float = 0.1,
    max_tokens: int = 4096,
    provider: str | None = None,
) -> dict:
    """Unified structured completion across all providers.

    Args:
        system_prompt: System prompt
        user_message: User message
        model: Model name or alias (see MODEL_ALIASES)
        temperature: Sampling temperature (0.0–1.0)
        max_tokens: Max tokens to generate
        provider: Override provider auto-detection (kimi/deepseek/glm/anthropic)

    Returns:
        Parsed JSON dict with _model, _tokens_input, _tokens_output metadata.
    """
    # Resolve provider
    if provider:
        try:
            prov = Provider(provider)
            prov_config = PROVIDERS[prov]
            actual_model = model
        except ValueError:
            prov, prov_config, actual_model = resolve_model(model)
    else:
        prov, prov_config, actual_model = resolve_model(model)

    # Route to appropriate client
    if prov == Provider.ANTHROPIC:
        return await _anthropic_completion(
            prov_config, actual_model, system_prompt, user_message, temperature, max_tokens
        )
    else:
        # All OpenAI-compatible providers (Kimi, DeepSeek, GLM)
        return await _openai_compatible_completion(
            prov_config, actual_model, system_prompt, user_message, temperature, max_tokens
        )


# ── Anthropic native client ──────────────────────────────────────────

_anthropic_client = None


def _get_anthropic_client():
    global _anthropic_client
    if _anthropic_client is None:
        import anthropic
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        _anthropic_client = anthropic.AsyncAnthropic(api_key=api_key)
    return _anthropic_client


async def _anthropic_completion(
    cfg: ProviderConfig,
    model: str,
    system_prompt: str,
    user_message: str,
    temperature: float,
    max_tokens: int,
) -> dict:
    client = _get_anthropic_client()

    response = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )

    text = ""
    for block in response.content:
        if block.type == "text":
            text += block.text

    return _parse_json_response(text, response.model, response.usage.input_tokens, response.usage.output_tokens)


# ── OpenAI-compatible client (Kimi / DeepSeek / GLM) ────────────────


async def _openai_compatible_completion(
    cfg: ProviderConfig,
    model: str,
    system_prompt: str,
    user_message: str,
    temperature: float,
    max_tokens: int,
) -> dict:
    api_key = os.environ.get(cfg.api_key_env)
    if not api_key:
        raise RuntimeError(
            f"{cfg.provider.value.upper()} API key not found. "
            f"Set the {cfg.api_key_env} environment variable."
        )

    url = f"{cfg.base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if cfg.extra_headers:
        headers.update(cfg.extra_headers)

    # Build messages in OpenAI format
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_message})

    body = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    # Use Windows cert store (via pip-system-certs) to trust company proxy
    try:
        import pip_system_certs
        _verify = True  # will use Windows system certs injected by pip-system-certs
    except ImportError:
        _verify = True

    async with httpx.AsyncClient(timeout=120.0, verify=_verify) as client:
        resp = await client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()

    choice = data["choices"][0]
    text = choice["message"]["content"]
    actual_model = data.get("model", model)
    usage = data.get("usage", {})

    return _parse_json_response(
        text,
        actual_model,
        usage.get("prompt_tokens", 0),
        usage.get("completion_tokens", 0),
    )


# ── JSON response parser ──────────────────────────────────────────────


def _parse_json_response(text: str, model: str, tokens_in: int, tokens_out: int) -> dict:
    """Extract JSON from LLM response text, handling markdown fences."""
    json_str = text.strip()
    if json_str.startswith("```json"):
        json_str = json_str[7:]
    elif json_str.startswith("```"):
        json_str = json_str[3:]
    if json_str.endswith("```"):
        json_str = json_str[:-3]
    json_str = json_str.strip()

    result = json.loads(json_str)
    result["_model"] = model
    result["_tokens_input"] = tokens_in
    result["_tokens_output"] = tokens_out
    return result
