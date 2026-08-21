"""
Pipeline Runner: Orchestrates full multi-stage execution, review gates, incremental caching, and self-healing.
"""

from __future__ import annotations
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from icm_runtime.core.models import (
    StageStatus,
    ExecutionMode,
    RunSummary,
    StageExecutionResult,
)
from icm_runtime.core.workspace import Workspace
from icm_runtime.execution.dag import StageDAG
from icm_runtime.execution.cache import IncrementalCache
from icm_runtime.execution.executor import StageExecutor
from icm_runtime.debugging.debugger import InteractiveDebugger
from icm_runtime.self_healing.supervisor import SelfHealingSupervisor
from icm_runtime.providers.base import BaseLLMProvider


class PipelineRunner:
    """Master orchestrator for ICM workflows."""

    def __init__(
        self,
        workspace: Workspace,
        provider: Optional[BaseLLMProvider] = None,
        mode: ExecutionMode = ExecutionMode.AUTONOMOUS,
        enable_cache: bool = True,
    ):
        self.workspace = workspace
        self.provider = provider
        self.mode = mode
        self.enable_cache = enable_cache
        self.cache = IncrementalCache(self.workspace.root_dir)
        self.executor = StageExecutor(provider=self.provider)
        self.supervisor = SelfHealingSupervisor(self.workspace.root_dir, provider=self.provider)
        self.debugger = InteractiveDebugger()
        self._stage_callbacks: List[Callable[[str, StageExecutionResult], None]] = []

    def on_stage_complete(self, callback: Callable[[str, StageExecutionResult], None]) -> None:
        self._stage_callbacks.append(callback)

    def run(
        self,
        objective: str = "Execute production pipeline",
        target_stages: Optional[List[str]] = None,
    ) -> RunSummary:
        run_id = f"run_{uuid.uuid4().hex[:8]}"
        start_time = time.time()

        stage_order = StageDAG.get_execution_order(self.workspace.stages)
        if target_stages:
            stage_order = [s for s in stage_order if s in target_stages]

        executed_stages: List[str] = []
        cached_stages: List[str] = []
        stage_results: Dict[str, StageExecutionResult] = {}
        failures_count = 0
        repairs_attempted = 0
        repairs_promoted = 0
        all_artifacts: List[str] = []

        total_tokens = 0
        total_monolithic = 0

        for stage_id in stage_order:
            contract = self.workspace.stages[stage_id]
            stage_dir = self.workspace.stage_dirs[stage_id]

            # 1. Breakpoint Check (Interactive Mode)
            if self.mode == ExecutionMode.INTERACTIVE and self.debugger.should_pause(stage_id, "before_stage"):
                self.debugger.pause(stage_id, "before_stage", {"contract": contract.model_dump()})

            # 2. Check Incremental Cache
            if self.enable_cache:
                # Pre-calculate context to check hash
                from icm_runtime.context.scoper import ContextScoper
                scoped = ContextScoper.assemble_stage_context(
                    workspace_root=self.workspace.root_dir,
                    stage_id=stage_id,
                    contract=contract,
                    stage_dir=stage_dir,
                    layer0_path=self.workspace.layer0_path,
                    layer1_path=self.workspace.layer1_path,
                )
                output_paths = [stage_dir / "output" / o.filename for o in contract.outputs]
                if self.cache.is_stage_cached(stage_id, scoped.context_hash, output_paths):
                    cached_stages.append(stage_id)
                    stage_results[stage_id] = StageExecutionResult(
                        stage_id=stage_id,
                        status=StageStatus.CACHED,
                        outputs_produced=[o.filename for o in contract.outputs],
                        token_breakdown=scoped.token_breakdown,
                        cached=True,
                        execution_trace=["Loaded from incremental cache (inputs unchanged)."],
                    )
                    all_artifacts.extend([f"stages/{stage_id}/output/{o.filename}" for o in contract.outputs])
                    continue

            # 3. Execute Stage
            executed_stages.append(stage_id)
            result = self.executor.execute_stage(
                workspace_root=self.workspace.root_dir,
                stage_id=stage_id,
                contract=contract,
                stage_dir=stage_dir,
                layer0_path=self.workspace.layer0_path,
                layer1_path=self.workspace.layer1_path,
            )

            # 4. Handle Failure & Self-Healing
            if result.status == StageStatus.FAILED:
                failures_count += 1
                if self.mode == ExecutionMode.AUTONOMOUS and result.validation is not None:
                    repairs_attempted += 1
                    healed, heal_res = self.supervisor.attempt_self_heal(
                        stage_id=stage_id,
                        contract=contract,
                        validation_result=result.validation,
                    )
                    if healed and heal_res and heal_res.promoted:
                        repairs_promoted += 1
                        # Reload stage contract and re-execute after successful repair
                        self.workspace._discover()
                        new_contract = self.workspace.stages[stage_id]
                        result = self.executor.execute_stage(
                            workspace_root=self.workspace.root_dir,
                            stage_id=stage_id,
                            contract=new_contract,
                            stage_dir=stage_dir,
                            layer0_path=self.workspace.layer0_path,
                            layer1_path=self.workspace.layer1_path,
                        )

            stage_results[stage_id] = result
            total_tokens += result.token_breakdown.total_tokens
            total_monolithic += result.token_breakdown.monolithic_comparison_tokens

            if result.status == StageStatus.COMPLETED:
                # Update cache on success
                self.cache.record_stage_success(
                    stage_id=stage_id,
                    context_hash=getattr(result, "context_hash", f"h_{stage_id}"),
                    output_files={o: "" for o in result.outputs_produced},
                )
                all_artifacts.extend([f"stages/{stage_id}/output/{o}" for o in result.outputs_produced])
            elif result.status == StageStatus.FAILED:
                # Halt on unrecoverable failure
                break

            # Notify listeners
            for cb in self._stage_callbacks:
                cb(stage_id, result)

        end_time = time.time()
        duration = round(end_time - start_time, 2)
        all_passed = all(r.status in (StageStatus.COMPLETED, StageStatus.CACHED) for r in stage_results.values())
        overall_status = "SUCCESS" if all_passed else "FAILED"

        savings_pct = 0.0
        if total_monolithic > 0:
            savings_pct = round(((total_monolithic - total_tokens) / total_monolithic) * 100.0, 1)

        pass_rate = round(
            len([r for r in stage_results.values() if r.status in (StageStatus.COMPLETED, StageStatus.CACHED)])
            / max(1, len(stage_results))
            * 100.0,
            1,
        )

        return RunSummary(
            run_id=run_id,
            workspace_name=self.workspace.name,
            objective=objective,
            status=overall_status,
            started_at=start_time,
            completed_at=end_time,
            duration_total_sec=duration,
            stages_executed=executed_stages,
            stages_cached=cached_stages,
            total_tokens_used=total_tokens,
            total_tokens_monolithic_estimate=total_monolithic,
            token_savings_percent=savings_pct,
            validation_pass_rate=pass_rate,
            failures_encountered=failures_count,
            repairs_attempted=repairs_attempted,
            repairs_promoted=repairs_promoted,
            artifacts_produced=all_artifacts,
            stage_results=stage_results,
            lessons_learned=[p.suggested_intervention for p in self.supervisor.learning_tracker.get_actionable_proposals()],
        )
