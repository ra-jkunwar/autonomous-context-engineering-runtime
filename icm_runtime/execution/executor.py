"""
Stage Executor: Runs deterministic tools, scoped LLM generation, validation, and provenance.
"""

from __future__ import annotations
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from icm_runtime.core.models import (
    StageContract,
    StageStatus,
    StageExecutionResult,
    ValidationResult,
    ContextLayer,
)
from icm_runtime.context.scoper import ContextScoper
from icm_runtime.providers.base import BaseLLMProvider
from icm_runtime.providers.mock_provider import MockLLMProvider
from icm_runtime.tools.registry import default_tool_registry
from icm_runtime.validation.engine import ValidationEngine
from icm_runtime.debugging.provenance import ProvenanceTracer


class StageExecutor:
    """Executes a single stage following the ICM operating discipline."""

    def __init__(self, provider: Optional[BaseLLMProvider] = None):
        self.provider = provider or MockLLMProvider()

    def execute_stage(
        self,
        workspace_root: Path,
        stage_id: str,
        contract: StageContract,
        stage_dir: Path,
        layer0_path: Optional[Path] = None,
        layer1_path: Optional[Path] = None,
        dry_run: bool = False,
    ) -> StageExecutionResult:
        start_time = time.time()
        trace = [f"Starting execution of stage: {stage_id}"]

        # 1. Assemble Scoped Context (Disciplined Context Loading)
        scoped = ContextScoper.assemble_stage_context(
            workspace_root=workspace_root,
            stage_id=stage_id,
            contract=contract,
            stage_dir=stage_dir,
            layer0_path=layer0_path,
            layer1_path=layer1_path,
        )
        trace.append(f"Context scoped: {scoped.token_breakdown.total_tokens} tokens (L0:{scoped.token_breakdown.l0_tokens}, L1:{scoped.token_breakdown.l1_tokens}, L2:{scoped.token_breakdown.l2_tokens}, L3:{scoped.token_breakdown.l3_tokens}, L4:{scoped.token_breakdown.l4_tokens})")

        if dry_run:
            return StageExecutionResult(
                stage_id=stage_id,
                status=StageStatus.COMPLETED,
                start_time=start_time,
                end_time=time.time(),
                duration_sec=round(time.time() - start_time, 3),
                token_breakdown=scoped.token_breakdown,
                execution_trace=trace,
            )

        # 2. Execute Deterministic Tools (Code before AI)
        for tool_name in contract.deterministic_tools:
            if default_tool_registry.has_tool(tool_name):
                trace.append(f"Executing deterministic tool: {tool_name}")
                try:
                    tool_res = default_tool_registry.execute(tool_name)
                    trace.append(f"Tool {tool_name} completed.")
                except Exception as te:
                    trace.append(f"Warning: Tool {tool_name} failed: {str(te)}")

        # 3. Model Generation
        trace.append(f"Invoking LLM provider: {self.provider.__class__.__name__}")
        try:
            llm_response = self.provider.generate(
                system_prompt=scoped.system_prompt,
                user_prompt=scoped.user_prompt,
            )
            raw_output = llm_response.text
            trace.append(f"Generation completed in {llm_response.latency_sec}s.")
        except Exception as e:
            trace.append(f"LLM Generation failed: {str(e)}")
            val = ValidationEngine.validate_stage_outputs(
                contract=contract,
                stage_dir=stage_dir,
                workspace_root=workspace_root,
                produced_files={},
                exception=e,
            )
            return StageExecutionResult(
                stage_id=stage_id,
                status=StageStatus.FAILED,
                start_time=start_time,
                end_time=time.time(),
                duration_sec=round(time.time() - start_time, 3),
                token_breakdown=scoped.token_breakdown,
                validation=val,
                execution_trace=trace,
                error=str(e),
            )

        # 4. Extract and Write Produced Files to output/
        produced_files = self._extract_files_from_output(raw_output, contract)
        output_dir = stage_dir / "output"
        output_dir.mkdir(parents=True, exist_ok=True)

        outputs_written = []
        for filename, content in produced_files.items():
            out_path = output_dir / filename
            out_path.write_text(content, encoding="utf-8")
            outputs_written.append(filename)
            trace.append(f"Wrote artifact to: output/{filename} ({len(content.split())} words)")

        # 5. Multi-Dimension Validation
        validation_result = ValidationEngine.validate_stage_outputs(
            contract=contract,
            stage_dir=stage_dir,
            workspace_root=workspace_root,
            produced_files=produced_files,
        )
        trace.append(f"Validation: {validation_result.summary}")

        # 6. Provenance Tracing (if passed)
        provenance_markers = []
        if validation_result.passed:
            for fname, fcontent in produced_files.items():
                markers = ProvenanceTracer.trace_output(
                    contract=contract,
                    produced_filename=fname,
                    content=fcontent,
                    layer_contents=scoped.layer_contents,
                )
                ProvenanceTracer.save_provenance_sidecar(output_dir, fname, markers)
                provenance_markers.extend(markers)
            trace.append(f"Generated {len(provenance_markers)} output provenance markers.")

        status = StageStatus.COMPLETED if validation_result.passed else StageStatus.FAILED

        return StageExecutionResult(
            stage_id=stage_id,
            status=status,
            start_time=start_time,
            end_time=time.time(),
            duration_sec=round(time.time() - start_time, 3),
            outputs_produced=outputs_written,
            token_breakdown=scoped.token_breakdown,
            validation=validation_result,
            provenance_markers=provenance_markers,
            execution_trace=trace,
        )

    def _extract_files_from_output(self, raw_text: str, contract: StageContract) -> Dict[str, str]:
        """Extracts named code fences from LLM response into file mapping."""
        extracted: Dict[str, str] = {}
        expected_names = [out.filename for out in contract.outputs]

        # Look for ```markdown:filename or ```filename or # File: filename
        fence_pattern = re.compile(r"```(?:[a-zA-Z0-9_\-]+:)?([a-zA-Z0-9_.\-]+)?\n([\s\S]*?)```", re.MULTILINE)
        matches = fence_pattern.findall(raw_text)

        if matches:
            for i, (name_tag, content) in enumerate(matches):
                filename = None
                if name_tag and any(ext in name_tag for ext in [".md", ".json", ".py", ".ts", ".txt", ".csv"]):
                    filename = name_tag.strip()
                elif i < len(expected_names):
                    filename = expected_names[i]
                else:
                    filename = f"artifact_{i+1}.md"

                extracted[filename] = content.strip()

        # If no fences extracted, write whole text to primary expected output
        if not extracted and expected_names:
            extracted[expected_names[0]] = raw_text.strip()
        elif not extracted:
            extracted["output.md"] = raw_text.strip()

        return extracted
