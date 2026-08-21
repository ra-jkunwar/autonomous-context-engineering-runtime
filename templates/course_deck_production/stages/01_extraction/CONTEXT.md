# Stage 01: Content Extraction

## Inputs
- Layer 3 (reference): ../../_config/voice.md
- Layer 4 (working): references/source_document.md

## Process
Extract the core problem statement, 3 key technical claims, architecture components, and empirical results.

## Outputs
- extracted_concepts.md -> output/

## Verification
- [STRUCTURAL] type: file_exists, target: extracted_concepts.md
- [CONSTRAINTS] type: word_count, min: 50, max: 2000
