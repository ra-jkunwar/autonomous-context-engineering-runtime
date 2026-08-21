"""
Unit tests for the Ollama LLM Provider (local and remote endpoints).
"""

import pytest
from unittest.mock import patch, MagicMock
from icm_runtime.providers.ollama_provider import OllamaProvider
from icm_runtime.providers.base import LLMResponse


def test_ollama_url_normalization():
    p1 = OllamaProvider(base_url="http://192.168.1.100:11434/")
    assert p1.base_url == "http://192.168.1.100:11434"

    p2 = OllamaProvider(base_url="192.168.1.100:11434")
    assert p2.base_url == "http://192.168.1.100:11434"

    p3 = OllamaProvider(base_url="https://remote-ollama.example.com:443/")
    assert p3.base_url == "https://remote-ollama.example.com:443"


def test_ollama_headers_with_api_key():
    p = OllamaProvider(base_url="http://remote.ai:11434", api_key="secret-token")
    headers = p._get_headers()
    assert headers["Content-Type"] == "application/json"
    assert headers["Authorization"] == "Bearer secret-token"


@patch("requests.post")
def test_ollama_generate_chat_success(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "llama3.2",
        "message": {"role": "assistant", "content": "# Generated Pipeline Stage Output"},
        "prompt_eval_count": 120,
        "eval_count": 350,
    }
    mock_post.return_value = mock_resp

    provider = OllamaProvider(base_url="http://10.0.0.50:11434", default_model="llama3.2")
    res = provider.generate(
        system_prompt="You are a research agent.",
        user_prompt="Summarize the paper findings.",
        model="llama3.2",
        temperature=0.3,
    )

    assert isinstance(res, LLMResponse)
    assert res.text == "# Generated Pipeline Stage Output"
    assert res.model == "llama3.2"
    assert res.prompt_tokens == 120
    assert res.completion_tokens == 350
    assert res.total_tokens == 470
    assert res.latency_sec >= 0.0

    mock_post.assert_called_once()
    called_url = mock_post.call_args[0][0]
    called_json = mock_post.call_args[1]["json"]
    assert called_url == "http://10.0.0.50:11434/api/chat"
    assert called_json["model"] == "llama3.2"
    assert len(called_json["messages"]) == 2


@patch("requests.post")
def test_ollama_generate_fallback(mock_post):
    # First call (chat) returns 404, second call (generate) returns 200
    mock_resp_chat = MagicMock()
    mock_resp_chat.status_code = 404

    mock_resp_gen = MagicMock()
    mock_resp_gen.status_code = 200
    mock_resp_gen.json.return_value = {
        "model": "mistral",
        "response": "Fallback generated text",
        "prompt_eval_count": 50,
        "eval_count": 80,
    }
    mock_post.side_effect = [mock_resp_chat, mock_resp_gen]

    provider = OllamaProvider(base_url="http://10.0.0.50:11434", default_model="mistral")
    res = provider.generate(
        system_prompt="Instructions",
        user_prompt="Task",
        model="mistral",
    )

    assert res.text == "Fallback generated text"
    assert res.prompt_tokens == 50
    assert res.completion_tokens == 80
    assert mock_post.call_count == 2


@patch("requests.post")
def test_ollama_generate_error_handling(mock_post):
    mock_post.side_effect = Exception("Connection refused")
    provider = OllamaProvider(base_url="http://invalid-host:11434")

    with pytest.raises(RuntimeError) as excinfo:
        provider.generate(system_prompt="", user_prompt="test")

    assert "Ollama generation failed at http://invalid-host:11434" in str(excinfo.value)
