"""
Multi-model adapter layer.
Each adapter wraps a provider SDK and exposes a uniform structured-output interface.
"""
import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class ModelAdapter(ABC):
    """Base adapter — every provider must implement call_structured."""

    @abstractmethod
    def call_structured(
        self,
        prompt: str,
        function_schema: Dict[str, Any],
        function_name: str,
        *,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        timeout: int = 60,
    ) -> Dict[str, Any]:
        """Call model with structured output (function calling / tool_use).
        Returns parsed JSON dict from the model's function call arguments."""


class OpenAIAdapter(ModelAdapter):
    def __init__(self, model: str, api_key: str, base_url: Optional[str] = None):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url

    def call_structured(
        self,
        prompt: str,
        function_schema: Dict[str, Any],
        function_name: str,
        *,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        timeout: int = 60,
    ) -> Dict[str, Any]:
        import openai

        kwargs: Dict[str, Any] = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url

        client = openai.OpenAI(**kwargs)
        response = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            functions=[function_schema],
            function_call={"name": function_name},
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        raw_args = response.choices[0].message.function_call.arguments
        return json.loads(raw_args)


class AnthropicAdapter(ModelAdapter):
    def __init__(self, model: str, api_key: str):
        self.model = model
        self.api_key = api_key

    def call_structured(
        self,
        prompt: str,
        function_schema: Dict[str, Any],
        function_name: str,
        *,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        timeout: int = 60,
    ) -> Dict[str, Any]:
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key, timeout=timeout)

        # Convert OpenAI function schema to Anthropic tool schema
        tool = {
            "name": function_name,
            "description": function_schema.get("description", ""),
            "input_schema": function_schema["parameters"],
        }

        response = client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            tools=[tool],
            tool_choice={"type": "tool", "name": function_name},
            messages=[{"role": "user", "content": prompt}],
        )

        # Extract tool_use block
        for block in response.content:
            if block.type == "tool_use":
                return block.input

        raise ValueError("Anthropic response did not contain tool_use block.")


class DeepSeekAdapter(OpenAIAdapter):
    """DeepSeek uses the OpenAI SDK with a different base_url."""

    def __init__(self, model: str, api_key: str):
        super().__init__(
            model=model,
            api_key=api_key,
            base_url="https://api.deepseek.com",
        )


# ── Factory ──────────────────────────────────────────────────────────────────

# Model name prefixes mapped to providers
_PROVIDER_MAP = {
    "gpt-": "openai",
    "o1": "openai",
    "o3": "openai",
    "claude-": "anthropic",
    "deepseek": "deepseek",
}


def _detect_provider(model_name: str) -> str:
    name = model_name.lower()
    for prefix, provider in _PROVIDER_MAP.items():
        if name.startswith(prefix):
            return provider
    return "openai"  # fallback


def get_adapter(model_name: str, api_keys: Dict[str, str]) -> ModelAdapter:
    """Factory — returns the right adapter for the given model name.

    api_keys dict expects: {"openai": "sk-...", "anthropic": "sk-ant-...", "deepseek": "sk-..."}
    """
    provider = _detect_provider(model_name)

    if provider == "anthropic":
        key = api_keys.get("anthropic", "")
        if not key:
            raise ValueError("Anthropic API key required for model: " + model_name)
        return AnthropicAdapter(model=model_name, api_key=key)

    if provider == "deepseek":
        key = api_keys.get("deepseek", "")
        if not key:
            raise ValueError("DeepSeek API key required for model: " + model_name)
        return DeepSeekAdapter(model=model_name, api_key=key)

    # OpenAI (default)
    key = api_keys.get("openai", "")
    if not key:
        raise ValueError("OpenAI API key required for model: " + model_name)
    return OpenAIAdapter(model=model_name, api_key=key)
