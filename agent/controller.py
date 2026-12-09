"""Ask the model what to do next. Only the workflow executes tools."""

import json
import os
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from agent.prompt import SYSTEM_PROMPT
from tools.registry import TOOLS


@lru_cache(maxsize=1)
def model():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise ValueError("Set GEMINI_API_KEY in .env.")
    llm = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
        api_key=key,
        max_retries=0,
        timeout=25,
        max_output_tokens=800,
    )
    if TOOLS:
        return llm.bind_tools([tool.declaration(name) for name, tool in TOOLS.items()])
    return llm


def choose(state):
    # Keep the page usable while you configure your project.
    if not SYSTEM_PROMPT.strip() or not os.getenv("GEMINI_API_KEY", "").strip():
        return {"answer": "Set your project instructions in agent/prompt.py and add your Gemini key to .env to begin."}

    # The model sees a bounded snapshot. Observations belong to this turn only.
    data = {key: state[key] for key in ("query", "history", "observations")}
    response = model().invoke([
        ("system", SYSTEM_PROMPT),
        ("human", json.dumps(data, ensure_ascii=False)),
    ])
    if response.tool_calls:
        # The graph runs one action per decision and sends its result back.
        call = response.tool_calls[0]
        return {"tool": call["name"], "args": call["args"]}
    if getattr(response, "invalid_tool_calls", None):
        return {"answer": "I couldn't read the tool request. Please rephrase your question."}
    content = response.content
    if isinstance(content, list):
        content = "\n".join(
            block["text"] for block in content
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
        )
    return {"answer": str(content or "").strip() or "Could you clarify what you need?"}
