"""
Google Gemini LLM Provider integration.
"""

from __future__ import annotations
import os
import time
from typing import Dict, Any, Optional
from icm_runtime.providers.base import BaseLLMProvider, LLMResponse


class GeminiProvider(BaseLLMProvider):
    """Google Gemini API Provider."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")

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
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        model_name = model or "gemini-2.5-pro"
        start = time.time()

        try:
            # Try importing google-genai or google.generativeai
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            g_model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=system_prompt if system_prompt else None,
            )
            response = g_model.generate_content(
                user_prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            text = response.text
            latency = round(time.time() - start, 3)
            return LLMResponse(
                text=text,
                model=model_name,
                latency_sec=latency,
            )
        except Exception as e:
            # Fallback HTTP call if library not installed
            import requests
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={self.api_key}"
            payload = {
                "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
            }
            res = requests.post(url, json=payload, timeout=60)
            res.raise_for_status()
            data = res.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            latency = round(time.time() - start, 3)
            return LLMResponse(text=text, model=model_name, latency_sec=latency)
