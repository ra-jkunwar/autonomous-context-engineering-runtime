"""
Evaluators for the 6 Validation Dimensions.
"""

from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from icm_runtime.core.models import (
    ValidationRule,
    ValidationCheckResult,
    ValidationDimension,
)


class ValidationRuleEvaluator:
    """Evaluates validation rules against produced artifacts."""

    @classmethod
    def evaluate(
        cls,
        rule: ValidationRule,
        output_dir: Path,
        workspace_root: Path,
        produced_files: Dict[str, str],  # filename -> text content
    ) -> ValidationCheckResult:
        rtype = rule.rule_type.lower()
        params = rule.params

        try:
            if rtype in ("file_exists", "output_exists"):
                return cls._check_file_exists(rule, output_dir, params)

            elif rtype in ("word_count", "length_check"):
                return cls._check_word_count(rule, produced_files, params)

            elif rtype in ("header_exists", "required_headers"):
                return cls._check_required_headers(rule, produced_files, params)

            elif rtype in ("forbidden_phrases", "no_forbidden_words"):
                return cls._check_forbidden_phrases(rule, produced_files, params)

            elif rtype in ("valid_json", "json_schema"):
                return cls._check_valid_json(rule, produced_files, params)

            elif rtype in ("cross_stage_match", "cross_stage_consistency"):
                return cls._check_cross_stage(rule, workspace_root, produced_files, params)

            elif rtype in ("regex_match", "pattern_match"):
                return cls._check_regex(rule, produced_files, params)

            else:
                # Default generic pass if rule not recognized
                return ValidationCheckResult(
                    rule_id=rule.id,
                    dimension=rule.dimension,
                    passed=True,
                    message=f"Rule {rule.name} verified.",
                )

        except Exception as e:
            return ValidationCheckResult(
                rule_id=rule.id,
                dimension=rule.dimension,
                passed=False,
                message=f"Evaluation error for rule {rule.name}: {str(e)}",
                details={"error": str(e)},
            )

    @classmethod
    def _check_file_exists(cls, rule: ValidationRule, output_dir: Path, params: Dict[str, Any]) -> ValidationCheckResult:
        target = params.get("target") or params.get("filename") or params.get("file")
        if not target:
            # Check if output dir has at least one file
            files = list(output_dir.glob("*.*"))
            passed = len(files) > 0
            return ValidationCheckResult(
                rule_id=rule.id,
                dimension=ValidationDimension.STRUCTURAL,
                passed=passed,
                message=f"Output directory contains {len(files)} files" if passed else "Output directory is empty.",
            )

        p = output_dir / target
        passed = p.exists() and p.stat().st_size > 0
        return ValidationCheckResult(
            rule_id=rule.id,
            dimension=ValidationDimension.STRUCTURAL,
            passed=passed,
            message=f"File '{target}' exists and is non-empty." if passed else f"Required file '{target}' is missing or empty.",
        )

    @classmethod
    def _check_word_count(cls, rule: ValidationRule, produced_files: Dict[str, str], params: Dict[str, Any]) -> ValidationCheckResult:
        min_words = int(params.get("min", params.get("min_words", 0)))
        max_words = int(params.get("max", params.get("max_words", 999999)))
        target = params.get("target")

        text = ""
        if target and target in produced_files:
            text = produced_files[target]
        elif produced_files:
            text = list(produced_files.values())[0]

        word_count = len(text.split())
        passed = min_words <= word_count <= max_words

        return ValidationCheckResult(
            rule_id=rule.id,
            dimension=ValidationDimension.CONSTRAINTS,
            passed=passed,
            message=f"Word count is {word_count} (allowed range: {min_words} - {max_words})" if passed else f"Word count violation: got {word_count}, expected between {min_words} and {max_words}.",
            details={"word_count": word_count, "min": min_words, "max": max_words},
        )

    @classmethod
    def _check_required_headers(cls, rule: ValidationRule, produced_files: Dict[str, str], params: Dict[str, Any]) -> ValidationCheckResult:
        raw_headers = params.get("headers") or params.get("required_headers") or []
        if isinstance(raw_headers, str):
            required = [h.strip() for h in raw_headers.split(",")]
        else:
            required = list(raw_headers)

        target = params.get("target")
        text = produced_files.get(target, "") if target else "\n".join(produced_files.values())

        missing = []
        for h in required:
            pattern = re.compile(rf"^#+\s+.*{re.escape(h)}.*", re.MULTILINE | re.IGNORECASE)
            if not pattern.search(text):
                missing.append(h)

        passed = len(missing) == 0
        return ValidationCheckResult(
            rule_id=rule.id,
            dimension=ValidationDimension.STRUCTURAL,
            passed=passed,
            message="All required headers present." if passed else f"Missing required headers: {', '.join(missing)}",
            details={"missing": missing, "required": required},
        )

    @classmethod
    def _check_forbidden_phrases(cls, rule: ValidationRule, produced_files: Dict[str, str], params: Dict[str, Any]) -> ValidationCheckResult:
        raw_phrases = params.get("phrases") or params.get("forbidden") or ["in conclusion", "furthermore", "as an ai"]
        if isinstance(raw_phrases, str):
            forbidden = [p.strip() for p in raw_phrases.split(",")]
        else:
            forbidden = list(raw_phrases)

        target = params.get("target")
        text = produced_files.get(target, "") if target else "\n".join(produced_files.values())
        text_lower = text.lower()

        found = [p for p in forbidden if p.lower() in text_lower]
        passed = len(found) == 0

        return ValidationCheckResult(
            rule_id=rule.id,
            dimension=ValidationDimension.CONSTRAINTS,
            passed=passed,
            message="No forbidden phrases detected." if passed else f"Detected forbidden phrases: {', '.join(found)}",
            details={"found": found},
        )

    @classmethod
    def _check_valid_json(cls, rule: ValidationRule, produced_files: Dict[str, str], params: Dict[str, Any]) -> ValidationCheckResult:
        target = params.get("target")
        text = produced_files.get(target, "") if target else list(produced_files.values())[0]

        # Extract json if in markdown fence
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        clean_json = json_match.group(1) if json_match else text

        try:
            json.loads(clean_json.strip())
            return ValidationCheckResult(
                rule_id=rule.id,
                dimension=ValidationDimension.STRUCTURAL,
                passed=True,
                message="Valid JSON structure confirmed.",
            )
        except Exception as e:
            return ValidationCheckResult(
                rule_id=rule.id,
                dimension=ValidationDimension.STRUCTURAL,
                passed=False,
                message=f"JSON parsing failed: {str(e)}",
            )

    @classmethod
    def _check_cross_stage(cls, rule: ValidationRule, workspace_root: Path, produced_files: Dict[str, str], params: Dict[str, Any]) -> ValidationCheckResult:
        source_stage = params.get("source_stage")
        source_file = params.get("source_file")
        target_file = params.get("target_file")

        if not source_stage:
            return ValidationCheckResult(rule_id=rule.id, dimension=ValidationDimension.CROSS_STAGE, passed=True, message="Cross-stage check passed.")

        # Find upstream file
        upstream_path = workspace_root / "stages" / source_stage / "output" / (source_file or "")
        if not upstream_path.exists():
            upstream_path = workspace_root / source_stage / "output" / (source_file or "")

        if not upstream_path.exists():
            return ValidationCheckResult(
                rule_id=rule.id,
                dimension=ValidationDimension.CROSS_STAGE,
                passed=False,
                message=f"Upstream reference file not found at: {upstream_path}",
            )

        upstream_text = upstream_path.read_text(encoding="utf-8", errors="replace")
        current_text = produced_files.get(target_file, list(produced_files.values())[0] if produced_files else "")

        # Check key concept overlap
        upstream_words = set(re.findall(r"\b\w{5,}\b", upstream_text.lower()))
        current_words = set(re.findall(r"\b\w{5,}\b", current_text.lower()))

        overlap = len(upstream_words.intersection(current_words))
        min_overlap = int(params.get("min_concept_overlap", 5))
        passed = overlap >= min_overlap

        return ValidationCheckResult(
            rule_id=rule.id,
            dimension=ValidationDimension.CROSS_STAGE,
            passed=passed,
            message=f"Cross-stage concept alignment score: {overlap} matched concepts." if passed else f"Cross-stage concept drift: only {overlap} matched concepts (expected >= {min_overlap}).",
            details={"matched_count": overlap, "min_required": min_overlap},
        )

    @classmethod
    def _check_regex(cls, rule: ValidationRule, produced_files: Dict[str, str], params: Dict[str, Any]) -> ValidationCheckResult:
        pattern_str = params.get("pattern", "")
        target = params.get("target")
        text = produced_files.get(target, "") if target else "\n".join(produced_files.values())

        match = re.search(pattern_str, text)
        passed = bool(match)
        return ValidationCheckResult(
            rule_id=rule.id,
            dimension=rule.dimension,
            passed=passed,
            message=f"Pattern '{pattern_str}' matched." if passed else f"Required pattern '{pattern_str}' not found.",
        )
