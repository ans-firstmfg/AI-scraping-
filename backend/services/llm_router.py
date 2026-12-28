"""Cloudflare Workers AI for marketplace text and vehicle photos."""

from __future__ import annotations

import logging
import os
import re
from typing import Any

import httpx

from services import settings_repo

TEXT_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
VISION_MODEL = "@cf/google/gemma-4-26b-a4b-it"
_log = logging.getLogger(__name__)


async def _credentials() -> tuple[str, str]:
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip() or await settings_repo.get_decrypted_key("cloudflare")
    if not account or not token:
        raise RuntimeError("Cloudflare Workers AI requires CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN.")
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
        raise RuntimeError("Invalid Cloudflare account ID.")
    return account, token


async def configured() -> bool:
    try:
        await _credentials()
    except RuntimeError:
        return False
    return True


async def complete(
    messages: list[dict[str, Any]], *, model: str, temperature: float, max_tokens: int
) -> str:
    account, token = await _credentials()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if model == VISION_MODEL:
        payload["response_format"] = {"type": "json_object"}
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload)
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"Cloudflare Workers AI returned HTTP {exc.response.status_code}.") from exc
    except httpx.TimeoutException as exc:
        raise RuntimeError("Cloudflare Workers AI timed out.") from exc
    except httpx.RequestError as exc:
        raise RuntimeError("Could not reach Cloudflare Workers AI.") from exc
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        raise RuntimeError("Invalid response from Cloudflare Workers AI.") from exc
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Cloudflare Workers AI returned an empty response.")
    _log.info("Workers AI completed request with %s", model)
    return content.strip()


async def chat_completion(
    messages: list[dict[str, str]], *, model_override: str | None = None, temperature: float = 0.2
) -> tuple[str, str, str]:
    if model_override and model_override != TEXT_MODEL:
        raise ValueError("Only the configured Cloudflare text model is supported.")
    text = await complete(messages, model=TEXT_MODEL, temperature=temperature, max_tokens=1024)
    return text, TEXT_MODEL, "cloudflare"
