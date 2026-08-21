# Topic Brief: Interpretable Context Methodology (ICM)

## Background
Modern multi-agent frameworks (CrewAI, AutoGen, LangChain) introduce excessive coordination code, high token costs, and opaque black-box loops for sequential workflows.

## Core Breakthrough
Interpretable Context Methodology (ICM) [arXiv:2603.16021v2] demonstrates that folder structure and plain markdown files replace orchestration code.
- 5-Layer Context Hierarchy (L0..L4)
- Multi-pass incremental compilation
- Glass-box observability: inspect and edit every intermediate output directly on disk.
