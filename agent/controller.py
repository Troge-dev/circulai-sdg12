"""Calls Gemini with automatic fallback and stops repeat tool loops."""

import json
import os
import time
from functools import lru_cache
from typing import Any

from langchain_google_genai import ChatGoogleGenerativeAI

from agent.prompt import SYSTEM_PROMPT
from tools.registry import TOOLS

DEFAULT_MODEL = "gemini-4-hydrogen"
DEFAULT_THINKING_LEVEL = "low"
FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite")


def get_api_key() -> str:
    """Reads the Gemini API key from environment variables."""
    for name in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GOOGLE_API_KEY"):
        val = os.getenv(name, "").strip()
        if val and "your_" not in val.lower():
            return val
    return ""


@lru_cache(maxsize=6)
def model(model_name: str = DEFAULT_MODEL, thinking_level: str = DEFAULT_THINKING_LEVEL, *, bind_tools: bool = True):
    """Creates and caches a Gemini chat client."""
    key = get_api_key()
    if not key:
        raise ValueError("Set GEMINI_API_KEY in .env.")

    kwargs: dict[str, Any] = {
        "model": model_name,
        "api_key": key,
        "temperature": 0.1,
        "max_retries": 1,
        "timeout": 45,
        "max_output_tokens": 1100,
    }
    if model_name.startswith("gemini-4") and thinking_level:
        kwargs["thinking_level"] = thinking_level

    llm = ChatGoogleGenerativeAI(**kwargs)
    if bind_tools and TOOLS:
        return llm.bind_tools([tool.declaration(name) for name, tool in TOOLS.items()])
    return llm


def _is_transient_error(exc: Exception) -> bool:
    """Checks if a model error is a temporary quota or server issue."""
    msg = f"{type(exc).__name__} {exc}".upper()
    return any(
        code in msg
        for code in (
            "503", "429", "504", "500",
            "UNAVAILABLE", "RESOURCE_EXHAUSTED", "DEADLINE_EXCEEDED",
            "OVERLOADED", "QUOTA", "RATE", "GOOGLEAPIERROR", "INTERNAL",
            "TIMEOUT", "READTIMEOUT", "CONNECTTIMEOUT",
        )
    )


def _extract_text(content: Any) -> str:
    """Converts model response content into plain text."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        pieces = [
            block["text"]
            for block in content
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
        ]
        return "\n".join(pieces).strip()
    return str(content or "").strip()


def _already_succeeded(observations: list[dict], tool_name: str) -> bool:
    """Checks if a tool already ran cleanly during the current turn."""
    for item in observations:
        if item.get("tool") == tool_name:
            res = item.get("result")
            if isinstance(res, dict) and res.get("status") != "error":
                return True
    return False


def choose(state: dict) -> dict:
    """Gets the next tool call or final answer from Gemini."""
    if not SYSTEM_PROMPT.strip() or not get_api_key():
        return {"answer": "Set your project instructions in agent/prompt.py and add GEMINI_API_KEY to .env to begin."}

    primary = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    thinking = os.getenv("GEMINI_THINKING_LEVEL", DEFAULT_THINKING_LEVEL).strip()
    candidates = [primary] + [m for m in FALLBACK_MODELS if m != primary]

    observations = state.get("observations", [])
    data = {key: state[key] for key in ("query", "history", "observations")}
    last_exc: Exception | None = None

    for model_name in candidates:
        try:
            response = model(model_name, thinking, bind_tools=True).invoke(
                [("system", SYSTEM_PROMPT), ("human", json.dumps(data, ensure_ascii=False))]
            )
            if response.tool_calls:
                call = response.tool_calls[0]
                if _already_succeeded(observations, call["name"]):
                    final_resp = model(model_name, thinking, bind_tools=False).invoke(
                        [
                            ("system", SYSTEM_PROMPT),
                            (
                                "human",
                                json.dumps(data, ensure_ascii=False)
                                + "\n\nNote: All needed tool results are already in observations. Answer the user directly from observations without calling tools.",
                            ),
                        ]
                    )
                    return {
                        "answer": _extract_text(final_resp.content) or "Could you clarify your SDG 12 scenario?",
                        "model": model_name,
                    }
                return {"tool": call["name"], "args": call["args"], "model": model_name}
            if getattr(response, "invalid_tool_calls", None):
                return {
                    "answer": "I couldn't read the tool request cleanly. Please rephrase your scenario.",
                    "model": model_name,
                }
            return {
                "answer": _extract_text(response.content) or "Could you clarify your SDG 12 scenario?",
                "model": model_name,
            }
        except Exception as exc:
            last_exc = exc
            if not _is_transient_error(exc):
                raise
            time.sleep(1.0)

    if last_exc:
        raise last_exc
    return {"answer": "The model could not respond right now. Please try again shortly."}
