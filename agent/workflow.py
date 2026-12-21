"""LangGraph decide -> tool -> decide workflow."""

import json
import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agent.controller import choose
from tools.registry import TOOLS

MAX_DECISIONS = 4
logger = logging.getLogger(__name__)


class State(TypedDict):
    """Tracks one conversation turn inside the graph."""

    query: str
    history: list[dict]
    observations: list[dict]
    decision: dict
    steps: int
    answer: str
    model_used: str


def decide(state: State) -> dict:
    """Asks the controller for the next tool call or final reply."""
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


def execute_tool(state: State) -> dict:
    """Validates tool arguments and runs the requested tool."""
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


def next_step(state: State) -> str:
    """Ends the graph once an answer is ready, otherwise runs the chosen tool."""
    return "finish" if state["answer"] else "tool"


builder = StateGraph(State)
builder.add_node("decide", decide)
builder.add_node("tool", execute_tool)
builder.add_edge(START, "decide")
builder.add_conditional_edges("decide", next_step, {"finish": END, "tool": "tool"})
builder.add_edge("tool", "decide")
graph = builder.compile()


def reply(query: str, history: list[dict]) -> dict:
    """Runs the graph for one user message and returns the answer and tools used."""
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
        "steps": result["steps"],
        "model": result.get("model_used", ""),
    }
