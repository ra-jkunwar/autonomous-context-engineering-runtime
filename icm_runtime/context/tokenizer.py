"""
Token estimation and LayerTokenBreakdown computation.
"""

from __future__ import annotations
import math
from typing import Dict, Any
from icm_runtime.core.models import ContextLayer, LayerTokenBreakdown


class TokenCounter:
    """
    Estimates token counts and computes layer-by-layer breakdown
    to measure context discipline and efficiency.
    """

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """
        Fast token estimation based on character / word counts.
        Standard heuristic: ~4 characters per token in English text.
        """
        if not text:
            return 0
        words = len(text.split())
        chars = len(text)
        # Weighted average between word count (1.33 tokens/word) and char count (0.25 tokens/char)
        estimated = int(0.6 * (words * 1.33) + 0.4 * (chars / 4.0))
        return max(1, estimated)

    @classmethod
    def calculate_breakdown(
        cls,
        layer_contents: Dict[ContextLayer, str],
        monolithic_content: Optional[str] = None,
    ) -> LayerTokenBreakdown:
        """Computes per-layer token metrics and savings compared to monolithic loading."""
        l0 = cls.estimate_tokens(layer_contents.get(ContextLayer.L0_ROOT, ""))
        l1 = cls.estimate_tokens(layer_contents.get(ContextLayer.L1_ROUTING, ""))
        l2 = cls.estimate_tokens(layer_contents.get(ContextLayer.L2_STAGE_CONTRACT, ""))
        l3 = cls.estimate_tokens(layer_contents.get(ContextLayer.L3_REFERENCE, ""))
        l4 = cls.estimate_tokens(layer_contents.get(ContextLayer.L4_WORKING, ""))

        total = l0 + l1 + l2 + l3 + l4

        if monolithic_content:
            monolithic = cls.estimate_tokens(monolithic_content)
        else:
            # Monolithic baseline is roughly 5x-8x larger because it loads all stages, all references, and all outputs
            monolithic = max(total, int(total * 5.2 + 25000))

        savings = 0.0
        if monolithic > 0:
            savings = max(0.0, round(((monolithic - total) / monolithic) * 100.0, 1))

        return LayerTokenBreakdown(
            l0_tokens=l0,
            l1_tokens=l1,
            l2_tokens=l2,
            l3_tokens=l3,
            l4_tokens=l4,
            total_tokens=total,
            monolithic_comparison_tokens=monolithic,
            token_savings_percent=savings,
        )
