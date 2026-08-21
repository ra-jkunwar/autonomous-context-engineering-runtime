# Stage 03: Remotion Production & Specs

## Description
Generates scene-by-scene animation specifications and video configuration matching the script.

## Inputs
- Layer 4 (working): ../02_script/output/script_draft.md
- Layer 3 (reference): ../../_config/design_system.md

## Process
Analyze the script draft and design system.
Generate detailed scene visual specs and timings corresponding to each script act:
- Scene 1: Problem Overview
- Scene 2: The 5-Layer Stack
- Scene 3: Token Efficiency Chart
Include colors, timing, and motion easing.

## Outputs
- animation_spec.md -> output/

## Verification
- [STRUCTURAL] type: file_exists, target: animation_spec.md
- [STRUCTURAL] type: required_headers, headers: ["Scene 1", "Scene 2", "Scene 3"]
- [CONSTRAINTS] type: word_count, min: 100, max: 3000
- [CROSS_STAGE] type: cross_stage_match, source_stage: 02_script, source_file: script_draft.md, target_file: animation_spec.md
