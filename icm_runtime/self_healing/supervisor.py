"""
Autonomous Self-Healing Supervisory Controller.
Implements the 12-step Operating Loop and Self-Healing Lifecycle:
OBSERVE -> HYPOTHESIZE -> PATCH -> SANDBOX -> VALIDATE -> REGRESSION TEST -> COMPARE -> PROMOTE OR REVERT.
"""

from __future__ import annotations
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from icm_runtime.core.models import (
    StageContract,
    ValidationResult,
    HealingPatch,
    HealingResult,
    FailureType,
)
from icm_runtime.self_healing.diagnoser import RootCauseDiagnoser
from icm_runtime.self_healing.patcher import SourcePatcher
from icm_runtime.self_healing.sandbox import SelfHealingSandbox
from icm_runtime.self_healing.learning import LearningTracker
from icm_runtime.providers.base import BaseLLMProvider


class SelfHealingSupervisor:
    """Supervisory controller orchestrating automated diagnosis and sandboxed self-repair."""

    def __init__(self, workspace_root: Path, provider: Optional[BaseLLMProvider] = None):
        self.workspace_root = Path(workspace_root).resolve()
        self.provider = provider
        self.sandbox = SelfHealingSandbox(self.workspace_root, provider=self.provider)
        self.learning_tracker = LearningTracker(self.workspace_root)

    def attempt_self_heal(
        self,
        stage_id: str,
        contract: StageContract,
        validation_result: ValidationResult,
    ) -> Tuple[bool, Optional[HealingResult]]:
        """
        Executes the self-healing lifecycle for a failed stage.
        Returns: (success, healing_result)
        """
        # 1. OBSERVE & RECORD failure in learning history
        ftype_str = validation_result.failure_type.value if validation_result.failure_type else "UNKNOWN"
        self.learning_tracker.record_validator_failure(stage_id, ftype_str, validation_result.summary)

        # 2. HYPOTHESIZE competing root causes
        hypotheses = RootCauseDiagnoser.diagnose(stage_id, contract, validation_result)
        if not hypotheses:
            return False, None

        # 3. SELECT smallest safe intervention & generate PATCH
        top_hypothesis = hypotheses[0]
        patch = SourcePatcher.generate_patch(
            workspace_root=self.workspace_root,
            hypothesis=top_hypothesis,
            contract=contract,
            validation_result=validation_result,
        )
        if not patch:
            return False, None

        # 4. SANDBOX, VALIDATE, REGRESSION TEST, and PROMOTE
        healing_result = self.sandbox.evaluate_and_promote(patch, stage_id=stage_id)

        return healing_result.promoted, healing_result
