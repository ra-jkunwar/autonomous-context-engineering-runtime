"""
Scoped file loader with section extraction and checksum computation.
"""

from __future__ import annotations
import hashlib
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from icm_runtime.core.models import ContextLayer, StageInput


class ScopedFileLoader:
    """
    Loads only the explicitly requested files and sections,
    computing checksums for cache invalidation.
    """

    @staticmethod
    def compute_sha256(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    @staticmethod
    def compute_file_sha256(file_path: Path) -> str:
        if not file_path.exists():
            return ""
        content = file_path.read_bytes()
        return hashlib.sha256(content).hexdigest()

    @classmethod
    def load_stage_input(
        cls,
        stage_input: StageInput,
        stage_dir: Path,
        workspace_root: Path,
    ) -> Tuple[Optional[str], Optional[Path], str]:
        """
        Resolves and loads content for a declared StageInput.
        Returns: (content_string, resolved_path, sha256_checksum)
        """
        # Try resolving relative to stage_dir first
        resolved = (stage_dir / stage_input.path).resolve()
        if not resolved.exists():
            # Try resolving relative to workspace_root
            cleaned_rel = stage_input.path.lstrip("./\\")
            resolved = (workspace_root / cleaned_rel).resolve()

        if not resolved.exists():
            if stage_input.required:
                return (None, None, "")
            return ("", resolved, "")

        # If it's a directory (e.g. ../01_research/output/)
        if resolved.is_dir():
            combined_texts = []
            dir_hash = hashlib.sha256()
            for f in sorted(resolved.glob("*.*")):
                if f.is_file() and not f.name.startswith("."):
                    txt = f.read_text(encoding="utf-8", errors="replace")
                    combined_texts.append(f"### File: {f.name}\n{txt}\n")
                    dir_hash.update(f.read_bytes())
            full_content = "\n".join(combined_texts)
            return (full_content, resolved, dir_hash.hexdigest())

        # Single file
        raw_text = resolved.read_text(encoding="utf-8", errors="replace")
        checksum = cls.compute_sha256(raw_text)

        # If specific sections requested
        if stage_input.sections:
            extracted = cls.extract_sections(raw_text, stage_input.sections)
            return (extracted, resolved, checksum)

        return (raw_text, resolved, checksum)

    @classmethod
    def extract_sections(cls, markdown: str, target_sections: List[str]) -> str:
        """Extracts specific markdown sections by matching headings."""
        lines = markdown.splitlines()
        extracted_lines = []
        capturing = False
        current_level = 0

        target_set = {s.strip().lower() for s in target_sections}

        for line in lines:
            header_match = re.match(r"^(#{1,6})\s+(.*)$", line)
            if header_match:
                level = len(header_match.group(1))
                h_text = header_match.group(2).strip().lower()

                if any(t in h_text for t in target_set):
                    capturing = True
                    current_level = level
                    extracted_lines.append(line)
                    continue
                elif capturing and level <= current_level:
                    capturing = False

            if capturing:
                extracted_lines.append(line)

        if not extracted_lines:
            # Fallback if no exact section match found: return full text with note
            return markdown

        return "\n".join(extracted_lines)
