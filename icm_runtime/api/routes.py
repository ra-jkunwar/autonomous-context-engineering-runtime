"""
REST API routes for ICM Runtime.
"""

from __future__ import annotations
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from icm_runtime.core.workspace import Workspace
from icm_runtime.core.models import ExecutionMode, ContextLayer
from icm_runtime.execution.pipeline import PipelineRunner
from icm_runtime.context.scoper import ContextScoper
from icm_runtime.debugging.provenance import ProvenanceTracer
from icm_runtime.self_healing.supervisor import SelfHealingSupervisor

from icm_runtime.providers import (
    BaseLLMProvider,
    MockLLMProvider,
    GeminiProvider,
    AnthropicProvider,
    OpenAIProvider,
    OllamaProvider,
)

router = APIRouter(prefix="/api")

# Global active workspace pointer
WORKSPACE_ROOT = Path(".").resolve()
active_workspace = Workspace(WORKSPACE_ROOT)
active_runs: Dict[str, Any] = {}


def _resolve_provider(
    provider_name: Optional[str] = None,
    ollama_url: Optional[str] = None,
    model: Optional[str] = None,
) -> BaseLLMProvider:
    p_name = (provider_name or "mock").lower()
    if p_name == "gemini":
        return GeminiProvider()
    elif p_name == "anthropic":
        return AnthropicProvider()
    elif p_name == "openai":
        return OpenAIProvider()
    elif p_name == "ollama":
        return OllamaProvider(base_url=ollama_url, default_model=model)
    return MockLLMProvider()


class RunRequest(BaseModel):
    objective: Optional[str] = "Execute production pipeline"
    mode: Optional[str] = "AUTONOMOUS"
    provider: Optional[str] = "mock"
    ollama_url: Optional[str] = None
    model: Optional[str] = None
    stages: Optional[List[str]] = None
    enable_cache: Optional[bool] = True


class StageEditRequest(BaseModel):
    filename: str
    content: str


class ScaffoldRequest(BaseModel):
    name: str
    target_dir: str
    stages: List[Dict[str, Any]]
    voice_guidelines: Optional[str] = ""
    design_guidelines: Optional[str] = ""


@router.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


@router.get("/workspace")
def get_workspace():
    global active_workspace
    active_workspace._discover()
    valid, issues = active_workspace.validate_integrity()
    
    stages_info = []
    for sid, contract in active_workspace.stages.items():
        sdir = active_workspace.stage_dirs[sid]
        out_files = [f.name for f in (sdir / "output").glob("*.*") if not f.name.endswith(".provenance.json")]
        stages_info.append({
            "id": sid,
            "order": contract.order,
            "title": contract.title,
            "description": contract.description,
            "inputs_count": len(contract.inputs),
            "outputs_count": len(contract.outputs),
            "validation_rules_count": len(contract.validation_rules),
            "output_files": out_files,
        })

    return {
        "name": active_workspace.name,
        "root_dir": str(active_workspace.root_dir),
        "valid": valid,
        "integrity_issues": issues,
        "has_layer0": bool(active_workspace.layer0_path),
        "has_layer1": bool(active_workspace.layer1_path),
        "stages": stages_info,
    }


@router.post("/run")
def trigger_run(req: RunRequest):
    global active_workspace, active_runs
    active_workspace._discover()
    
    mode = ExecutionMode.AUTONOMOUS if req.mode == "AUTONOMOUS" else ExecutionMode.INTERACTIVE
    provider = _resolve_provider(
        provider_name=req.provider,
        ollama_url=req.ollama_url,
        model=req.model,
    )
    runner = PipelineRunner(
        workspace=active_workspace,
        provider=provider,
        mode=mode,
        enable_cache=bool(req.enable_cache),
    )
    
    summary = runner.run(
        objective=req.objective or "Execute pipeline",
        target_stages=req.stages,
    )
    active_runs[summary.run_id] = summary
    return summary


@router.get("/runs/{run_id}")
def get_run(run_id: str):
    if run_id not in active_runs:
        raise HTTPException(status_code=404, detail="Run not found")
    return active_runs[run_id]


@router.get("/stages/{stage_id}")
def get_stage_details(stage_id: str):
    global active_workspace
    if stage_id not in active_workspace.stages:
        raise HTTPException(status_code=404, detail=f"Stage '{stage_id}' not found")
    
    contract = active_workspace.stages[stage_id]
    sdir = active_workspace.stage_dirs[stage_id]
    
    # Assemble scoped context for inspection
    scoped = ContextScoper.assemble_stage_context(
        workspace_root=active_workspace.root_dir,
        stage_id=stage_id,
        contract=contract,
        stage_dir=sdir,
        layer0_path=active_workspace.layer0_path,
        layer1_path=active_workspace.layer1_path,
    )
    
    output_files = {}
    out_dir = sdir / "output"
    if out_dir.exists():
        for f in out_dir.glob("*.*"):
            if not f.name.endswith(".provenance.json"):
                output_files[f.name] = f.read_text(encoding="utf-8", errors="replace")

    return {
        "stage_id": stage_id,
        "contract": contract.model_dump(),
        "token_breakdown": scoped.token_breakdown.model_dump(),
        "output_files": output_files,
        "raw_contract_markdown": contract.raw_markdown,
    }


@router.post("/stages/{stage_id}/edit")
def edit_stage_output(stage_id: str, req: StageEditRequest):
    """Human-in-the-loop review gate edit."""
    global active_workspace
    if stage_id not in active_workspace.stage_dirs:
        raise HTTPException(status_code=404, detail=f"Stage '{stage_id}' not found")
    
    sdir = active_workspace.stage_dirs[stage_id]
    out_path = sdir / "output" / req.filename
    out_path.parent.mkdir(parents=True, exist_ok=True)
    
    orig = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
    out_path.write_text(req.content, encoding="utf-8")
    
    # Record human edit in learning tracker
    from icm_runtime.self_healing.learning import LearningTracker
    from icm_runtime.tools.builtins import calculate_diff
    tracker = LearningTracker(active_workspace.root_dir)
    diff = calculate_diff(orig, req.content)
    tracker.record_human_edit(stage_id, req.filename, diff)
    
    # Invalidate cache for downstream
    from icm_runtime.execution.cache import IncrementalCache
    cache = IncrementalCache(active_workspace.root_dir)
    cache.invalidate_stage(stage_id)
    
    return {"status": "saved", "filename": req.filename, "bytes": len(req.content)}


@router.get("/stages/{stage_id}/provenance")
def get_stage_provenance(stage_id: str, filename: str):
    global active_workspace
    if stage_id not in active_workspace.stage_dirs:
        raise HTTPException(status_code=404, detail=f"Stage '{stage_id}' not found")
    
    sdir = active_workspace.stage_dirs[stage_id]
    sidecar = sdir / "output" / f"{filename}.provenance.json"
    if not sidecar.exists():
        return {"filename": filename, "markers": []}
    
    import json
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    return {"filename": filename, "markers": data}


@router.get("/self-healing/proposals")
def get_healing_proposals():
    global active_workspace
    from icm_runtime.self_healing.learning import LearningTracker
    tracker = LearningTracker(active_workspace.root_dir)
    return {
        "patterns": [p.model_dump() for p in tracker.patterns.values()],
        "proposals": [p.model_dump() for p in tracker.get_actionable_proposals()],
    }


@router.post("/scaffold")
def scaffold_new_workspace(req: ScaffoldRequest):
    ws = Workspace.scaffold(
        target_dir=req.target_dir,
        workspace_name=req.name,
        stages=req.stages,
        voice_guidelines=req.voice_guidelines or "",
        design_guidelines=req.design_guidelines or "",
    )
    return {"status": "created", "name": ws.name, "root_dir": str(ws.root_dir)}
