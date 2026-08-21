"""
Anthropic Claude and OpenAI LLM Providers.
"""

from __future__ import annotations
import os
import time
from typing import Dict, Any, Optional
from icm_runtime.providers.base import BaseLLMProvider, LLMResponse


class AnthropicProvider(BaseLLMProvider):
    """Anthropic Claude API Provider."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self.is_available():
            raise RuntimeError("ANTHROPIC_API_KEY is not configured.")

        model_name = model or "claude-3-7-sonnet-20250219"
        start = time.time()

        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self.api_key)
            msg = client.messages.create(
                model=model_name,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            text = msg.content[0].text
            latency = round(time.time() - start, 3)
            return LLMResponse(
                text=text,
                model=model_name,
                prompt_tokens=msg.usage.input_tokens,
                completion_tokens=msg.usage.output_tokens,
                total_tokens=msg.usage.input_tokens + msg.usage.output_tokens,
                latency_sec=latency,
            )
        except Exception as e:
            import requests
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            payload = {
                "model": model_name,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            res = requests.post("https://api.anthropic.com/v1/messages", json=payload, headers=headers, timeout=60)
            res.raise_for_status()
            data = res.json()
            text = data["content"][0]["text"]
            latency = round(time.time() - start, 3)
            return LLMResponse(text=text, model=model_name, latency_sec=latency)


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API Provider."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self.is_available():
            raise RuntimeError("OPENAI_API_KEY is not configured.")

        model_name = model or "gpt-4o"
        start = time.time()

        try:
            import openai
            client = openai.OpenAI(api_key=self.api_key)
            res = client.chat.completions.create(
                model=model_name,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            text = res.choices[0].message.content or ""
            latency = round(time.time() - start, 3)
            return LLMResponse(
                text=text,
                model=model_name,
                prompt_tokens=res.usage.prompt_tokens if res.usage else 0,
                completion_tokens=res.usage.completion_tokens if res.usage else 0,
                total_tokens=res.usage.total_tokens if res.usage else 0,
                latency_sec=latency,
            )
        except Exception:
            import requests
            headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
            payload = {
                "model": model_name,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            res = requests.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers, timeout=60)
            res.raise_for_status()
            data = res.json()
            text = data["choices"][0]["message"]["content"]
            latency = round(time.time() - start, 3)
            return LLMResponse(text=text, model=model_name, latency_sec=latency)
