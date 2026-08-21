"""
Unit tests for Stage Contract parsing and serialization.
"""

from icm_runtime.core.stage_contract import StageContractParser
from icm_runtime.core.models import ContextLayer, ValidationDimension


SAMPLE_MARKDOWN = """# Stage 02: Script Generation

## Description
Converts synthesized research into a 3-act narrative script.

## Inputs
- Layer 4 (working): ../01_research/output/research_brief.md
- Layer 3 (reference): ../../_config/voice.md
- Layer 3 (reference): references/structure.md [sections: Act 1, Act 2]

## Process
Write a 3-part script based on the research brief.
Adhere strictly to voice.md.

## Outputs
- script_draft.md -> output/

## Verification
- [STRUCTURAL] type: file_exists, target: script_draft.md
- [CONSTRAINTS] type: word_count, min: 200, max: 1500
- [CROSS_STAGE] type: cross_stage_match, source_stage: 01_research, source_file: research_brief.md, target_file: script_draft.md

## Breakpoints
- after_hook_generated
"""


def test_parse_stage_contract():
    contract = StageContractParser.parse_markdown(SAMPLE_MARKDOWN, stage_id="02_script", order=2)
    assert contract.stage_id == "02_script"
    assert contract.order == 2
    assert contract.title == "Stage 02: Script Generation"
    assert len(contract.inputs) == 3
    assert contract.inputs[0].layer == ContextLayer.L4_WORKING
    assert contract.inputs[1].layer == ContextLayer.L3_REFERENCE
    assert contract.inputs[2].sections == ["Act 1", "Act 2"]

    assert len(contract.outputs) == 1
    assert contract.outputs[0].filename == "script_draft.md"
    assert contract.outputs[0].target_dir == "output"

    assert len(contract.validation_rules) == 3
    assert contract.validation_rules[0].dimension == ValidationDimension.STRUCTURAL
    assert contract.validation_rules[1].dimension == ValidationDimension.CONSTRAINTS
    assert contract.validation_rules[2].dimension == ValidationDimension.CROSS_STAGE

    assert len(contract.breakpoints) == 1
    assert contract.breakpoints[0] == "after_hook_generated"


def test_contract_roundtrip_serialization():
    contract = StageContractParser.parse_markdown(SAMPLE_MARKDOWN, stage_id="02_script", order=2)
    serialized = StageContractParser.serialize_to_markdown(contract)
    assert "## Inputs" in serialized
    assert "## Process" in serialized
    assert "## Outputs" in serialized
    assert "## Verification" in serialized
