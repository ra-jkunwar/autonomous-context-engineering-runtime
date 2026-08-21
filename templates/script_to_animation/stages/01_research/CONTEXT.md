# Stage 01: Research Synthesis

## Description
Synthesizes topic briefs and empirical data into structured research points and narrative angles.

## Inputs
- Layer 3 (reference): ../../_config/voice.md
- Layer 4 (working): references/topic_brief.md

## Process
Analyze the topic brief.
Extract 3 distinct narrative angles with supporting data, token counts, and architectural implications.
Organize into Executive Summary, Key Narrative Angles, and Supporting Data.

## Outputs
- research_brief.md -> output/

## Verification
- [STRUCTURAL] type: file_exists, target: research_brief.md
- [STRUCTURAL] type: required_headers, headers: ["Executive Summary", "Key Narrative Angles", "Supporting Data"]
- [CONSTRAINTS] type: word_count, min: 100, max: 2000
- [CONSTRAINTS] type: forbidden_phrases, phrases: ["in conclusion", "furthermore"]
