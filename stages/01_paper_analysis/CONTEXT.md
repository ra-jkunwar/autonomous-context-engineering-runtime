# Stage 01: Research Paper Analysis

## Description
Analyzes `2603.16021v2.pdf` / `extracted_paper.txt` to extract the complete ICM specification, 5 layers, and compiler analogies.

## Inputs
- Layer 3 (reference): ../../_config/voice.md
- Layer 4 (working): ../../extracted_paper.txt

## Process
Extract the core problem statement, 5-layer hierarchy definitions, stage contract specifications, and the 3 future directions (incremental compilation, semantic debugging, source integrity/self-healing).

## Outputs
- icm_specification.md -> output/

## Verification
- [STRUCTURAL] type: file_exists, target: icm_specification.md
- [STRUCTURAL] type: required_headers, headers: ["Executive Summary", "5-Layer Context Hierarchy", "Incremental Compilation & Semantic Debugging"]
- [CONSTRAINTS] type: word_count, min: 100, max: 3000
