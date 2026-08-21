"""
Parser and Serializer for Stage Contracts (CONTEXT.md).
"""

from __future__ import annotations
import re
from pathlib import Path
from typing import List, Optional, Dict, Any
from icm_runtime.core.models import (
    StageContract,
    StageInput,
    StageOutput,
    ValidationRule,
    ValidationDimension,
    ContextLayer,
)


class StageContractParser:
    """
    Parses a stage's CONTEXT.md into a structured StageContract model.
    Handles Inputs (Layer 3 reference / Layer 4 working), Process instructions,
    Outputs, Verification rules, and Breakpoints.
    """

    @classmethod
    def parse_file(cls, file_path: Union[str, Path], stage_id: Optional[str] = None, order: int = 1) -> StageContract:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Stage contract not found at: {path}")

        content = path.read_text(encoding="utf-8")
        if not stage_id:
            stage_id = path.parent.name

        # Extract order from prefix if present, e.g. "02_script" -> 2
        match = re.match(r"^(\d+)_", stage_id)
        if match:
            order = int(match.group(1))

        return cls.parse_markdown(content, stage_id=stage_id, order=order, file_path=str(path))

    @classmethod
    def parse_markdown(cls, markdown: str, stage_id: str, order: int = 1, file_path: Optional[str] = None) -> StageContract:
        lines = markdown.splitlines()

        title = stage_id.replace("_", " ").title()
        description = ""
        inputs: List[StageInput] = []
        process_lines: List[str] = []
        outputs: List[StageOutput] = []
        validation_rules: List[ValidationRule] = []
        breakpoints: List[str] = []
        tools: List[str] = []

        current_section = None

        # Title extraction from H1
        for line in lines:
            line_str = line.strip()
            if line_str.startswith("# "):
                title = line_str[2:].strip()
                break

        for line in lines:
            trimmed = line.strip()
            if not trimmed:
                if current_section == "process":
                    process_lines.append("")
                continue

            # Check section headers
            if trimmed.startswith("## "):
                header = trimmed[3:].strip().lower()
                if "input" in header:
                    current_section = "inputs"
                elif "process" in header or "instruction" in header:
                    current_section = "process"
                elif "output" in header:
                    current_section = "outputs"
                elif "verify" in header or "validation" in header or "check" in header:
                    current_section = "validation"
                elif "breakpoint" in header:
                    current_section = "breakpoints"
                elif "tool" in header:
                    current_section = "tools"
                elif "description" in header:
                    current_section = "description"
                else:
                    current_section = "other"
                continue

            # Parse lines based on current section
            if current_section == "description":
                description += (" " + trimmed if description else trimmed)

            elif current_section == "inputs":
                parsed_input = cls._parse_input_line(trimmed)
                if parsed_input:
                    inputs.append(parsed_input)

            elif current_section == "process":
                process_lines.append(line)

            elif current_section == "outputs":
                parsed_output = cls._parse_output_line(trimmed)
                if parsed_output:
                    outputs.append(parsed_output)

            elif current_section == "validation":
                parsed_rule = cls._parse_validation_line(trimmed)
                if parsed_rule:
                    validation_rules.append(parsed_rule)

            elif current_section == "breakpoints":
                if trimmed.startswith("- ") or trimmed.startswith("* "):
                    bp_name = trimmed[2:].strip()
                    if bp_name:
                        breakpoints.append(bp_name)

            elif current_section == "tools":
                if trimmed.startswith("- ") or trimmed.startswith("* "):
                    t_name = trimmed[2:].strip()
                    if t_name:
                        tools.append(t_name)

        # Build StageContract
        return StageContract(
            stage_id=stage_id,
            order=order,
            title=title,
            description=description,
            inputs=inputs,
            process_instructions="\n".join(process_lines).strip(),
            outputs=outputs,
            validation_rules=validation_rules,
            breakpoints=breakpoints,
            deterministic_tools=tools,
            raw_markdown=markdown,
            contract_file_path=file_path,
        )

    @classmethod
    def _parse_input_line(cls, line: str) -> Optional[StageInput]:
        # Examples:
        # - Layer 4 (working): ../01_research/output/research_brief.md
        # - Layer 3 (reference): ../../_config/voice.md
        # - ../01_research/output/
        # - references/script_structure.md [sections: Act 1, Act 2]
        cleaned = re.sub(r"^[-*]\s*", "", line)
        if not cleaned:
            return None

        layer = ContextLayer.L4_WORKING
        if "layer 3" in cleaned.lower() or "reference" in cleaned.lower() or "_config" in cleaned or "shared" in cleaned:
            layer = ContextLayer.L3_REFERENCE
        elif "layer 4" in cleaned.lower() or "working" in cleaned.lower():
            layer = ContextLayer.L4_WORKING

        # Extract sections if specified e.g. [sections: Header A, Header B]
        sections = None
        sec_match = re.search(r"\[sections?:\s*([^\]]+)\]", cleaned, re.IGNORECASE)
        if sec_match:
            sections = [s.strip() for s in sec_match.group(1).split(",")]
            cleaned = re.sub(r"\[sections?:\s*[^\]]+\]", "", cleaned).strip()

        # Extract path
        # Look for colon after layer indicator: e.g., "Layer 3 (reference): path/to/file"
        if ":" in cleaned:
            parts = cleaned.split(":", 1)
            path_part = parts[1].strip()
        else:
            path_part = cleaned.strip()

        # Remove trailing comments or descriptions in parens
        path_part = path_part.split(" ")[0].strip()
        if not path_part:
            return None

        return StageInput(
            layer=layer,
            path=path_part,
            description=line,
            sections=sections,
            required=True,
        )

    @classmethod
    def _parse_output_line(cls, line: str) -> Optional[StageOutput]:
        # Examples:
        # - script_draft.md -> output/
        # - script_draft.md
        # - output/deck.json
        cleaned = re.sub(r"^[-*]\s*", "", line).strip()
        if not cleaned:
            return None

        target_dir = "output"
        filename = cleaned

        if "->" in cleaned:
            parts = cleaned.split("->")
            filename = parts[0].strip()
            target_dir = parts[1].strip().rstrip("/\\")
        elif "/" in cleaned or "\\" in cleaned:
            p = Path(cleaned)
            filename = p.name
            target_dir = str(p.parent)

        fmt = "markdown"
        if filename.endswith(".json"):
            fmt = "json"
        elif filename.endswith(".py") or filename.endswith(".ts") or filename.endswith(".tsx"):
            fmt = "code"

        return StageOutput(
            filename=filename,
            target_dir=target_dir,
            description=line,
            format=fmt,
        )

    @classmethod
    def _parse_validation_line(cls, line: str) -> Optional[ValidationRule]:
        # Examples:
        # - type: word_count, min: 300, max: 1500, target: script_draft.md
        # - [STRUCTURAL] file_exists: output/script_draft.md
        # - [CONSTRAINTS] word_count >= 200 on output/script_draft.md
        # - header_exists: "Act 1", "Act 2"
        cleaned = re.sub(r"^[-*]\s*", "", line).strip()
        if not cleaned:
            return None

        rule_id = f"rule_{abs(hash(cleaned)) % 100000}"
        dimension = ValidationDimension.STRUCTURAL
        rule_type = "custom"
        params: Dict[str, Any] = {}

        if "[STRUCTURAL]" in cleaned:
            dimension = ValidationDimension.STRUCTURAL
            cleaned = cleaned.replace("[STRUCTURAL]", "").strip()
        elif "[CONSTRAINTS]" in cleaned:
            dimension = ValidationDimension.CONSTRAINTS
            cleaned = cleaned.replace("[CONSTRAINTS]", "").strip()
        elif "[SEMANTIC]" in cleaned:
            dimension = ValidationDimension.SEMANTIC
            cleaned = cleaned.replace("[SEMANTIC]", "").strip()
        elif "[CROSS_STAGE]" in cleaned:
            dimension = ValidationDimension.CROSS_STAGE
            cleaned = cleaned.replace("[CROSS_STAGE]", "").strip()
        elif "[SAFETY]" in cleaned:
            dimension = ValidationDimension.SAFETY
            cleaned = cleaned.replace("[SAFETY]", "").strip()

        # Parse key-value pairs if in format: "key: val, key2: val2"
        if ":" in cleaned:
            kv_pairs = re.findall(r"(\w+)\s*:\s*([^,]+)(?:,|$)", cleaned)
            if kv_pairs:
                for k, v in kv_pairs:
                    key = k.strip().lower()
                    val = v.strip().strip("\"'")
                    if key == "type":
                        rule_type = val
                    elif key == "dimension":
                        try:
                            dimension = ValidationDimension(val.upper())
                        except ValueError:
                            pass
                    else:
                        # Try int conversion
                        if val.isdigit():
                            params[key] = int(val)
                        else:
                            params[key] = val

        if rule_type == "custom":
            if "word_count" in cleaned:
                rule_type = "word_count"
                dimension = ValidationDimension.CONSTRAINTS
            elif "header" in cleaned:
                rule_type = "header_exists"
                dimension = ValidationDimension.STRUCTURAL
            elif "cross_stage" in cleaned or "alignment" in cleaned:
                rule_type = "cross_stage_match"
                dimension = ValidationDimension.CROSS_STAGE
            elif "forbidden" in cleaned:
                rule_type = "forbidden_phrases"
                dimension = ValidationDimension.CONSTRAINTS

        return ValidationRule(
            id=rule_id,
            dimension=dimension,
            name=f"{rule_type} check",
            description=line,
            rule_type=rule_type,
            params=params,
        )

    @classmethod
    def serialize_to_markdown(cls, contract: StageContract) -> str:
        """Serializes a StageContract back to standard ICM CONTEXT.md markdown."""
        md = [f"# {contract.title}\n"]
        if contract.description:
            md.append(f"## Description\n{contract.description}\n")

        md.append("## Inputs")
        for inp in contract.inputs:
            layer_name = "Layer 3 (reference)" if inp.layer == ContextLayer.L3_REFERENCE else "Layer 4 (working)"
            sec_str = f" [sections: {', '.join(inp.sections)}]" if inp.sections else ""
            md.append(f"- {layer_name}: {inp.path}{sec_str}")
        md.append("")

        md.append("## Process")
        md.append(contract.process_instructions)
        md.append("")

        md.append("## Outputs")
        for out in contract.outputs:
            md.append(f"- {out.filename} -> {out.target_dir}/")
        md.append("")

        if contract.validation_rules:
            md.append("## Verification")
            for r in contract.validation_rules:
                params_str = ", ".join(f"{k}: {v}" for k, v in r.params.items())
                md.append(f"- [{r.dimension.value}] type: {r.rule_type}{', ' + params_str if params_str else ''}")
            md.append("")

        if contract.breakpoints:
            md.append("## Breakpoints")
            for bp in contract.breakpoints:
                md.append(f"- {bp}")
            md.append("")

        return "\n".join(md)
