"""
Deterministic & Mock LLM Provider for offline execution, testing, and sandbox verification.
"""

from __future__ import annotations
import re
import time
from typing import Dict, Any, Optional
from icm_runtime.providers.base import BaseLLMProvider, LLMResponse


class MockLLMProvider(BaseLLMProvider):
    """
    Deterministic provider that generates appropriate structured outputs
    based on stage prompt analysis, supporting repeatable tests and sandbox evaluations.
    """

    def __init__(self, fail_rules: Optional[Dict[str, str]] = None):
        self.fail_rules = fail_rules or {}  # stage_id/keyword -> simulated failure mode

    def is_available(self) -> bool:
        return True

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        start = time.time()
        
        # Check simulated failure rules
        for trigger, fail_behavior in self.fail_rules.items():
            if trigger.lower() in user_prompt.lower() or trigger.lower() in system_prompt.lower():
                if fail_behavior == "forbidden_word":
                    return LLMResponse(
                        text="```markdown:output.md\n# Output\nFurthermore, in conclusion we summarize the findings.\n```",
                        model="mock-deterministic",
                        latency_sec=time.time() - start,
                    )
                elif fail_behavior == "short_word_count":
                    return LLMResponse(
                        text="```markdown:output.md\n# Output\nToo short.\n```",
                        model="mock-deterministic",
                        latency_sec=time.time() - start,
                    )

        # Detect expected output filenames from prompt
        output_files = re.findall(r"File:\s*`([^`]+)`", user_prompt)
        if not output_files:
            output_files = ["output.md"]

        responses = []
        for out_file in output_files:
            content = self._generate_synthetic_content(out_file, user_prompt, system_prompt)
            responses.append(f"```{out_file}\n{content}\n```")

        full_text = "\n\n".join(responses)
        latency = round(time.time() - start, 3)

        return LLMResponse(
            text=full_text,
            model=model or "mock-v1",
            prompt_tokens=len(user_prompt.split()) + len(system_prompt.split()),
            completion_tokens=len(full_text.split()),
            total_tokens=len(user_prompt.split()) + len(system_prompt.split()) + len(full_text.split()),
            latency_sec=latency,
        )

    def _generate_synthetic_content(self, filename: str, user_prompt: str, system_prompt: str) -> str:
        prompt_lower = user_prompt.lower()
        
        if "research" in filename.lower() or "research" in prompt_lower:
            return """# Research Brief & Narrative Synthesis

## Executive Summary
This document provides empirical research and narrative angles for the topic.
Key findings demonstrate significant performance gains using modular context architectures.

## Key Narrative Angles
1. **The Architecture of Simplicity**: Replacing complex agent frameworks with filesystem structures.
2. **Context Efficiency**: Achieving up to 80% token reduction via scoped layer loading.
3. **Glass-Box Observability**: Enabling instant human inspection without custom telemetry.

## Supporting Data & Benchmarks
- Monolithic context token count: ~42,000 tokens
- Scoped ICM context token count: ~4,900 tokens (88% reduction)
- Human intervention curve: U-shaped (heavy at Stage 1 & Final Stage).
"""

        elif "script" in filename.lower() or "script" in prompt_lower:
            return """# Script Draft: Interpretable Context Methodology

## Act 1: The Multi-Agent Complexity Problem
Every engineer building AI workflows runs into the same wall: multi-agent frameworks become unwieldy black boxes.
Changing a single prompt requires editing orchestration code and redeploying the entire stack.

## Act 2: The Filesystem as Agent Architecture
What if your folder structure was the agent architecture?
Numbered folders represent sequential stages. Plain markdown files define the inputs and process.
One model reads only the files it needs for each stage.

## Act 3: Production Results & The Road Ahead
The results speak for themselves: faster iteration, zero server overhead, and complete transparency.
Every intermediate output is a file you can inspect, edit, and verify.
"""

        elif "deck" in filename.lower() or "slide" in filename.lower():
            return """# Presentation Structure: Interpretable Context Methodology

## Slide 1: Title Slide
- **Title**: Interpretable Context Methodology
- **Subtitle**: Folder Structure as Agent Architecture
- **Speaker Notes**: Introduce the core premise of replacing framework orchestration with filesystem structure.

## Slide 2: The Core Problem
- **Bullet 1**: Current frameworks introduce heavy engineering overhead for sequential tasks.
- **Bullet 2**: Monolithic context windows suffer from 'Lost in the Middle' degradation.
- **Bullet 3**: Debugging opaque multi-agent loops is slow and expensive.

## Slide 3: The 5-Layer Context Hierarchy
- **Layer 0**: Global Identity & Directory Map
- **Layer 1**: Task Routing & Index
- **Layer 2**: Stage Contracts
- **Layer 3**: Reference Rules (The Factory)
- **Layer 4**: Working Artifacts (The Product)
"""

        elif "spec" in filename.lower() or "production" in filename.lower() or "animation" in filename.lower():
            return """# Animation Specification & Remotion Video Config

## Scene 1: Problem Overview (0:00 - 0:15)
- **Visual Description**: Graph of complex agent spaghetti code simplifying into clean folders.
- **Pacing**: Fast dynamic cuts, 24fps, primary color #1e293b, accent #6366f1.
- **Voiceover Timing**: Aligns with Act 1 of Script.

## Scene 2: The 5-Layer Stack (0:15 - 0:45)
- **Visual Description**: Stacked 3D glass cards highlighting Layer 0 through Layer 4.
- **Transitions**: Smooth slide-in from bottom with cubic-bezier easing.
- **Voiceover Timing**: Aligns with Act 2 of Script.

## Scene 3: Token Efficiency Chart (0:45 - 1:00)
- **Visual Description**: Bar chart comparing 42k monolithic tokens vs 4.9k scoped ICM tokens.
- **Voiceover Timing**: Aligns with Act 3 of Script.
"""

        # Generic markdown fallback
        return f"""# Stage Output: {filename}

## Overview
Synthesized output produced deterministically by the Autonomous Context Engineering Runtime.

## Key Sections
- Section 1: Context scoping verified and aligned with reference rules.
- Section 2: Intermediate representations validated against stage criteria.
- Section 3: Traceability and provenance recorded for all output blocks.
"""
