# Calls Gemini with automatic fallback to flash-lite and DeepSeek backup.

import json
import os
import time
from functools import lru_cache
from typing import Any

import httpx
from langchain_google_genai import ChatGoogleGenerativeAI

from agent.prompt import SYSTEM_PROMPT
from tools.registry import TOOLS

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_THINKING_LEVEL = "low"
FALLBACK_MODELS = ("gemini-3.5-flash", "gemini-3.1-flash-lite")
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"
DEFAULT_DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"


# Reads a valid API key from environment variables while ignoring placeholders.
def _read_key(*names: str) -> str:
    for name in names:
        val = os.getenv(name, "").strip()
        if val and "your_" not in val.lower():
            return val
    return ""


# Reads the Gemini API key.
def get_api_key() -> str:
    return _read_key("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GOOGLE_API_KEY")


# Reads the backup DeepSeek API key.
def get_deepseek_key() -> str:
    return _read_key("DEEPSEEK_API_KEY")


# Returns True when at least one configured LLM API key exists.
def has_api_key() -> bool:
    return bool(get_api_key() or get_deepseek_key())


# Creates and caches a Gemini chat client.
@lru_cache(maxsize=6)
def model(model_name: str = DEFAULT_MODEL, thinking_level: str = DEFAULT_THINKING_LEVEL, *, bind_tools: bool = True):
    key = get_api_key()
    if not key:
        raise ValueError("Set GEMINI_API_KEY in .env.")

    kwargs: dict[str, Any] = {
        "model": model_name,
        "api_key": key,
        "max_retries": 0,
        "timeout": 45,
        "max_output_tokens": 1500,
    }
    if "flash-lite" not in model_name:
        kwargs["temperature"] = 0.1
    if model_name.startswith("gemini-4") and thinking_level:
        kwargs["thinking_level"] = thinking_level

    llm = ChatGoogleGenerativeAI(**kwargs)
    if bind_tools and TOOLS:
        return llm.bind_tools([tool.declaration(name) for name, tool in TOOLS.items()])
    return llm


# Checks if a model error is a quota, rate-limit, timeout, or outage error.
def _is_transient_error(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".upper()
    return any(
        code in msg
        for code in (
            "503", "429", "504", "500", "UNAVAILABLE", "RESOURCE_EXHAUSTED",
            "DEADLINE_EXCEEDED", "QUOTA", "RATE", "TIMEOUT", "GOOGLEAPIERROR",
        )
    )


# Converts Gemini response content blocks into plain text.
def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "\n".join(
            b["text"]
            for b in content
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
        ).strip()
    return str(content or "").strip()


# Checks if a tool already returned a non-error result in this turn.
def _already_succeeded(observations: list[dict], tool_name: str) -> bool:
    return any(
        item.get("tool") == tool_name and isinstance(item.get("result"), dict) and item["result"].get("status") != "error"
        for item in observations
    )


# Calls DeepSeek's OpenAI-compatible API when configured as primary or backup.
def _call_deepseek(data: dict, *, allow_tools: bool = True) -> dict:
    key = get_deepseek_key()
    if not key:
        raise ValueError("Set DEEPSEEK_API_KEY in .env.")

    ds_model = os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL).strip() or DEFAULT_DEEPSEEK_MODEL
    ds_url = os.getenv("DEEPSEEK_BASE_URL", DEFAULT_DEEPSEEK_URL).strip() or DEFAULT_DEEPSEEK_URL
    prompt_note = "" if allow_tools else "\n\nNote: Tool results are already in observations. Answer directly without tools."
    payload: dict[str, Any] = {
        "model": ds_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False) + prompt_note},
        ],
        "temperature": 0.1,
        "max_tokens": 1100,
    }
    if allow_tools and TOOLS:
        payload["tools"] = [{"type": "function", "function": tool.declaration(name)} for name, tool in TOOLS.items()]

    response = httpx.post(
        ds_url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=payload,
        timeout=45,
    )
    response.raise_for_status()
    message = response.json()["choices"][0]["message"]
    tool_calls = message.get("tool_calls") or []

    if tool_calls:
        fn = tool_calls[0].get("function", {})
        name = fn.get("name", "")
        raw_args = fn.get("arguments", "{}")
        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        if _already_succeeded(data.get("observations", []), name):
            return _call_deepseek(data, allow_tools=False)
        return {"tool": name, "args": args, "model": ds_model}

    return {
        "answer": (message.get("content") or "").strip() or "Could you clarify your SDG 12 scenario?",
        "model": ds_model,
    }


# Selects the next tool call or final answer from Gemini with DeepSeek backup.
def choose(state: dict) -> dict:
    if not SYSTEM_PROMPT.strip() or not has_api_key():
        return {"answer": "Set agent/prompt.py and add GEMINI_API_KEY or DEEPSEEK_API_KEY to .env."}

    data = {key: state[key] for key in ("query", "history", "observations")}
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    if provider == "deepseek" and get_deepseek_key():
        return _call_deepseek(data, allow_tools=True)

    primary = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    thinking = os.getenv("GEMINI_THINKING_LEVEL", DEFAULT_THINKING_LEVEL).strip()
    candidates = [primary] + [m for m in FALLBACK_MODELS if m != primary]
    last_exc: Exception | None = None

    if get_api_key():
        for model_name in candidates:
            try:
                response = model(model_name, thinking, bind_tools=True).invoke(
                    [("system", SYSTEM_PROMPT), ("human", json.dumps(data, ensure_ascii=False))]
                )
                if response.tool_calls:
                    call = response.tool_calls[0]
                    if _already_succeeded(data["observations"], call["name"]):
                        final_resp = model(model_name, thinking, bind_tools=False).invoke(
                            [
                                ("system", SYSTEM_PROMPT),
                                ("human", json.dumps(data, ensure_ascii=False) + "\n\nNote: Answer directly from observations without tools."),
                            ]
                        )
                        return {"answer": _extract_text(final_resp.content) or "Could you clarify your SDG 12 scenario?", "model": model_name}
                    return {"tool": call["name"], "args": call["args"], "model": model_name}
                if getattr(response, "invalid_tool_calls", None):
                    return {"answer": "I couldn't read the tool request cleanly. Please rephrase your scenario.", "model": model_name}
                return {"answer": _extract_text(response.content) or "Could you clarify your SDG 12 scenario?", "model": model_name}
            except Exception as exc:
                last_exc = exc
                if not _is_transient_error(exc):
                    raise
                time.sleep(0.8)

    if get_deepseek_key():
        return _call_deepseek(data, allow_tools=True)
    if last_exc:
        raise last_exc
    return {"answer": "The model could not respond right now. Please try again shortly."}
