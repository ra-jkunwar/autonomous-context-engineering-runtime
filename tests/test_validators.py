"""
Unit tests for Multi-Dimensional Validation Engine and Failure Classifier.
"""

from pathlib import Path
from icm_runtime.core.models import (
    StageContract,
    ValidationRule,
    ValidationDimension,
    FailureType,
    StageOutput,
)
from icm_runtime.validation.engine import ValidationEngine
from icm_runtime.validation.classifier import FailureClassifier


def test_validation_engine_success(tmp_path):
    stage_dir = tmp_path / "01_test"
    stage_dir.mkdir()
    out_dir = stage_dir / "output"
    out_dir.mkdir()
    (out_dir / "doc.md").write_text("# Overview\nValid word count content here.", encoding="utf-8")

    contract = StageContract(
        stage_id="01_test",
        order=1,
        title="Test",
        outputs=[StageOutput(filename="doc.md")],
        validation_rules=[
            ValidationRule(
                id="r1",
                dimension=ValidationDimension.CONSTRAINTS,
                name="word_count",
                description="Word count check",
                rule_type="word_count",
                params={"min": 3, "max": 100, "target": "doc.md"},
            )
        ],
    )

    res = ValidationEngine.validate_stage_outputs(
        contract=contract,
        stage_dir=stage_dir,
        workspace_root=tmp_path,
        produced_files={"doc.md": "# Overview\nValid word count content here."},
    )

    assert res.passed is True
    assert res.failure_type is None


def test_validation_engine_failure_classification(tmp_path):
    stage_dir = tmp_path / "01_test"
    stage_dir.mkdir()
    out_dir = stage_dir / "output"
    out_dir.mkdir()
    (out_dir / "doc.md").write_text("Short", encoding="utf-8")

    contract = StageContract(
        stage_id="01_test",
        order=1,
        title="Test",
        outputs=[StageOutput(filename="doc.md")],
        validation_rules=[
            ValidationRule(
                id="r1",
                dimension=ValidationDimension.CONSTRAINTS,
                name="word_count",
                description="Word count check",
                rule_type="word_count",
                params={"min": 50, "max": 100, "target": "doc.md"},
            )
        ],
    )

    res = ValidationEngine.validate_stage_outputs(
        contract=contract,
        stage_dir=stage_dir,
        workspace_root=tmp_path,
        produced_files={"doc.md": "Short"},
    )

    assert res.passed is False
    assert res.failure_type == FailureType.PROMPT_FAILURE
