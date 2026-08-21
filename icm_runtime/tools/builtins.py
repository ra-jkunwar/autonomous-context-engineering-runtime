"""
Built-in deterministic tools for mechanical operations.
"""

from __future__ import annotations
import json
import difflib
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from icm_runtime.tools.registry import default_tool_registry


def extract_pdf_text(pdf_path: str, max_pages: Optional[int] = None) -> str:
    """Extract plain text from a local PDF file."""
    p = Path(pdf_path)
    if not p.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    import pypdf
    reader = pypdf.PdfReader(str(p))
    pages = reader.pages[:max_pages] if max_pages else reader.pages
    output_lines = []
    for i, page in enumerate(pages, 1):
        txt = page.extract_text() or ""
        output_lines.append(f"=== PAGE {i} ===\n{txt}\n")
    return "\n".join(output_lines)


def calculate_diff(original: str, modified: str, fromfile: str = "original", tofile: str = "modified") -> str:
    """Calculate unified diff between two text strings."""
    orig_lines = original.splitlines(keepends=True)
    mod_lines = modified.splitlines(keepends=True)
    diff = difflib.unified_diff(orig_lines, mod_lines, fromfile=fromfile, tofile=tofile)
    return "".join(diff)


def text_statistics(text: str) -> Dict[str, Any]:
    """Compute deterministic text metrics (word count, sentence count, reading time)."""
    words = len(text.split())
    chars = len(text)
    sentences = len(re.findall(r"[.!?]+", text)) or 1
    # 200 words per minute average reading speed
    reading_time_min = round(words / 200.0, 2)
    # Estimate speech duration at 130 words/min
    speaking_time_min = round(words / 130.0, 2)

    return {
        "word_count": words,
        "character_count": chars,
        "sentence_count": sentences,
        "reading_time_min": reading_time_min,
        "speaking_time_min": speaking_time_min,
        "avg_words_per_sentence": round(words / sentences, 1),
    }


def format_markdown_table(headers: List[str], rows: List[List[Any]]) -> str:
    """Formats 2D matrix into standard markdown table."""
    if not headers or not rows:
        return ""
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(cell)))

    header_line = "| " + " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers)) + " |"
    separator = "|-" + "-|-".join("-" * col_widths[i] for i in range(len(headers))) + "-|"
    data_lines = [
        "| " + " | ".join(str(cell).ljust(col_widths[i]) for i, cell in enumerate(row)) + " |"
        for row in rows
    ]
    return "\n".join([header_line, separator] + data_lines)


# Register all built-ins
default_tool_registry.register("extract_pdf_text", "Extract text from PDF", extract_pdf_text)
default_tool_registry.register("calculate_diff", "Calculate unified diff between strings", calculate_diff)
default_tool_registry.register("text_statistics", "Calculate text metrics", text_statistics)
default_tool_registry.register("format_markdown_table", "Format markdown table", format_markdown_table)
