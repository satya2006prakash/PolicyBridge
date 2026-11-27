"""
PolicyBridge AI — LLM service
Keeps LLM provider behind an abstract interface (`LLMProvider`) so providers
can be swapped or tested cleanly without redesigning the application.
Uses Google's Generative Language REST API via httpx for reliable timeouts.
"""
import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMNotConfiguredError(Exception):
    """Raised when no LLM API key is configured."""


class LLMProvider(ABC):
    """Abstract interface for LLM text generation."""

    @abstractmethod
    def generate_text(self, prompt: str, temperature: float = 0.1, max_tokens: int = 4096) -> str:
        """Generate text from prompt."""


class GeminiLLMProvider(LLMProvider):
    """Google Gemini REST API provider implementation."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def generate_text(self, prompt: str, temperature: float = 0.1, max_tokens: int = 4096) -> str:
        if not settings.llm_configured:
            raise LLMNotConfiguredError(
                "LLM API key not configured. Set GEMINI_API_KEY in backend/.env to enable AI analysis."
            )

        model_name = settings.llm_model
        if not model_name.startswith("models/"):
            model_name = f"models/{model_name}"

        url = f"{self.BASE_URL}/{model_name}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        response = httpx.post(
            url,
            params={"key": settings.gemini_api_key},
            json=payload,
            timeout=60.0,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"LLM API error ({response.status_code}): {response.text[:300]}")

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("LLM returned no candidates")
        parts = candidates[0].get("content", {}).get("parts") or []
        return "".join(p.get("text", "") for p in parts)


_default_provider: LLMProvider = GeminiLLMProvider()


def get_llm_provider() -> LLMProvider:
    return _default_provider


def _extract_json_from_response(text: str) -> str:
    """Extract JSON block from LLM response, handling markdown code fences."""
    text = re.sub(r"```json\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```\s*", "", text)
    return text.strip()


def call_llm(
    prompt: str,
    temperature: float = 0.1,
    max_tokens: int = 4096,
    provider: Optional[LLMProvider] = None,
) -> str:
    """
    Call the configured LLM provider and return the text response.
    Uses low temperature for analytical tasks to reduce hallucination.
    """
    active_provider = provider or get_llm_provider()
    return active_provider.generate_text(prompt, temperature=temperature, max_tokens=max_tokens)


def call_llm_json(
    prompt: str,
    temperature: float = 0.1,
    provider: Optional[LLMProvider] = None,
) -> Dict[str, Any]:
    """
    Call the LLM and parse the response as JSON.
    Returns parsed dict or raises ValueError if parsing fails.
    """
    raw = call_llm(prompt, temperature=temperature, provider=provider)
    cleaned = _extract_json_from_response(raw)
    try:
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object at root")
        return parsed
    except json.JSONDecodeError as e:
        logger.error(f"LLM returned invalid JSON: {e}\nRaw response: {raw[:500]}")
        raise ValueError(f"LLM returned invalid JSON: {e}")
