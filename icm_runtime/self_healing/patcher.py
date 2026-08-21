"""
Source-Level Patcher for Stage Contracts and Reference Rules.
Implements 'Configure the Factory, Not the Product' and 'Source Integrity'.
"""

from __future__ import annotations
import uuid
from pathlib import Path
from typing import Optional, List
from icm_runtime.core.models import (
    RootCauseHypothesis,
    HealingPatch,
    StageContract,
    ValidationResult,
    ValidationDimension,
)
from icm_runtime.tools.builtins import calculate_diff


class SourcePatcher:
    """Generates candidate source-level patches (modifying CONTEXT.md or _config/ files)."""

    @classmethod
    def generate_patch(
        cls,
        workspace_root: Path,
        hypothesis: RootCauseHypothesis,
        contract: StageContract,
        validation_result: ValidationResult,
    ) -> Optional[HealingPatch]:
        target_file_rel = hypothesis.source_file
        target_path = workspace_root / target_file_rel

        if not target_path.exists():
            return None

        original_content = target_path.read_text(encoding="utf-8")
        patched_content = original_content

        failed_checks = [c for c in validation_result.checks if not c.passed]

        # Patch Type 1: Contract Amendment
        if hypothesis.recommended_patch_type == "CONTRACT_AMENDMENT":
            additional_constraints = []
            for c in failed_checks:
                if c.dimension == ValidationDimension.CONSTRAINTS:
                    if "word count" in c.message.lower():
                        details = c.details
                        min_w = details.get("min", 200)
                        max_w = details.get("max", 1500)
                        additional_constraints.append(f"- Strictly ensure output length is between {min_w} and {max_w} words.")
                    elif "forbidden" in c.message.lower():
                        found = c.details.get("found", [])
                        additional_constraints.append(f"- NEVER use forbidden phrases: {', '.join(found)}.")
                elif c.dimension == ValidationDimension.STRUCTURAL:
                    missing = c.details.get("missing", [])
                    if missing:
                        additional_constraints.append(f"- You MUST include explicit Markdown headings for: {', '.join(missing)}.")

            if not additional_constraints:
                additional_constraints.append("- Format outputs strictly according to required specification without fluff.")

            patch_snippet = "\n### Auto-Remediation & Strict Constraints\n" + "\n".join(additional_constraints) + "\n"

            # Inject into Process section
            if "## Process" in original_content:
                parts = original_content.split("## Process", 1)
                patched_content = parts[0] + "## Process" + patch_snippet + parts[1]
            else:
                patched_content = original_content + "\n" + patch_snippet

        # Patch Type 2: Reference Rule Update
        elif hypothesis.recommended_patch_type == "RULE_UPDATE":
            rule_additions = [
                "\n## Negative Style Constraints (Auto-Healed)",
                "- Do NOT use cliches, conversational fillers, or boilerplate summaries.",
                "- Prohibit terms: 'in conclusion', 'furthermore', 'it is important to note'.",
            ]
            patched_content = original_content.strip() + "\n\n" + "\n".join(rule_additions) + "\n"

        if patched_content == original_content:
            return None

        diff = calculate_diff(original_content, patched_content, fromfile=f"a/{target_file_rel}", tofile=f"b/{target_file_rel}")

        return HealingPatch(
            id=f"patch_{uuid.uuid4().hex[:6]}",
            hypothesis_id=hypothesis.id,
            target_file=target_file_rel,
            original_content=original_content,
            patched_content=patched_content,
            diff_summary=diff,
            reason=hypothesis.rationale,
        )
