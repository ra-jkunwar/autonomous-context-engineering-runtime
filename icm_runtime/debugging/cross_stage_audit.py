"""
Cross-Stage Trace Verification and Alignment Auditor.
Implements Section 6.2 of ICM paper (Cross-stage trace verification).
"""

from __future__ import annotations
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from pydantic import BaseModel


class AlignmentIssue(BaseModel):
    issue_type: str                   # "TIMING_DRIFT", "CONCEPT_MISSING", "TERMINOLOGY_MISMATCH", "LENGTH_DISCREPANCY"
    severity: str                     # "warning", "error"
    earlier_stage_id: str
    later_stage_id: str
    description: str
    source_snippet: str
    target_snippet: str


class CrossStageAuditReport(BaseModel):
    aligned: bool
    score: float                      # 0.0 to 1.0
    issues: List[AlignmentIssue]
    summary: str


class CrossStageAuditor:
    """
    Compares downstream stage outputs (e.g. stage 03 video specification)
    with upstream stage outputs (e.g. stage 01 research, stage 02 script)
    to catch drift before human review.
    """

    @classmethod
    def audit(
        cls,
        upstream_stage_id: str,
        upstream_text: str,
        downstream_stage_id: str,
        downstream_text: str,
    ) -> CrossStageAuditReport:
        issues: List[AlignmentIssue] = []

        # 1. Concept preservation check
        up_words = set(w.lower() for w in re.findall(r"\b[A-Za-z]{4,}\b", upstream_text))
        down_words = set(w.lower() for w in re.findall(r"\b[A-Za-z]{4,}\b", downstream_text))

        # Check key terms in upstream headings
        up_headers = re.findall(r"^#+\s+(.+)$", upstream_text, re.MULTILINE)
        for h in up_headers:
            header_words = [w.lower() for w in re.findall(r"\b[A-Za-z]{4,}\b", h)]
            if header_words and not any(hw in down_words for hw in header_words):
                issues.append(
                    AlignmentIssue(
                        issue_type="CONCEPT_MISSING",
                        severity="warning",
                        earlier_stage_id=upstream_stage_id,
                        later_stage_id=downstream_stage_id,
                        description=f"Key section '{h}' from {upstream_stage_id} is missing from {downstream_stage_id}.",
                        source_snippet=h,
                        target_snippet="",
                    )
                )

        # 2. Timing / scene structure alignment (if applicable)
        up_scenes = re.findall(r"(?:Act|Scene|Slide)\s*(\d+)", upstream_text, re.IGNORECASE)
        down_scenes = re.findall(r"(?:Act|Scene|Slide)\s*(\d+)", downstream_text, re.IGNORECASE)

        if up_scenes and down_scenes:
            if set(up_scenes) != set(down_scenes):
                issues.append(
                    AlignmentIssue(
                        issue_type="TIMING_DRIFT",
                        severity="error",
                        earlier_stage_id=upstream_stage_id,
                        later_stage_id=downstream_stage_id,
                        description=f"Structural mismatch: {upstream_stage_id} has {len(set(up_scenes))} parts, but {downstream_stage_id} specifies {len(set(down_scenes))} parts.",
                        source_snippet=f"Parts: {', '.join(sorted(set(up_scenes)))}",
                        target_snippet=f"Parts: {', '.join(sorted(set(down_scenes)))}",
                    )
                )

        score = max(0.0, 1.0 - (len(issues) * 0.2))
        aligned = len([i for i in issues if i.severity == "error"]) == 0

        summary = f"Cross-stage audit between {upstream_stage_id} and {downstream_stage_id}: score {round(score*100)}%, {len(issues)} issues detected."

        return CrossStageAuditReport(
            aligned=aligned,
            score=score,
            issues=issues,
            summary=summary,
        )
