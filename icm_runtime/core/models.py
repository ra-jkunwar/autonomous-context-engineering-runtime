"""
Core data models and schemas for ICM Runtime.
"""

from __future__ import annotations
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field
import time


class ContextLayer(str, Enum):
    """The 5-Layer Context Hierarchy from the ICM Paper."""
    L0_ROOT = "L0_ROOT"               # CLAUDE.md / AGENTS.md / WORKSPACE.md (Global Identity & Directory Map)
    L1_ROUTING = "L1_ROUTING"         # CONTEXT.md (Workspace Task Routing & Index)
    L2_STAGE_CONTRACT = "L2_STAGE"    # stages/XX/CONTEXT.md (Inputs, Process, Outputs contract)
    L3_REFERENCE = "L3_REFERENCE"     # references/, _config/, shared/ (Stable Factory: Rules, Voice, Design, Conventions)
    L4_WORKING = "L4_WORKING"         # output/, inputs/ (Per-run Product: Previous Stage outputs, Source text)


class StageStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED_BREAKPOINT = "PAUSED_BREAKPOINT"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CACHED = "CACHED"


class ExecutionMode(str, Enum):
    AUTONOMOUS = "AUTONOMOUS"         # Auto-run stages, auto-repair when validation fails
    INTERACTIVE = "INTERACTIVE"       # Stop at review gates and breakpoints
    DRY_RUN = "DRY_RUN"               # Context inspection and DAG calculation only
    SANDBOX = "SANDBOX"               # Isolated execution for patch regression testing


class FailureType(str, Enum):
    TRANSIENT = "TRANSIENT"
    TOOL_FAILURE = "TOOL_FAILURE"
    CONTEXT_FAILURE = "CONTEXT_FAILURE"
    PROMPT_FAILURE = "PROMPT_FAILURE"
    REFERENCE_FAILURE = "REFERENCE_FAILURE"
    UPSTREAM_ARTIFACT_FAILURE = "UPSTREAM_ARTIFACT_FAILURE"
    LOGIC_FAILURE = "LOGIC_FAILURE"
    UNKNOWN = "UNKNOWN"


class ValidationDimension(str, Enum):
    STRUCTURAL = "STRUCTURAL"         # File presence, valid JSON/YAML, required markdown headers
    CONSTRAINTS = "CONSTRAINTS"       # Word counts, sentence limits, required/forbidden patterns
    SEMANTIC = "SEMANTIC"             # Content quality, alignment with intent, tone matching
    CROSS_STAGE = "CROSS_STAGE"       # Consistency across stage N vs stage N-2 (timing, pacing, drift)
    SAFETY = "SAFETY"                 # Policy, privacy, sensitive data checks
    REGRESSION = "REGRESSION"         # Gold standard test case adherence


class StageInput(BaseModel):
    layer: ContextLayer
    path: str
    description: Optional[str] = None
    sections: Optional[List[str]] = None  # Specific markdown headers to extract
    required: bool = True


class StageOutput(BaseModel):
    filename: str
    target_dir: str = "output"
    description: Optional[str] = None
    format: str = "markdown"


class ValidationRule(BaseModel):
    id: str
    dimension: ValidationDimension
    name: str
    description: str
    rule_type: str                    # e.g., "file_exists", "header_exists", "word_count", "regex_match", "cross_stage_match", "llm_judge"
    params: Dict[str, Any] = Field(default_factory=dict)
    severity: str = "error"           # "error" or "warning"


class ValidationCheckResult(BaseModel):
    rule_id: str
    dimension: ValidationDimension
    passed: bool
    message: str
    severity: str = "error"
    details: Dict[str, Any] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    passed: bool
    checks: List[ValidationCheckResult] = Field(default_factory=list)
    failure_type: Optional[FailureType] = None
    summary: str = ""
    timestamp: float = Field(default_factory=time.time)

    def add_check(self, check: ValidationCheckResult) -> None:
        self.checks.append(check)
        if not check.passed and check.severity == "error":
            self.passed = False


class ProvenanceMarker(BaseModel):
    output_target: str
    section_or_line: str
    source_layer: ContextLayer
    source_file: str
    source_identifier: str            # Line number, header name, or rule ID
    snippet: Optional[str] = None


class LayerTokenBreakdown(BaseModel):
    l0_tokens: int = 0
    l1_tokens: int = 0
    l2_tokens: int = 0
    l3_tokens: int = 0
    l4_tokens: int = 0
    total_tokens: int = 0
    monolithic_comparison_tokens: int = 0
    token_savings_percent: float = 0.0


class StageContract(BaseModel):
    stage_id: str                     # e.g. "01_research"
    order: int                        # e.g. 1
    title: str                        # e.g. "Research Synthesis"
    description: str = ""
    inputs: List[StageInput] = Field(default_factory=list)
    process_instructions: str = ""
    outputs: List[StageOutput] = Field(default_factory=list)
    validation_rules: List[ValidationRule] = Field(default_factory=list)
    breakpoints: List[str] = Field(default_factory=list)
    deterministic_tools: List[str] = Field(default_factory=list)
    raw_markdown: str = ""
    contract_file_path: Optional[str] = None


class StageExecutionResult(BaseModel):
    stage_id: str
    status: StageStatus
    start_time: float = Field(default_factory=time.time)
    end_time: Optional[float] = None
    duration_sec: float = 0.0
    outputs_produced: List[str] = Field(default_factory=list)
    token_breakdown: LayerTokenBreakdown = Field(default_factory=LayerTokenBreakdown)
    validation: Optional[ValidationResult] = None
    provenance_markers: List[ProvenanceMarker] = Field(default_factory=list)
    execution_trace: List[str] = Field(default_factory=list)
    cached: bool = False
    error: Optional[str] = None


class RootCauseHypothesis(BaseModel):
    id: str
    failure_type: FailureType
    confidence: float                 # 0.0 - 1.0
    source_layer: ContextLayer
    source_file: str
    description: str
    rationale: str
    recommended_patch_type: str       # "CONTRACT_AMENDMENT", "RULE_UPDATE", "INPUT_SCOPING", "RETRY_WITH_CONTEXT"


class HealingPatch(BaseModel):
    id: str
    hypothesis_id: str
    target_file: str
    original_content: str
    patched_content: str
    diff_summary: str
    reason: str
    created_at: float = Field(default_factory=time.time)


class HealingResult(BaseModel):
    patch_id: str
    target_file: str
    sandboxed_validation_passed: bool
    regression_tests_passed: bool
    promoted: bool
    metrics_delta: Dict[str, Any] = Field(default_factory=dict)
    log: List[str] = Field(default_factory=list)


class RunSummary(BaseModel):
    run_id: str
    workspace_name: str
    objective: str
    status: str
    started_at: float
    completed_at: float
    duration_total_sec: float
    stages_executed: List[str]
    stages_cached: List[str]
    total_tokens_used: int
    total_tokens_monolithic_estimate: int
    token_savings_percent: float
    validation_pass_rate: float
    failures_encountered: int
    repairs_attempted: int
    repairs_promoted: int
    artifacts_produced: List[str]
    stage_results: Dict[str, StageExecutionResult] = Field(default_factory=dict)
    lessons_learned: List[str] = Field(default_factory=list)
