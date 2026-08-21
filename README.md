# ICM Runtime: Autonomous Self-Healing Context Engineering Runtime

Production implementation of the **Interpretable Context Methodology (ICM)** research paper:
> *Interpretable Context Methodology: Folder Structure as Agent Architecture* (Jake Van Clief & David McDermott, arXiv:2603.16021v2, March 2026).

---

## 🌟 Key Capabilities

1. **5-Layer Context Hierarchy**:
   - **Layer 0**: Global Identity & Directory Map (`CLAUDE.md`, `WORKSPACE.md`)
   - **Layer 1**: Task Routing & Stage Index (`CONTEXT.md`)
   - **Layer 2**: Stage Contracts with explicit Inputs, Process, and Outputs (`stages/XX/CONTEXT.md`)
   - **Layer 3**: Reference Material & Rules (*The Factory*: `_config/`, `references/`)
   - **Layer 4**: Working Artifacts (*The Product*: `output/`, `inputs/`)

2. **Multi-Pass Incremental Compilation & Caching**:
   - File-hash dependency tracking prevents redundant model executions.
   - Modifying a single stage or reference file only recompiles affected downstream stages.

3. **6-Dimension Multi-Dimensional Validation**:
   - Automated evaluation across: **Structural**, **Constraints**, **Semantic**, **Cross-Stage**, **Safety**, and **Regression** dimensions.
   - Classification of failures into: `TRANSIENT`, `TOOL_FAILURE`, `CONTEXT_FAILURE`, `PROMPT_FAILURE`, `REFERENCE_FAILURE`, `UPSTREAM_ARTIFACT_FAILURE`, `LOGIC_FAILURE`.

4. **Semantic Debugging & Output Provenance**:
   - Provenance sidecar maps (`.provenance.json`) link every output section back to its originating Layer 2 instruction or Layer 3 constraint.
   - Automated cross-stage trace auditing detects topic drift, pacing misalignment, or missing sections.

5. **Autonomous Self-Healing Supervisor**:
   - Executes the 12-step supervisory operating loop:
     `OBSERVE -> HYPOTHESIZE -> PATCH -> SANDBOX -> VALIDATE -> REGRESSION TEST -> COMPARE -> PROMOTE OR REVERT`
   - Preserves source integrity: fixes the prompt and reference factory rather than applying temporary patches to outputs.

6. **Interactive Glass-Box Web Dashboard & REST/WebSocket API**:
   - Live visual pipeline DAG, real-time token composition charts reproducing Figure 3 from the paper, interactive review gates, and live self-healing streaming console.

---

## 🚀 Quickstart

### 1. Run the End-to-End Demo
```bash
python run_demo.py
```

### 2. Run Test Suite
```bash
pytest tests/ -v
```

### 3. Launch the Interactive Web Dashboard
```bash
python -m icm_runtime.cli.main serve --port 8000
```
Open [http://localhost:8000](http://localhost:8000) in your browser.

### 4. CLI Usage
```bash
# Validate workspace integrity
python -m icm_runtime.cli.main validate

# Execute autonomous production pipeline
python -m icm_runtime.cli.main run --mode autonomous

# Execute with remote or local Ollama
python -m icm_runtime.cli.main run --provider ollama --ollama-url http://your-remote-ip:11434 --model llama3.2

# View layer-by-layer token breakdown & efficiency
python -m icm_runtime.cli.main stats
```

---

## 📁 Repository Structure

- `icm_runtime/`: Core Python runtime engine
  - `core/`: 5-layer hierarchy, stage contract parser, workspace manager, models
  - `context/`: Scoper, tokenizer, section extractor
  - `execution/`: DAG, incremental cache, stage executor, pipeline runner
  - `validation/`: 6-dimension validator engine, rule evaluators, failure classifier
  - `debugging/`: Provenance tracer, cross-stage auditor, interactive debugger
  - `self_healing/`: Supervisor, diagnoser, patcher, sandbox, longitudinal learning tracker
  - `providers/`: Provider-agnostic engine (Gemini, Claude, OpenAI, Ollama, Mock)
  - `tools/`: Deterministic mechanical tool registry
  - `api/`: FastAPI REST endpoints and WebSocket manager
  - `cli/`: Rich CLI interface
- `web/`: Glassmorphism Web Dashboard (HTML/CSS/JS)
- `templates/`: Production pipelines from the paper (`script_to_animation`, `course_deck_production`, `workspace_builder`)
- `tests/`: Comprehensive test suite
