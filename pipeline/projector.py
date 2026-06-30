"""
Config-driven projector.
Reshapes the canonical profile into the caller-requested output schema
WITHOUT modifying the canonical record itself.

Supported config options (backwards-compatible with existing custom_config.json):
  fields[]:
    path        - output field name
    from        - source path in canonical profile (e.g. "emails[0]", "skills[].name")
    type        - expected output type ("string", "string[]", "number", etc.)
    normalize   - normalization to apply ("E164", "canonical")
    required    - if true and missing, triggers on_missing
  include_confidence  - bool (default: true)
  include_provenance  - bool (default: true)
  on_missing          - "null" | "omit" | "error"
"""
from __future__ import annotations
import re
from typing import Any, Optional

from pipeline.schema import CanonicalProfile
from pipeline.normalizer import normalize_phone, normalize_skill


def project_profile(
    profile: CanonicalProfile,
    config: Optional[dict] = None
) -> dict:
    """
    Apply a runtime config to reshape the canonical profile into the output dict.
    If no config is provided, return the full canonical profile as a dict.
    """
    if config is None:
        return _full_export(profile)

    on_missing = config.get("on_missing", "null")
    include_confidence = config.get("include_confidence", True)
    include_provenance = config.get("include_provenance", True)
    fields_spec = config.get("fields", [])

    profile_dict = _canonical_to_dict(profile)
    output: dict[str, Any] = {}

    for field_def in fields_spec:
        out_key = field_def.get("path")
        if not out_key:
            continue

        source_path = field_def.get("from", out_key)
        normalize = field_def.get("normalize")
        required = field_def.get("required", False)
        expected_type = field_def.get("type", "string")

        # Resolve value from canonical dict using dot/array path
        value = _resolve_path(profile_dict, source_path)

        # Apply normalization
        if value is not None:
            value = _normalize_value(value, normalize, expected_type)

        # Handle missing
        if value is None:
            if required and on_missing == "error":
                raise ValueError(f"Required field '{out_key}' is missing and on_missing=error")
            elif on_missing == "omit":
                continue
            else:
                output[out_key] = None
        else:
            output[out_key] = value

    if include_confidence:
        output["overall_confidence"] = profile.overall_confidence

    if include_provenance:
        output["provenance"] = [p.model_dump() for p in profile.provenance]

    return output


def _full_export(profile: CanonicalProfile) -> dict:
    """Export the full canonical profile with all fields."""
    return profile.model_dump()


def _canonical_to_dict(profile: CanonicalProfile) -> dict:
    """Convert the Pydantic model to a plain nested dict."""
    return profile.model_dump()


def _resolve_path(data: dict, path: str) -> Any:
    """
    Resolve a dot-notation path into a nested dict/list.
    Supports:
      "emails[0]"        → first email
      "skills[].name"    → list of skill names
      "location.city"    → nested dict access
      "full_name"        → top-level key
    """
    if not path:
        return None

    # Check for "list[].field" pattern — collect from all list items
    array_all = re.match(r"^([\w_]+)\[\]\.(.+)$", path)
    if array_all:
        list_key = array_all.group(1)
        sub_path = array_all.group(2)
        items = data.get(list_key)
        if isinstance(items, list):
            result = []
            for item in items:
                if isinstance(item, dict):
                    val = item.get(sub_path)
                    if val is not None:
                        result.append(val)
            return result if result else None
        return None

    # Check for "key[index]" pattern
    array_idx = re.match(r"^([\w_]+)\[(\d+)\]$", path)
    if array_idx:
        key = array_idx.group(1)
        idx = int(array_idx.group(2))
        items = data.get(key)
        if isinstance(items, list) and idx < len(items):
            return items[idx]
        return None

    # Dot-separated nested path
    parts = path.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
        if current is None:
            return None

    return current


def _normalize_value(value: Any, normalize: Optional[str], expected_type: str) -> Any:
    """Apply optional normalization to the resolved value."""
    if normalize == "E164":
        if isinstance(value, str):
            return normalize_phone(value) or value
    elif normalize == "canonical":
        if isinstance(value, str):
            return normalize_skill(value) or value
        elif isinstance(value, list):
            result = []
            for v in value:
                canonical = normalize_skill(str(v)) if v else None
                if canonical:
                    result.append(canonical)
            return result if result else None

    # Type coercions
    if expected_type == "string" and not isinstance(value, str):
        return str(value) if value is not None else None
    if expected_type == "string[]":
        if isinstance(value, list):
            return [str(v) for v in value]
        return [str(value)]
    if expected_type == "number":
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    return value
