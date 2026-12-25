# LangGraph decide -> tool -> decide workflow.

import json
import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agent.controller import choose
from tools.registry import TOOLS

MAX_DECISIONS = 4
logger = logging.getLogger(__name__)


# Holds the per-turn state passed between LangGraph nodes.
class State(TypedDict):
    query: str
    history: list[dict]
    observations: list[dict]
    decision: dict
    steps: int
    answer: str
    model_used: str


# Requests the next tool call or final answer from the controller.
def decide(state: State) -> dict:
    if state["steps"] >= MAX_DECISIONS:
        return {"answer": "I reached my step limit (4/4). Please ask for one audit step at a time."}
    try:
        decision = choose(state)
    except Exception as error:
        logger.warning("Model request failed (%s)", type(error).__name__)
        return {"answer": "The model could not respond right now. Please try again shortly or check server settings."}
    return {
        "decision": decision,
        "answer": decision.get("answer", ""),
        "model_used": decision.get("model", state.get("model_used", "")),
        "steps": state["steps"] + 1,
    }


# Validates arguments with Pydantic and executes the chosen tool.
def execute_tool(state: State) -> dict:
    decision = state["decision"]
    name = decision["tool"]
    tool = TOOLS.get(name)
    if tool is None:
        result = {"status": "error", "detail": f"Tool '{name}' is not available."}
    else:
        try:
            args = tool.inputs.model_validate(decision["args"])
            result = tool.run(**args.model_dump())
            if len(json.dumps(result, ensure_ascii=False)) > 4000:
                result = {"status": "error", "detail": "The tool result is too large. Narrow the query."}
        except ValidationError as exc:
            result = {"status": "error", "detail": f"Invalid tool inputs: {exc.errors()[0]['msg']}"}
        except ValueError as exc:
            result = {"status": "error", "detail": str(exc)}
        except Exception as error:
            logger.warning("Tool %s failed (%s)", name, type(error).__name__)
            result = {"status": "error", "detail": "The tool failed. Check the supplied inputs."}
    return {"observations": state["observations"] + [{"tool": name, "result": result}]}


# Ends the graph when an answer exists; otherwise runs the chosen tool.
def next_step(state: State) -> str:
    return "finish" if state["answer"] else "tool"


# Collects deduplicated RAG citations from tool observations.
def _extract_sources(observations: list[dict]) -> list[dict]:
    sources: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for item in observations:
        if item.get("tool") != "search_sdg_policy":
            continue
        result = item.get("result")
        matches = result.get("matches", []) if isinstance(result, dict) else []
        for match in matches:
            src = match.get("source", "")
            page = int(match.get("page", 1) or 1)
            if src and (src, page) not in seen:
                seen.add((src, page))
                sources.append({"source": src, "page": page, "collection": match.get("collection", "")})
    return sources


builder = StateGraph(State)
builder.add_node("decide", decide)
builder.add_node("tool", execute_tool)
builder.add_edge(START, "decide")
builder.add_conditional_edges("decide", next_step, {"finish": END, "tool": "tool"})
builder.add_edge("tool", "decide")
graph = builder.compile()


# Runs one turn through LangGraph and returns the final payload.
def reply(query: str, history: list[dict]) -> dict:
    result = graph.invoke(
        {
            "query": query,
            "history": history,
            "observations": [],
            "decision": {},
            "steps": 0,
            "answer": "",
            "model_used": "",
        }
    )
    return {
        "answer": result["answer"][:4000],
        "tools": [item["tool"] for item in result["observations"]],
        "sources": _extract_sources(result["observations"]),
        "steps": result["steps"],
        "model": result.get("model_used", ""),
    }
