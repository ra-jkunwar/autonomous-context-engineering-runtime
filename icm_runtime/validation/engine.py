"""
Validation Engine: Orchestrates multi-dimensional validation of stage artifacts.
"""

from __future__ import annotations
from pathlib import Path
from typing import Dict, List, Optional
from icm_runtime.core.models import (
    StageContract,
    ValidationResult,
    ValidationCheckResult,
    ValidationDimension,
    FailureType,
)
from icm_runtime.validation.rules import ValidationRuleEvaluator
from icm_runtime.validation.classifier import FailureClassifier


class ValidationEngine:
    """Orchestrates comprehensive 6-dimension validation for any stage output."""

    @classmethod
    def validate_stage_outputs(
        cls,
        contract: StageContract,
        stage_dir: Path,
        workspace_root: Path,
        produced_files: Dict[str, str],
        exception: Optional[Exception] = None,
    ) -> ValidationResult:
        result = ValidationResult(passed=True)
        output_dir = stage_dir / "output"

        # If an exception happened during execution
        if exception:
            result.passed = False
            result.failure_type = FailureClassifier.classify([], exception=exception)
            result.summary = f"Execution exception: {str(exception)}"
            return result

        # 1. Implicit Structural Check: Expected output files exist
        for expected_out in contract.outputs:
            target_path = output_dir / expected_out.filename
            exists = target_path.exists() and target_path.stat().st_size > 0
            check = ValidationCheckResult(
                rule_id=f"struct_exist_{expected_out.filename}",
                dimension=ValidationDimension.STRUCTURAL,
                passed=exists,
                message=f"Output artifact '{expected_out.filename}' exists on disk" if exists else f"Missing required output artifact: '{expected_out.filename}'",
            )
            result.add_check(check)

        # 2. Run Explicit Validation Rules from Contract
        for rule in contract.validation_rules:
            check = ValidationRuleEvaluator.evaluate(
                rule=rule,
                output_dir=output_dir,
                workspace_root=workspace_root,
                produced_files=produced_files,
            )
            result.add_check(check)

        # Classify Failure if not passed
        failed_checks = [c for c in result.checks if not c.passed and c.severity == "error"]
        if failed_checks:
            result.passed = False
            result.failure_type = FailureClassifier.classify(failed_checks)
            fail_descs = "; ".join([c.message for c in failed_checks[:3]])
            result.summary = f"Stage validation failed ({result.failure_type.value}): {fail_descs}"
        else:
            result.passed = True
            result.summary = f"All {len(result.checks)} validation checks passed successfully."

        return result
