"""
Failure classification engine for root cause diagnosis.
"""

from __future__ import annotations
from typing import List, Optional
from icm_runtime.core.models import FailureType, ValidationCheckResult, ValidationDimension


class FailureClassifier:
    """
    Classifies validation failures into explicit diagnostic categories:
    - TRANSIENT: Rate limits, network glitches
    - TOOL_FAILURE: Deterministic code error
    - CONTEXT_FAILURE: Missing input file, empty context
    - PROMPT_FAILURE: Missing headers, word count violation, format mismatch
    - REFERENCE_FAILURE: Rule contradiction in Layer 3
    - UPSTREAM_ARTIFACT_FAILURE: Corrupted or missing upstream stage output
    - LOGIC_FAILURE: Cross-stage semantic drift, timing mismatch
    - UNKNOWN: Unclassified error
    """

    @classmethod
    def classify(
        cls,
        failed_checks: List[ValidationCheckResult],
        exception: Optional[Exception] = None,
    ) -> FailureType:
        if exception:
            err_msg = str(exception).lower()
            if any(t in err_msg for t in ["rate limit", "timeout", "connection reset", "503", "429"]):
                return FailureType.TRANSIENT
            if any(t in err_msg for t in ["tool", "script", "command"]):
                return FailureType.TOOL_FAILURE
            if any(t in err_msg for t in ["filenotfound", "no such file", "missing input"]):
                return FailureType.CONTEXT_FAILURE
            return FailureType.LOGIC_FAILURE

        if not failed_checks:
            return FailureType.UNKNOWN

        # Examine failed check dimensions and rule types
        dimensions = [c.dimension for c in failed_checks]
        messages = " ".join([c.message.lower() for c in failed_checks])

        if ValidationDimension.CROSS_STAGE in dimensions:
            return FailureType.LOGIC_FAILURE

        if any("upstream" in c.message.lower() or "missing input" in c.message.lower() for c in failed_checks):
            return FailureType.UPSTREAM_ARTIFACT_FAILURE

        if ValidationDimension.STRUCTURAL in dimensions:
            if "file not found" in messages or "missing output" in messages:
                return FailureType.CONTEXT_FAILURE
            return FailureType.PROMPT_FAILURE

        if ValidationDimension.CONSTRAINTS in dimensions:
            if "forbidden" in messages or "word count" in messages or "header" in messages:
                return FailureType.PROMPT_FAILURE
            return FailureType.REFERENCE_FAILURE

        if ValidationDimension.SEMANTIC in dimensions:
            if "voice" in messages or "tone" in messages or "style" in messages:
                return FailureType.REFERENCE_FAILURE
            return FailureType.PROMPT_FAILURE

        return FailureType.PROMPT_FAILURE
