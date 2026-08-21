# Engineering & Runtime Conventions (Layer 3)

## Coding & Architectural Conventions
- Python 3.10+ with strict type hinting and Pydantic v2 schemas.
- 5-Layer Context scoping with explicit layer annotations.
- Deterministic operations execute locally via standard Python library.
- Sandboxed self-healing must run isolated regression tests before any production modification.
