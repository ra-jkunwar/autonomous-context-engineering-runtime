"""
Context Scoper: Assembles minimum sufficient context for stage execution.
"""

from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from icm_runtime.core.models import (
    ContextLayer,
    StageContract,
    LayerTokenBreakdown,
)
from icm_runtime.core.layers import LayerHierarchy
from icm_runtime.context.loader import ScopedFileLoader
from icm_runtime.context.tokenizer import TokenCounter


class ScopedContext:
    """Container for assembled stage context."""
    def __init__(
        self,
        stage_id: str,
        layer_contents: Dict[ContextLayer, str],
        token_breakdown: LayerTokenBreakdown,
        context_hash: str,
        loaded_files: Dict[str, str],  # path -> checksum
        system_prompt: str,
        user_prompt: str,
    ):
        self.stage_id = stage_id
        self.layer_contents = layer_contents
        self.token_breakdown = token_breakdown
        self.context_hash = context_hash
        self.loaded_files = loaded_files
        self.system_prompt = system_prompt
        self.user_prompt = user_prompt


class ContextScoper:
    """
    Enforces the 'Minimum Sufficient Context' principle:
    - Never loads the whole workspace.
    - Loads L0 (Identity) and L1 (Routing summary).
    - Loads L2 (Stage Contract: Process, Outputs, Validation).
    - Loads only declared L3 reference files (Rules & Constraints).
    - Loads only declared L4 working artifacts (Inputs to transform).
    """

    @classmethod
    def assemble_stage_context(
        cls,
        workspace_root: Path,
        stage_id: str,
        contract: StageContract,
        stage_dir: Path,
        layer0_path: Optional[Path] = None,
        layer1_path: Optional[Path] = None,
    ) -> ScopedContext:
        layer_contents: Dict[ContextLayer, str] = {
            ContextLayer.L0_ROOT: "",
            ContextLayer.L1_ROUTING: "",
            ContextLayer.L2_STAGE_CONTRACT: "",
            ContextLayer.L3_REFERENCE: "",
            ContextLayer.L4_WORKING: "",
        }
        loaded_files: Dict[str, str] = {}
        hasher = hashlib.sha256()

        # 1. Layer 0: Root Identity
        if layer0_path and layer0_path.exists():
            l0_text = layer0_path.read_text(encoding="utf-8", errors="replace")
            # Extract first 200 lines or summary
            layer_contents[ContextLayer.L0_ROOT] = l0_text
            l0_hash = ScopedFileLoader.compute_sha256(l0_text)
            loaded_files[str(layer0_path)] = l0_hash
            hasher.update(l0_hash.encode())

        # 2. Layer 1: Routing Index
        if layer1_path and layer1_path.exists():
            l1_text = layer1_path.read_text(encoding="utf-8", errors="replace")
            layer_contents[ContextLayer.L1_ROUTING] = l1_text
            l1_hash = ScopedFileLoader.compute_sha256(l1_text)
            loaded_files[str(layer1_path)] = l1_hash
            hasher.update(l1_hash.encode())

        # 3. Layer 2: Stage Contract
        l2_text = contract.raw_markdown or (stage_dir / "CONTEXT.md").read_text(encoding="utf-8", errors="replace")
        layer_contents[ContextLayer.L2_STAGE_CONTRACT] = l2_text
        l2_hash = ScopedFileLoader.compute_sha256(l2_text)
        loaded_files[str(stage_dir / "CONTEXT.md")] = l2_hash
        hasher.update(l2_hash.encode())

        # 4 & 5. Layer 3 (References) and Layer 4 (Working Artifacts)
        l3_chunks = []
        l4_chunks = []

        for inp in contract.inputs:
            content, resolved_path, f_hash = ScopedFileLoader.load_stage_input(
                inp, stage_dir, workspace_root
            )
            if content is not None and resolved_path:
                loaded_files[str(resolved_path)] = f_hash
                hasher.update(f_hash.encode())

                header = f"### [Source: {inp.path}]\n"
                if inp.layer == ContextLayer.L3_REFERENCE:
                    l3_chunks.append(f"{header}{content}")
                else:
                    l4_chunks.append(f"{header}{content}")

        layer_contents[ContextLayer.L3_REFERENCE] = "\n\n".join(l3_chunks)
        layer_contents[ContextLayer.L4_WORKING] = "\n\n".join(l4_chunks)

        # Token breakdown
        breakdown = TokenCounter.calculate_breakdown(layer_contents)
        context_hash = hasher.hexdigest()

        # Build Prompts
        system_prompt = cls._build_system_prompt(layer_contents)
        user_prompt = cls._build_user_prompt(contract, layer_contents)

        return ScopedContext(
            stage_id=stage_id,
            layer_contents=layer_contents,
            token_breakdown=breakdown,
            context_hash=context_hash,
            loaded_files=loaded_files,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

    @classmethod
    def _build_system_prompt(cls, layer_contents: Dict[ContextLayer, str]) -> str:
        parts = [
            "You are an expert Autonomous Context Engineering Agent operating within the Interpretable Context Methodology (ICM).",
            "",
            "## OPERATING DISCIPLINE",
            "1. You are executing a specific single stage of a multi-stage pipeline.",
            "2. Read all Layer 3 Reference material as strict constraints and stylistic guidelines (THE FACTORY).",
            "3. Transform Layer 4 Working material into the requested stage outputs (THE PRODUCT).",
            "4. Adhere strictly to the required output formats and validation rules.",
            "5. Never output meta commentary or conversational filler. Output the exact artifacts requested.",
            "",
            "## WORKSPACE CONTEXT (Layer 0 & Layer 1)",
            layer_contents.get(ContextLayer.L0_ROOT, ""),
            "",
            "## PIPELINE ROUTING (Layer 1)",
            layer_contents.get(ContextLayer.L1_ROUTING, ""),
        ]
        return "\n".join(parts)

    @classmethod
    def _build_user_prompt(cls, contract: StageContract, layer_contents: Dict[ContextLayer, str]) -> str:
        parts = [
            f"# ACTIVE TASK: Execute Stage '{contract.stage_id}' ({contract.title})",
            "",
            "## STAGE CONTRACT (Layer 2)",
            f"### Process Instructions\n{contract.process_instructions}",
            "",
            "### Expected Outputs",
        ]
        for out in contract.outputs:
            parts.append(f"- File: `{out.filename}` (Format: {out.format}) -> `{out.target_dir}/`")

        if contract.validation_rules:
            parts.append("\n### Validation Criteria (Must Pass)")
            for r in contract.validation_rules:
                parts.append(f"- [{r.dimension.value}] {r.name}: {r.description}")

        parts.append("\n## REFERENCE RULES & CONSTRAINTS (Layer 3 - The Factory)")
        l3_text = layer_contents.get(ContextLayer.L3_REFERENCE, "").strip()
        parts.append(l3_text if l3_text else "None specified.")

        parts.append("\n## WORKING INPUT ARTIFACTS (Layer 4 - The Product)")
        l4_text = layer_contents.get(ContextLayer.L4_WORKING, "").strip()
        parts.append(l4_text if l4_text else "None specified.")

        parts.append("\n## INSTRUCTIONS TO COMPLETE")
        parts.append("Generate the complete content for each declared output file.")
        parts.append("Wrap each output file in a clear Markdown code fence with the filename indicated in a header or meta tag:")
        parts.append("```markdown:filename.md\n...content...\n```")

        return "\n".join(parts)
