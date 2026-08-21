"""
5-Layer Context Hierarchy management and classification.
"""

from __future__ import annotations
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from icm_runtime.core.models import ContextLayer


class LayerHierarchy:
    """
    Manages the 5-layer context hierarchy:
    Layer 0: Global Identity & Directory Map (CLAUDE.md / AGENTS.md / WORKSPACE.md)
    Layer 1: Workspace Task Routing & Index (CONTEXT.md)
    Layer 2: Stage Contracts (stages/XX_name/CONTEXT.md)
    Layer 3: Reference Material / Factory Configuration (references/, _config/, shared/)
    Layer 4: Working Artifacts / Per-run Product (output/, inputs/)
    """

    LAYER_NAMES = {
        ContextLayer.L0_ROOT: "Layer 0: Global Identity & Directory Map",
        ContextLayer.L1_ROUTING: "Layer 1: Workspace Task Routing",
        ContextLayer.L2_STAGE_CONTRACT: "Layer 2: Stage Contract",
        ContextLayer.L3_REFERENCE: "Layer 3: Reference Material (Factory)",
        ContextLayer.L4_WORKING: "Layer 4: Working Artifacts (Product)",
    }

    @staticmethod
    def classify_file(file_path: Union[str, Path], workspace_root: Union[str, Path]) -> ContextLayer:
        """Classify any workspace file into its corresponding ContextLayer."""
        root = Path(workspace_root).resolve()
        path = Path(file_path).resolve()
        try:
            rel = path.relative_to(root)
        except ValueError:
            # Outside workspace root
            return ContextLayer.L4_WORKING

        parts = rel.parts
        if not parts:
            return ContextLayer.L0_ROOT

        # Check Root Identity
        if len(parts) == 1 and parts[0].upper() in ("CLAUDE.MD", "AGENTS.MD", "WORKSPACE.MD", "README.MD"):
            return ContextLayer.L0_ROOT

        # Check Layer 1 Routing
        if len(parts) == 1 and parts[0].upper() == "CONTEXT.MD":
            return ContextLayer.L1_ROUTING

        # Check Layer 3 Reference folders at root
        if parts[0].startswith("_config") or parts[0] == "shared" or parts[0] == "references":
            return ContextLayer.L3_REFERENCE

        # Inside stages/
        if parts[0] == "stages" and len(parts) >= 2:
            if len(parts) == 3 and parts[2].upper() == "CONTEXT.MD":
                return ContextLayer.L2_STAGE_CONTRACT
            if "references" in parts or "ref" in parts or "templates" in parts:
                return ContextLayer.L3_REFERENCE
            if "output" in parts or "inputs" in parts or "data" in parts:
                return ContextLayer.L4_WORKING

        # Direct stage folders at root (e.g. 01_research/CONTEXT.md)
        if parts[0][:2].isdigit() and "_" in parts[0]:
            if len(parts) == 2 and parts[1].upper() == "CONTEXT.md".upper():
                return ContextLayer.L2_STAGE_CONTRACT
            if "references" in parts or "ref" in parts:
                return ContextLayer.L3_REFERENCE
            if "output" in parts or "inputs" in parts:
                return ContextLayer.L4_WORKING

        # Default fallback: if it ends in output or artifact, L4, else L3
        if "output" in str(rel).lower() or "artifact" in str(rel).lower():
            return ContextLayer.L4_WORKING
        return ContextLayer.L3_REFERENCE

    @staticmethod
    def get_layer_role_instruction(layer: ContextLayer) -> str:
        """Instruction injected into the agent prompt explaining how to treat this layer."""
        if layer == ContextLayer.L0_ROOT:
            return "WORKSPACE IDENTITY & MAP: Understand who you are and where files are located. Do not modify."
        elif layer == ContextLayer.L1_ROUTING:
            return "ROUTING & ORCHESTRATION: Understand the pipeline lifecycle and available stages."
        elif layer == ContextLayer.L2_STAGE_CONTRACT:
            return "STAGE CONTRACT: Follow the exact process, inputs, and outputs specified for this stage."
        elif layer == ContextLayer.L3_REFERENCE:
            return "REFERENCE RULES (THE FACTORY): Internalize these style guides, voice rules, and constraints."
        elif layer == ContextLayer.L4_WORKING:
            return "WORKING ARTIFACTS (THE PRODUCT): Process, synthesize, and transform this input material."
        return ""
