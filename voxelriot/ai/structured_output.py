"""JSON-schema adaptation, extraction, and Pydantic repair utilities across providers."""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


def simplify_schema_for_provider(root_schema: dict[str, Any], strip_title: bool = True) -> dict[str, Any]:
    """Inline $defs/$ref and strip unsupported validation bounds while preserving field names."""
    defs = root_schema.get("$defs", {}) if isinstance(root_schema, dict) else {}
    strip_keys = {
        "$defs",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "minimum",
        "maximum",
        "default",
    }
    if strip_title:
        strip_keys.add("title")

    def _walk(node: object) -> object:
        if isinstance(node, dict):
            if "$ref" in node and isinstance(node["$ref"], str):
                ref_name = node["$ref"].split("/")[-1]
                if ref_name in defs:
                    return _walk(defs[ref_name])
            out: dict[str, Any] = {}
            for k, v in node.items():
                if k in strip_keys:
                    continue
                if k == "properties" and isinstance(v, dict):
                    out["properties"] = {
                        prop_name: _walk(prop_schema)
                        for prop_name, prop_schema in v.items()
                    }
                else:
                    out[k] = _walk(v)
            return out
        if isinstance(node, list):
            return [_walk(item) for item in node]
        return node

    simplified = _walk(root_schema)
    return simplified if isinstance(simplified, dict) else root_schema


def make_strict_openai_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Ensure OpenAI strict json_schema requirements (additionalProperties=false on objects)."""

    def _walk(node: object) -> object:
        if isinstance(node, dict):
            out = {k: _walk(v) for k, v in node.items()}
            if out.get("type") == "object" and "properties" in out:
                out.setdefault("additionalProperties", False)
                out["required"] = list(out["properties"].keys())
            return out
        if isinstance(node, list):
            return [_walk(i) for i in node]
        return node

    res = _walk(schema)
    return res if isinstance(res, dict) else schema


def extract_json_payload(raw_text: str) -> Any:
    """Extract JSON object or array from raw LLM text, stripping markdown code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    obj_start = cleaned.find("{")
    obj_end = cleaned.rfind("}")
    if obj_start != -1 and obj_end > obj_start:
        return json.loads(cleaned[obj_start : obj_end + 1])

    arr_start = cleaned.find("[")
    arr_end = cleaned.rfind("]")
    if arr_start != -1 and arr_end > arr_start:
        return json.loads(cleaned[arr_start : arr_end + 1])

    raise json.JSONDecodeError("No JSON object or array found in response", cleaned, 0)


def validate_structured_response(raw_text: str, schema_cls: type[T]) -> T:
    """Parse raw JSON response and validate against Pydantic schema."""
    payload = extract_json_payload(raw_text)
    return schema_cls.model_validate(payload)


def format_schema_instruction(schema_cls: type[BaseModel]) -> str:
    """Produce concise JSON-only instruction for models lacking strict json_schema support."""
    compact = simplify_schema_for_provider(schema_cls.model_json_schema(), strip_title=True)
    return (
        "Return ONLY valid JSON conforming strictly to this JSON Schema "
        "(no markdown commentary, no trailing text):\n"
        f"{json.dumps(compact, separators=(',', ':'))}"
    )


def build_repair_prompt(error: ValidationError | Exception) -> str:
    return (
        f"Your previous JSON output failed schema validation: {str(error)[:400]}. "
        "Fix the structure, retain all required keys with valid types, and return ONLY valid JSON."
    )
