"""
Unit tests for Autonomous Self-Healing Supervisor, Diagnoser, and Sandbox.
"""

from pathlib import Path
from icm_runtime.core.models import (
    StageContract,
    ValidationResult,
    ValidationCheckResult,
    ValidationDimension,
    FailureType,
)
from icm_runtime.self_healing.diagnoser import RootCauseDiagnoser
from icm_runtime.self_healing.patcher import SourcePatcher
from icm_runtime.self_healing.supervisor import SelfHealingSupervisor


def test_diagnoser_hypotheses():
    contract = StageContract(stage_id="02_script", order=2, title="Script")
    val_res = ValidationResult(
        passed=False,
        failure_type=FailureType.PROMPT_FAILURE,
        checks=[
            ValidationCheckResult(
                rule_id="r1",
                dimension=ValidationDimension.CONSTRAINTS,
                passed=False,
                message="Forbidden phrase detected.",
                details={"found": ["in conclusion"]},
            )
        ],
    )

    hypotheses = RootCauseDiagnoser.diagnose("02_script", contract, val_res)
    assert len(hypotheses) > 0
    assert hypotheses[0].failure_type == FailureType.PROMPT_FAILURE


def test_patch_generator(tmp_path):
    stg_dir = tmp_path / "stages" / "02_script"
    stg_dir.mkdir(parents=True)
    contract_file = stg_dir / "CONTEXT.md"
    contract_file.write_text("# Script\n\n## Process\nWrite script.\n", encoding="utf-8")

    contract = StageContract(stage_id="02_script", order=2, title="Script")
    val_res = ValidationResult(
        passed=False,
        failure_type=FailureType.PROMPT_FAILURE,
        checks=[
            ValidationCheckResult(
                rule_id="r1",
                dimension=ValidationDimension.CONSTRAINTS,
                passed=False,
                message="Word count violation.",
                details={"min": 300, "max": 1000},
            )
        ],
    )

    hypotheses = RootCauseDiagnoser.diagnose("02_script", contract, val_res)
    patch = SourcePatcher.generate_patch(
        workspace_root=tmp_path,
        hypothesis=hypotheses[0],
        contract=contract,
        validation_result=val_res,
    )

    assert patch is not None
    assert "Strictly ensure output length" in patch.patched_content
    assert "diff" in patch.diff_summary or "---" in patch.diff_summary
