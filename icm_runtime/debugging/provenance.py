"""
Semantic Debugging & Output Provenance Engine.
Implements Section 6.2 of ICM paper (Source-level Traceability & Provenance).
"""

from __future__ import annotations
import json
import re
import uuid
from pathlib import Path
from typing import Dict, List, Optional
from icm_runtime.core.models import (
    ProvenanceMarker,
    ContextLayer,
    StageContract,
)


class ProvenanceTracer:
    """
    Generates source maps and provenance markers connecting generated Layer 4 output
    back to the exact Layer 2 stage instructions, Layer 3 reference rules, and Layer 4 upstream inputs.
    """

    @classmethod
    def trace_output(
        cls,
        contract: StageContract,
        produced_filename: str,
        content: str,
        layer_contents: Dict[ContextLayer, str],
    ) -> List[ProvenanceMarker]:
        markers: List[ProvenanceMarker] = []
        lines = content.splitlines()

        # Extract major sections
        current_section = "Header"
        for i, line in enumerate(lines, 1):
            trimmed = line.strip()
            if trimmed.startswith("#"):
                current_section = trimmed.lstrip("#").strip()
                continue

            if not trimmed or len(trimmed) < 20:
                continue

            # Match against Layer 3 rules
            l3_text = layer_contents.get(ContextLayer.L3_REFERENCE, "")
            l2_text = contract.process_instructions
            l4_upstream = layer_contents.get(ContextLayer.L4_WORKING, "")

            # Heuristic alignment to find source
            matched_layer = ContextLayer.L2_STAGE_CONTRACT
            source_file = contract.stage_id + "/CONTEXT.md"
            source_id = "process_instruction"

            # Check if text contains terms from Layer 3
            l3_matches = [w for w in trimmed.lower().split() if len(w) > 5 and w in l3_text.lower()]
            l4_matches = [w for w in trimmed.lower().split() if len(w) > 5 and w in l4_upstream.lower()]

            if len(l3_matches) > 3:
                matched_layer = ContextLayer.L3_REFERENCE
                source_file = "_config/reference_rules.md"
                source_id = f"rule_{l3_matches[0]}"
            elif len(l4_matches) > 3:
                matched_layer = ContextLayer.L4_WORKING
                source_file = "upstream_stage/output"
                source_id = f"concept_{l4_matches[0]}"

            # Add marker for every meaningful section block
            if i % 4 == 0 or trimmed.startswith("- ") or trimmed.startswith("1."):
                marker = ProvenanceMarker(
                    output_target=produced_filename,
                    section_or_line=f"{current_section} (L{i})",
                    source_layer=matched_layer,
                    source_file=source_file,
                    source_identifier=source_id,
                    snippet=trimmed[:80] + "..." if len(trimmed) > 80 else trimmed,
                )
                markers.append(marker)

        return markers

    @classmethod
    def save_provenance_sidecar(cls, output_dir: Path, filename: str, markers: List[ProvenanceMarker]) -> Path:
        """Saves provenance metadata as a sidecar JSON file next to the artifact."""
        sidecar_path = output_dir / f"{filename}.provenance.json"
        data = [m.model_dump() for m in markers]
        sidecar_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return sidecar_path
