"""
Pattern Learning and Continuous Optimization Tracker.
Implements Section 6.3 & Learning Guidelines (Tracking repeated patterns across runs).
"""

from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field


class ObservedPattern(BaseModel):
    pattern_id: str
    stage_id: str
    pattern_type: str                 # "RECURRING_HUMAN_EDIT", "REPEATED_VALIDATOR_FAILURE", "EXCESSIVE_TOKENS", "STAGE_LATENCY"
    occurrence_count: int = 1
    description: str
    first_seen: float = Field(default_factory=time.time)
    last_seen: float = Field(default_factory=time.time)
    suggested_intervention: str


class LearningTracker:
    """Tracks longitudinal performance patterns and generates self-improvement proposals."""

    def __init__(self, workspace_root: Path):
        self.workspace_root = Path(workspace_root)
        self.history_file = self.workspace_root / ".icm_learning_history.json"
        self.patterns: Dict[str, ObservedPattern] = self._load_history()

    def _load_history(self) -> Dict[str, ObservedPattern]:
        if self.history_file.exists():
            try:
                data = json.loads(self.history_file.read_text(encoding="utf-8"))
                return {k: ObservedPattern(**v) for k, v in data.items()}
            except Exception:
                return {}
        return {}

    def save_history(self) -> None:
        try:
            data = {k: v.model_dump() for k, v in self.patterns.items()}
            self.history_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def record_human_edit(self, stage_id: str, filename: str, diff_summary: str) -> Optional[ObservedPattern]:
        """Detects if humans are consistently editing the same stage outputs."""
        pid = f"edit_{stage_id}_{filename}"
        if pid in self.patterns:
            pat = self.patterns[pid]
            pat.occurrence_count += 1
            pat.last_seen = time.time()
            if pat.occurrence_count >= 3:
                pat.suggested_intervention = (
                    f"Frequent human edits on '{filename}'. Propose updating {stage_id}/CONTEXT.md "
                    f"process rules with constraints learned from edits."
                )
        else:
            pat = ObservedPattern(
                pattern_id=pid,
                stage_id=stage_id,
                pattern_type="RECURRING_HUMAN_EDIT",
                description=f"Human edited artifact '{filename}' in stage {stage_id}.",
                suggested_intervention="Monitor for repeated edits before modifying stage contract.",
            )
            self.patterns[pid] = pat

        self.save_history()
        return pat

    def record_validator_failure(self, stage_id: str, failure_type: str, rule_name: str) -> Optional[ObservedPattern]:
        """Tracks repeated validator failures to signal prompt or reference rule improvements."""
        pid = f"val_fail_{stage_id}_{rule_name}"
        if pid in self.patterns:
            pat = self.patterns[pid]
            pat.occurrence_count += 1
            pat.last_seen = time.time()
            if pat.occurrence_count >= 2:
                pat.suggested_intervention = (
                    f"Repeated validation failure for '{rule_name}' ({failure_type}). "
                    f"Recommend permanent contract amendment in {stage_id}/CONTEXT.md."
                )
        else:
            pat = ObservedPattern(
                pattern_id=pid,
                stage_id=stage_id,
                pattern_type="REPEATED_VALIDATOR_FAILURE",
                description=f"Validator failure on rule '{rule_name}' in stage {stage_id}.",
                suggested_intervention="Auto-healer can sandbox and promote a contract patch.",
            )
            self.patterns[pid] = pat

        self.save_history()
        return pat

    def get_actionable_proposals(self) -> List[ObservedPattern]:
        """Returns patterns that have crossed the threshold for proactive intervention."""
        return [p for p in self.patterns.values() if p.occurrence_count >= 2]
