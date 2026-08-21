"""
Unit tests for Incremental Compilation Cache.
"""

from pathlib import Path
from icm_runtime.execution.cache import IncrementalCache


def test_incremental_cache(tmp_path):
    root = tmp_path
    cache = IncrementalCache(root)

    out_file = root / "out.md"
    out_file.write_text("content", encoding="utf-8")

    assert not cache.is_stage_cached("01_research", "hash123", [out_file])

    cache.record_stage_success("01_research", "hash123", {"out.md": "content"})
    assert cache.is_stage_cached("01_research", "hash123", [out_file])

    # Invalidate if hash changes
    assert not cache.is_stage_cached("01_research", "hash999", [out_file])

    # Invalidate stage explicitly
    cache.invalidate_stage("01_research")
    assert not cache.is_stage_cached("01_research", "hash123", [out_file])
