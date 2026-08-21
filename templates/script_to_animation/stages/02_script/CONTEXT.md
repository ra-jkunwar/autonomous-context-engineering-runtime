# Stage 02: Script Generation

## Description
Transforms synthesized research brief into an engaging 3-act narrative script for animation.

## Inputs
- Layer 4 (working): ../01_research/output/research_brief.md
- Layer 3 (reference): ../../_config/voice.md

## Process
Read the research brief and voice guidelines.
Craft a 3-act narrative script:
- Act 1: The Multi-Agent Complexity Problem
- Act 2: The Filesystem as Agent Architecture
- Act 3: Production Results & The Road Ahead
Maintain punchy, technical pacing.

## Outputs
- script_draft.md -> output/

## Verification
- [STRUCTURAL] type: file_exists, target: script_draft.md
- [STRUCTURAL] type: required_headers, headers: ["Act 1", "Act 2", "Act 3"]
- [CONSTRAINTS] type: word_count, min: 100, max: 2500
- [CROSS_STAGE] type: cross_stage_match, source_stage: 01_research, source_file: research_brief.md, target_file: script_draft.md
