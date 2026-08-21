"""
Unit tests for Semantic Provenance and Cross-Stage Audit.
"""

from icm_runtime.core.models import StageContract, ContextLayer
from icm_runtime.debugging.provenance import ProvenanceTracer
from icm_runtime.debugging.cross_stage_audit import CrossStageAuditor


def test_provenance_tracer():
    contract = StageContract(
        stage_id="02_script",
        order=2,
        title="Script",
        process_instructions="Write a 3-act script matching the voice.",
    )
    content = "# Script\n\n## Act 1: Hook\nThis is a long introductory sentence describing the problem.\n\n## Act 2: Solution\nFilesystem architecture provides superior transparency."
    layers = {
        ContextLayer.L3_REFERENCE: "Voice: direct, conversational, engineering-focused.",
        ContextLayer.L4_WORKING: "Upstream research findings.",
    }

    markers = ProvenanceTracer.trace_output(
        contract=contract,
        produced_filename="script.md",
        content=content,
        layer_contents=layers,
    )

    assert len(markers) > 0
    assert markers[0].output_target == "script.md"


def test_cross_stage_auditor():
    up_text = "# Research\n\n## Concept Alpha\nDetails about Alpha.\n\n## Concept Beta\nDetails about Beta."
    down_text = "# Script\n\n## Act 1\nDetails about Alpha and Beta are present."

    report = CrossStageAuditor.audit("01_research", up_text, "02_script", down_text)
    assert report.aligned is True
    assert report.score >= 0.8
