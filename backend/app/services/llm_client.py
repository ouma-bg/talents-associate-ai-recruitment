import json
import logging
import re
import time
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

from app.core.config import settings


logger = logging.getLogger(__name__)


class LLMClientError(RuntimeError):
    pass


def chat_completion_json(system_prompt: str, user_prompt: str) -> dict:
    """Calls the configured chat model and returns a parsed JSON object."""
    if not settings.LLM_API_KEY:
        raise LLMClientError("LLM_API_KEY is not configured.")

    client = OpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_API_BASE_URL,
        timeout=settings.LLM_REQUEST_TIMEOUT_SECONDS,
        max_retries=0,
    )
    attempts = max(settings.LLM_MAX_RETRIES, 1)
    last_error: Exception | None = None

    for attempt in range(attempts):
        try:
            content = _create_completion(client, system_prompt, user_prompt, use_json_response_format=True)
            return _parse_json_content(content)
        except APIStatusError as exc:
            last_error = exc
            if exc.status_code == 400 and "response_format" in str(exc).lower():
                try:
                    content = _create_completion(client, system_prompt, user_prompt, use_json_response_format=False)
                    return _parse_json_content(content)
                except (APIStatusError, json.JSONDecodeError, ValueError, IndexError, AttributeError) as retry_exc:
                    last_error = retry_exc
            if exc.status_code in {400, 401, 403}:
                logger.warning("LLM request failed without retry; falling back to heuristic parser: %s", exc)
                raise LLMClientError(str(exc)) from exc
            if exc.status_code != 429 and exc.status_code < 500:
                logger.warning("LLM request failed without retry; falling back to heuristic parser: %s", exc)
                raise LLMClientError(str(exc)) from exc
        except (APIConnectionError, APITimeoutError, RateLimitError) as exc:
            last_error = exc
        except (json.JSONDecodeError, ValueError, IndexError, AttributeError) as exc:
            logger.warning("LLM returned invalid JSON; falling back to heuristic parser: %s", exc)
            raise LLMClientError(str(exc)) from exc

        if attempt < attempts - 1:
            time.sleep(2**attempt)

    logger.warning("LLM request failed after retries; falling back to heuristic parser: %s", last_error)
    raise LLMClientError(str(last_error))


def _create_completion(client: OpenAI, system_prompt: str, user_prompt: str, use_json_response_format: bool) -> str:
    request: dict[str, Any] = {
        "model": settings.LLM_MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if use_json_response_format:
        request["response_format"] = {"type": "json_object"}
    response = client.chat.completions.create(**request)
    return response.choices[0].message.content or ""


def _parse_json_content(content: str) -> dict[str, Any]:
    cleaned = _strip_code_fence(content.strip())
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise
        parsed = json.loads(match.group(0))

    if not isinstance(parsed, dict):
        raise ValueError("LLM JSON response is not an object.")
    return parsed


def _strip_code_fence(content: str) -> str:
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content)
    return content.strip()
