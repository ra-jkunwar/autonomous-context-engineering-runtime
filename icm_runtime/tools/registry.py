"""
Deterministic Tool Registry and Execution Dispatcher.
"""

from __future__ import annotations
from typing import Dict, Any, Callable, Optional, List
from pydantic import BaseModel


class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any]


class ToolRegistry:
    """Registry of deterministic tools that execute code rather than calling LLMs."""

    def __init__(self):
        self._tools: Dict[str, Callable] = {}
        self._definitions: Dict[str, ToolDefinition] = {}

    def register(self, name: str, description: str, func: Callable, params: Optional[Dict[str, Any]] = None) -> None:
        self._tools[name] = func
        self._definitions[name] = ToolDefinition(
            name=name,
            description=description,
            parameters=params or {},
        )

    def execute(self, name: str, **kwargs) -> Any:
        if name not in self._tools:
            raise KeyError(f"Deterministic tool '{name}' is not registered.")
        return self._tools[name](**kwargs)

    def list_tools(self) -> List[ToolDefinition]:
        return list(self._definitions.values())

    def has_tool(self, name: str) -> bool:
        return name in self._tools


# Global tool registry instance
default_tool_registry = ToolRegistry()
