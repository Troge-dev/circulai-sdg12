"""Declare each callable tool once. Its schema also validates incoming arguments."""

from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel


@dataclass(frozen=True)
class Tool:
    description: str
    inputs: type[BaseModel]
    run: Callable

    def declaration(self, name):
        return {
            "name": name,
            "description": self.description,
            "parameters": self.inputs.model_json_schema(),
        }


# TODO: For each project tool, put its implementation in tools/, write its input
# model, import the function here, and add one Tool entry. Use function parameter
# names that match the input fields. Return small, JSON-compatible results.
# Start with read-only tools. For actions that change data, enforce permission
# and confirmation in Python before performing the action.
# Use the exposed tool name as each dictionary key. Each value must be a Tool
# with a description, a Pydantic input model, and your implementation function.
# Define input models with extra="forbid", validate required fields, and match
# field names to the function's parameters.
TOOLS: dict[str, Tool] = {}
