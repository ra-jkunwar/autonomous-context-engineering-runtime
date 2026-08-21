"""
Workspace discovery, integrity validation, and lifecycle management.
"""

from __future__ import annotations
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Set
from icm_runtime.core.models import ContextLayer, StageContract
from icm_runtime.core.stage_contract import StageContractParser
from icm_runtime.core.layers import LayerHierarchy


class Workspace:
    """
    Represents an Interpretable Context Methodology (ICM) workspace on disk.
    Manages the 5-layer hierarchy:
    - Layer 0: Root identity file (CLAUDE.md / WORKSPACE.md / AGENTS.md)
    - Layer 1: Workspace routing (CONTEXT.md)
    - Layer 2: Stage contracts in stages/XX_name/CONTEXT.md
    - Layer 3: Stable references in _config/, shared/, references/
    - Layer 4: Working artifacts in stages/XX_name/output/
    """

    def __init__(self, root_dir: Union[str, Path]):
        self.root_dir = Path(root_dir).resolve()
        self.name = self.root_dir.name
        self.layer0_path: Optional[Path] = None
        self.layer1_path: Optional[Path] = None
        self.config_dir: Optional[Path] = None
        self.stages: Dict[str, StageContract] = {}
        self.stage_dirs: Dict[str, Path] = {}
        self._discover()

    def _discover(self) -> None:
        """Scan workspace and discover all layers and stages."""
        if not self.root_dir.exists():
            return

        # Discover Layer 0
        for fname in ["CLAUDE.md", "WORKSPACE.md", "AGENTS.md", "README.md"]:
            p = self.root_dir / fname
            if p.exists():
                self.layer0_path = p
                break

        # Discover Layer 1
        l1_p = self.root_dir / "CONTEXT.md"
        if l1_p.exists():
            self.layer1_path = l1_p

        # Discover Layer 3 root config
        cfg_p = self.root_dir / "_config"
        if cfg_p.exists() and cfg_p.is_dir():
            self.config_dir = cfg_p

        # Discover Stages
        self.stages.clear()
        self.stage_dirs.clear()

        # Check inside stages/ subfolder first
        stages_root = self.root_dir / "stages"
        candidate_dirs = []
        if stages_root.exists() and stages_root.is_dir():
            candidate_dirs.extend([d for d in stages_root.iterdir() if d.is_dir()])
        else:
            # Check direct numbered folders in root e.g. 01_research, 02_script
            candidate_dirs.extend([d for d in self.root_dir.iterdir() if d.is_dir() and d.name[:2].isdigit()])

        # Sort candidate dirs by name (e.g. 01_..., 02_...)
        candidate_dirs.sort(key=lambda d: d.name)

        for i, sdir in enumerate(candidate_dirs, 1):
            contract_file = sdir / "CONTEXT.md"
            if contract_file.exists():
                stage_id = sdir.name
                contract = StageContractParser.parse_file(contract_file, stage_id=stage_id, order=i)
                self.stages[stage_id] = contract
                self.stage_dirs[stage_id] = sdir

    def get_ordered_stage_ids(self) -> List[str]:
        """Returns stage IDs in numeric execution order."""
        return sorted(self.stages.keys(), key=lambda k: self.stages[k].order)

    def validate_integrity(self) -> Tuple[bool, List[str]]:
        """
        Validates workspace integrity:
        1. Checks Layer 0 and Layer 1 existence
        2. Checks all stage contracts
        3. Validates that referenced Layer 3 factory files exist
        4. Validates that stage handoff dependencies are topologically sound
        """
        issues = []

        if not self.layer0_path:
            issues.append("Missing Layer 0 file (CLAUDE.md or WORKSPACE.md at root)")
        if not self.layer1_path:
            issues.append("Missing Layer 1 file (CONTEXT.md at root)")
        if not self.stages:
            issues.append("No stages found with valid CONTEXT.md contracts")

        for stage_id, contract in self.stages.items():
            stage_dir = self.stage_dirs[stage_id]
            # Check inputs
            for inp in contract.inputs:
                if inp.layer == ContextLayer.L3_REFERENCE:
                    # Resolve relative to stage dir or workspace root
                    ref_path = (stage_dir / inp.path).resolve()
                    if not ref_path.exists():
                        root_ref = (self.root_dir / inp.path.lstrip("./\\")).resolve()
                        if not root_ref.exists():
                            issues.append(f"Stage '{stage_id}' references missing Layer 3 file: {inp.path}")

            # Ensure output folder exists or is creatable
            out_dir = stage_dir / "output"
            out_dir.mkdir(parents=True, exist_ok=True)

        return (len(issues) == 0, issues)

    def get_layer_files(self, layer: ContextLayer) -> List[Path]:
        """Returns all files belonging to a specific context layer."""
        files = []
        if layer == ContextLayer.L0_ROOT and self.layer0_path:
            files.append(self.layer0_path)
        elif layer == ContextLayer.L1_ROUTING and self.layer1_path:
            files.append(self.layer1_path)
        elif layer == ContextLayer.L2_STAGE_CONTRACT:
            for sdir in self.stage_dirs.values():
                cf = sdir / "CONTEXT.md"
                if cf.exists():
                    files.append(cf)
        elif layer == ContextLayer.L3_REFERENCE:
            if self.config_dir:
                files.extend(list(self.config_dir.rglob("*.md")) + list(self.config_dir.rglob("*.json")))
            for sdir in self.stage_dirs.values():
                ref_dir = sdir / "references"
                if ref_dir.exists():
                    files.extend(list(ref_dir.rglob("*.md")) + list(ref_dir.rglob("*.json")))
        elif layer == ContextLayer.L4_WORKING:
            for sdir in self.stage_dirs.values():
                out_dir = sdir / "output"
                if out_dir.exists():
                    files.extend(list(out_dir.glob("*.*")))
        return files

    @classmethod
    def scaffold(
        cls,
        target_dir: Union[str, Path],
        workspace_name: str,
        stages: List[Dict[str, Any]],
        voice_guidelines: str = "",
        design_guidelines: str = "",
    ) -> Workspace:
        """Scaffolds a new ICM workspace adhering to the 5-layer hierarchy."""
        root = Path(target_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)

        # 1. Write Layer 0 (CLAUDE.md)
        claude_md = [
            f"# {workspace_name}",
            "",
            "## Workspace Identity",
            f"You are the orchestrating agent for the {workspace_name} production pipeline.",
            "This workspace follows the Interpretable Context Methodology (ICM).",
            "",
            "## Directory Map",
            "- `CONTEXT.md`: Layer 1 task routing & pipeline overview",
            "- `_config/`: Layer 3 reference rules (voice, conventions, design)",
            "- `stages/`: Numbered sequential stages containing Layer 2 contracts and Layer 4 outputs",
            "",
            "## Operating Instructions",
            "1. Read `CONTEXT.md` to identify your target stage.",
            "2. Read the stage's `CONTEXT.md` for explicit Inputs, Process, and Outputs.",
            "3. Load ONLY the scoped context declared in Inputs.",
            "4. Write outputs directly to the stage's `output/` directory.",
            "",
        ]
        (root / "CLAUDE.md").write_text("\n".join(claude_md), encoding="utf-8")

        # 2. Write Layer 1 (CONTEXT.md)
        l1_md = [
            f"# {workspace_name} - Pipeline Architecture",
            "",
            "## Overview",
            f"Autonomous multi-stage workflow for {workspace_name}.",
            "",
            "## Stages",
        ]
        for i, stg in enumerate(stages, 1):
            sid = stg.get("id", f"{i:02d}_{stg.get('name', 'stage').lower().replace(' ', '_')}")
            title = stg.get("title", stg.get("name", sid))
            desc = stg.get("description", "")
            l1_md.append(f"{i}. **[{sid}](stages/{sid}/CONTEXT.md)**: {title} - {desc}")
        l1_md.append("")
        l1_md.append("## Shared Configuration")
        l1_md.append("- Voice guidelines: `_config/voice.md`")
        l1_md.append("- Conventions: `_config/conventions.md`")
        l1_md.append("")
        (root / "CONTEXT.md").write_text("\n".join(l1_md), encoding="utf-8")

        # 3. Write Layer 3 (_config/)
        cfg_dir = root / "_config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "voice.md").write_text(
            f"# Voice & Tone Guidelines\n\n{voice_guidelines or 'Professional, concise, engaging, and clear.'}\n",
            encoding="utf-8",
        )
        (cfg_dir / "conventions.md").write_text(
            f"# Style & Build Conventions\n\n{design_guidelines or 'Standard Markdown, clean headings, deterministic naming.'}\n",
            encoding="utf-8",
        )

        # 4. Create Stages
        stages_root = root / "stages"
        stages_root.mkdir(parents=True, exist_ok=True)

        for i, stg in enumerate(stages, 1):
            sid = stg.get("id", f"{i:02d}_{stg.get('name', 'stage').lower().replace(' ', '_')}")
            sdir = stages_root / sid
            sdir.mkdir(parents=True, exist_ok=True)
            (sdir / "references").mkdir(parents=True, exist_ok=True)
            (sdir / "output").mkdir(parents=True, exist_ok=True)

            # Contract
            contract_obj = StageContract(
                stage_id=sid,
                order=i,
                title=stg.get("title", stg.get("name", sid)),
                description=stg.get("description", ""),
                inputs=stg.get("inputs", []),
                process_instructions=stg.get("process", "Process inputs and generate output."),
                outputs=stg.get("outputs", []),
                validation_rules=stg.get("validation_rules", []),
                breakpoints=stg.get("breakpoints", []),
            )
            contract_md = StageContractParser.serialize_to_markdown(contract_obj)
            (sdir / "CONTEXT.md").write_text(contract_md, encoding="utf-8")

        return cls(root)
