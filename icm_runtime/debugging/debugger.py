"""
Interactive Debugger and Breakpoint Controller.
Implements Section 6.2 of ICM paper (Breakpoints in Markdown & Interactive Inspection).
"""

from __future__ import annotations
from typing import Dict, List, Optional, Set, Callable
from icm_runtime.core.models import StageStatus, StageContract


class DebuggerState:
    def __init__(self):
        self.active_breakpoints: Set[str] = set()
        self.paused: bool = False
        self.paused_stage_id: Optional[str] = None
        self.paused_breakpoint_name: Optional[str] = None
        self.step_mode: bool = False
        self.inspection_data: Dict[str, Any] = {}


class InteractiveDebugger:
    """Manages breakpoint hooks, step-by-step execution, and live state inspection."""

    def __init__(self):
        self.state = DebuggerState()
        self._pause_callbacks: List[Callable[[str, str], None]] = []

    def set_breakpoint(self, breakpoint_id: str) -> None:
        self.state.active_breakpoints.add(breakpoint_id)

    def remove_breakpoint(self, breakpoint_id: str) -> None:
        self.state.active_breakpoints.discard(breakpoint_id)

    def clear_breakpoints(self) -> None:
        self.state.active_breakpoints.clear()

    def enable_step_mode(self, enabled: bool = True) -> None:
        self.state.step_mode = enabled

    def should_pause(self, stage_id: str, bp_name: str) -> bool:
        if self.state.step_mode:
            return True
        return bp_name in self.state.active_breakpoints or stage_id in self.state.active_breakpoints

    def pause(self, stage_id: str, bp_name: str, inspection_data: Optional[Dict[str, Any]] = None) -> None:
        self.state.paused = True
        self.state.paused_stage_id = stage_id
        self.state.paused_breakpoint_name = bp_name
        self.state.inspection_data = inspection_data or {}
        for cb in self._pause_callbacks:
            try:
                cb(stage_id, bp_name)
            except Exception:
                pass

    def resume(self) -> None:
        self.state.paused = False
        self.state.paused_stage_id = None
        self.state.paused_breakpoint_name = None

    def on_pause(self, callback: Callable[[str, str], None]) -> None:
        self._pause_callbacks.append(callback)
