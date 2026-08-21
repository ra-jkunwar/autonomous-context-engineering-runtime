"""
Unit tests for 5-Layer Context Hierarchy.
"""

from pathlib import Path
from icm_runtime.core.models import ContextLayer
from icm_runtime.core.layers import LayerHierarchy
from icm_runtime.context.tokenizer import TokenCounter


def test_layer_classification(tmp_path):
    root = tmp_path
    (root / "CLAUDE.md").write_text("# Root", encoding="utf-8")
    (root / "CONTEXT.md").write_text("# Routing", encoding="utf-8")
    cfg = root / "_config"
    cfg.mkdir()
    (cfg / "voice.md").write_text("# Voice", encoding="utf-8")
    stg = root / "stages" / "01_research"
    stg.mkdir(parents=True)
    (stg / "CONTEXT.md").write_text("# Stage 1", encoding="utf-8")
    (stg / "output").mkdir()
    (stg / "output" / "brief.md").write_text("# Output", encoding="utf-8")

    assert LayerHierarchy.classify_file(root / "CLAUDE.md", root) == ContextLayer.L0_ROOT
    assert LayerHierarchy.classify_file(root / "CONTEXT.md", root) == ContextLayer.L1_ROUTING
    assert LayerHierarchy.classify_file(cfg / "voice.md", root) == ContextLayer.L3_REFERENCE
    assert LayerHierarchy.classify_file(stg / "CONTEXT.md", root) == ContextLayer.L2_STAGE_CONTRACT
    assert LayerHierarchy.classify_file(stg / "output" / "brief.md", root) == ContextLayer.L4_WORKING


def test_token_counter_breakdown():
    contents = {
        ContextLayer.L0_ROOT: "This is workspace identity " * 50,
        ContextLayer.L1_ROUTING: "Stage 1, Stage 2, Stage 3 " * 20,
        ContextLayer.L2_STAGE_CONTRACT: "Inputs and outputs contract " * 30,
        ContextLayer.L3_REFERENCE: "Voice rules and design guidelines " * 100,
        ContextLayer.L4_WORKING: "Synthesized draft content " * 150,
    }

    tb = TokenCounter.calculate_breakdown(contents)
    assert tb.total_tokens > 0
    assert tb.l0_tokens > 0
    assert tb.l3_tokens > 0
    assert tb.l4_tokens > 0
    assert tb.monolithic_comparison_tokens > tb.total_tokens
    assert tb.token_savings_percent > 0.0
