"""
Incremental Compilation and Artifact Cache.
Implements Section 6.1 of ICM paper (ICM as Multi-Pass Incremental Compilation).
"""

from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, List, Set


class IncrementalCache:
    """
    Tracks context hashes and artifact checksums to prevent redundant model calls.
    If inputs, instructions, and reference rules are unchanged, stages are skipped (CACHED).
    """

    def __init__(self, workspace_root: Path):
        self.workspace_root = Path(workspace_root)
        self.cache_file = self.workspace_root / ".icm_cache.json"
        self.manifest: Dict[str, Any] = self._load_manifest()

    def _load_manifest(self) -> Dict[str, Any]:
        if self.cache_file.exists():
            try:
                return json.loads(self.cache_file.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def save_manifest(self) -> None:
        try:
            self.cache_file.write_text(json.dumps(self.manifest, indent=2), encoding="utf-8")
        except Exception:
            pass

    def is_stage_cached(self, stage_id: str, context_hash: str, output_files: List[Path]) -> bool:
        """Checks if stage context hash matches and all output files exist on disk."""
        if stage_id not in self.manifest:
            return False

        entry = self.manifest[stage_id]
        if entry.get("context_hash") != context_hash:
            return False

        # Verify output files actually exist and are non-empty
        for out_file in output_files:
            if not out_file.exists() or out_file.stat().st_size == 0:
                return False

        return True

    def record_stage_success(self, stage_id: str, context_hash: str, output_files: Dict[str, str]) -> None:
        """Stores cache entry for a successful stage run."""
        self.manifest[stage_id] = {
            "context_hash": context_hash,
            "output_files": list(output_files.keys()),
        }
        self.save_manifest()

    def invalidate_stage(self, stage_id: str) -> None:
        """Invalidates cache for a specific stage."""
        if stage_id in self.manifest:
            del self.manifest[stage_id]
            self.save_manifest()

    def clear(self) -> None:
        self.manifest.clear()
        if self.cache_file.exists():
            try:
                self.cache_file.unlink()
            except Exception:
                pass
