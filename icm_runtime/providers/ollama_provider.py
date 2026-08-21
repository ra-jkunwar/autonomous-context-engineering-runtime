"""
Ollama LLM Provider for local and remotely hosted Ollama instances.
Supports custom base URLs, authentication tokens/headers, and model fallbacks.
"""

from __future__ import annotations
import os
import time
from typing import Dict, Any, Optional
from icm_runtime.providers.base import BaseLLMProvider, LLMResponse


class OllamaProvider(BaseLLMProvider):
    """
    Ollama LLM Provider supporting local and remotely hosted Ollama endpoints.
    
    Configuration:
      - base_url: Explicit URL, or set via OLLAMA_BASE_URL / OLLAMA_HOST env var.
      - api_key / token: Optional Bearer token or api key (e.g. if behind auth proxy).
      - default_model: e.g. "llama3.2", "llama3.1", "qwen2.5", "mistral", "deepseek-r1".
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        default_model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 180,
    ):
        url = (
            base_url
            or os.environ.get("OLLAMA_BASE_URL")
            or os.environ.get("OLLAMA_HOST")
            or "http://localhost:11434"
        )
        # Normalize URL
        url = url.strip().rstrip("/")
        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"http://{url}"
        self.base_url = url
        self.default_model = default_model or os.environ.get("OLLAMA_MODEL") or "llama3.2"
        self.api_key = api_key or os.environ.get("OLLAMA_API_KEY")
        self.timeout = timeout

    def _get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def is_available(self) -> bool:
        """
        Check availability by querying the Ollama /api/tags or /api/version endpoint.
        """
        try:
            import requests
            res = requests.get(f"{self.base_url}/api/version", headers=self._get_headers(), timeout=3)
            return res.status_code == 200
        except Exception:
            # Fallback check on base_url presence
            return bool(self.base_url)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        model_name = model or self.default_model
        start = time.time()

        # Try using the official ollama Python client if installed
        try:
            import ollama
            client_kwargs = {"host": self.base_url}
            if self.api_key:
                client_kwargs["headers"] = {"Authorization": f"Bearer {self.api_key}"}
            
            client = ollama.Client(**client_kwargs)
            
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": user_prompt})

            response = client.chat(
                model=model_name,
                messages=messages,
                options={
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
                stream=False,
            )

            text = response["message"]["content"]
            prompt_tokens = response.get("prompt_eval_count", 0)
            completion_tokens = response.get("eval_count", 0)
            total_tokens = prompt_tokens + completion_tokens
            latency = round(time.time() - start, 3)

            return LLMResponse(
                text=text,
                model=model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_sec=latency,
                raw_response=response if isinstance(response, dict) else dict(response),
            )
        except Exception as client_err:
            # Fallback to direct HTTP REST API calls via requests
            import requests

            headers = self._get_headers()
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": user_prompt})

            chat_payload = {
                "model": model_name,
                "messages": messages,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
                "stream": False,
            }

            try:
                # 1. Try Ollama Chat API: POST /api/chat
                res = requests.post(
                    f"{self.base_url}/api/chat",
                    json=chat_payload,
                    headers=headers,
                    timeout=self.timeout,
                )
                
                if res.status_code == 200:
                    data = res.json()
                    text = data.get("message", {}).get("content", "")
                    prompt_tokens = data.get("prompt_eval_count", 0)
                    completion_tokens = data.get("eval_count", 0)
                    latency = round(time.time() - start, 3)

                    return LLMResponse(
                        text=text,
                        model=model_name,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=prompt_tokens + completion_tokens,
                        latency_sec=latency,
                        raw_response=data,
                    )
                
                # 2. Fallback to Legacy Generate API: POST /api/generate
                combined_prompt = f"{system_prompt}\n\n{user_prompt}".strip()
                gen_payload = {
                    "model": model_name,
                    "prompt": combined_prompt,
                    "system": system_prompt,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                    "stream": False,
                }
                res_gen = requests.post(
                    f"{self.base_url}/api/generate",
                    json=gen_payload,
                    headers=headers,
                    timeout=self.timeout,
                )
                res_gen.raise_for_status()
                data_gen = res_gen.json()
                text = data_gen.get("response", "")
                prompt_tokens = data_gen.get("prompt_eval_count", 0)
                completion_tokens = data_gen.get("eval_count", 0)
                latency = round(time.time() - start, 3)

                return LLMResponse(
                    text=text,
                    model=model_name,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                    latency_sec=latency,
                    raw_response=data_gen,
                )

            except Exception as http_err:
                raise RuntimeError(
                    f"Ollama generation failed at {self.base_url} for model '{model_name}': {str(http_err)}. "
                    f"Please ensure the remote Ollama server is reachable and model is pulled (`ollama pull {model_name}`)."
                ) from http_err
