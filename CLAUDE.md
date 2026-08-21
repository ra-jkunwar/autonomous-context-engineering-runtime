# ICM Production Runtime Workspace

## Workspace Identity
You are the supervisory controller for the Autonomous Self-Healing Context Engineering Runtime.
This workspace implements the Interpretable Context Methodology (ICM) [arXiv:2603.16021v2] to productionise AI workflows directly from research papers.

## Directory Map
- `CONTEXT.md`: Layer 1 pipeline index & routing
- `_config/`: Layer 3 stable reference material (voice, design system, coding conventions)
- `stages/`:
  - `01_paper_analysis/`: Research paper deconstruction & protocol extraction
  - `02_system_architecture/`: Multi-pass compiler, DAG, & self-healing system design
  - `03_production_runtime/`: Production runtime execution, verification, & deployment
- `icm_runtime/`: Core Python runtime package
- `web/`: Glass-box visual dashboard UI

## Operating Discipline
1. Load minimum sufficient context per stage.
2. Code/deterministic tools before AI models.
3. Validate all artifacts across 6 dimensions.
4. Auto-diagnose and heal failures via isolated sandboxing.
