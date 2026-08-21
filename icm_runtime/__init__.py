"""
ICM Runtime - Autonomous Self-Healing Context Engineering Runtime.
Based on Interpretable Context Methodology (ICM) [arXiv:2603.16021v2].
"""

__version__ = "1.0.0"
__author__ = "Autonomous AI Systems"

from icm_runtime.core.models import (
    ContextLayer,
    StageContract,
    StageStatus,
    ValidationResult,
    FailureType,
    ExecutionMode,
    RunSummary,
)
from icm_runtime.core.workspace import Workspace
from icm_runtime.execution.pipeline import PipelineRunner
from icm_runtime.self_healing.supervisor import SelfHealingSupervisor

__all__ = [
    "ContextLayer",
    "StageContract",
    "StageStatus",
    "ValidationResult",
    "FailureType",
    "ExecutionMode",
    "RunSummary",
    "Workspace",
    "PipelineRunner",
    "SelfHealingSupervisor",
]
