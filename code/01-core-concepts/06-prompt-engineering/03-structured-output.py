"""
structured-output.py — Structured Output Control via JSON Schema

Demonstrates: 1) JSON schema specification, 2) output parsing/validation,
3) error recovery on malformed output, 4) simulated LLM calls, 5) runnable.
"""
from __future__ import annotations
import json, re, traceback
from dataclasses import dataclass, field
from typing import Any
from enum import Enum

# ═══════════════════════════════════════════════════════════════════════════════
# 1.  JSON SCHEMA SPECIFICATION
# ═══════════════════════════════════════════════════════════════════════════════

def make_schema(title, desc, properties, required=None):
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": title, "description": desc, "type": "object",
        "properties": {k: {**v} for k, v in properties.items()},
        "required": required or list(properties.keys()),
        "additionalProperties": False,
    }

PERSON_SCHEMA = make_schema("Person", "A person entity from text.", {
    "name": {"type": "string", "description": "Full name."},
    "age": {"type": "integer", "description": "Age in years.", "minimum": 0, "maximum": 150},
    "occupation": {"type": "string", "description": "Job title."},
    "active": {"type": "boolean", "description": "Active in this role."},
}, required=["name", "occupation"])

ACTION_ITEMS_SCHEMA = make_schema("ActionItems", "Action items from meeting notes.", {
    "items": {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "owner": {"type": "string"},
                "task": {"type": "string"},
                "deadline": {"type": "string", "format": "date"},
                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
            },
            "required": ["owner", "task"],
            "additionalProperties": False,
        },
        "minItems": 1,
    }
})

SCHEMAS = {"person": PERSON_SCHEMA, "action_items": ACTION_ITEMS_SCHEMA}


# ═══════════════════════════════════════════════════════════════════════════════
# 2.  SIMULATED LLM CALLS
# ═══════════════════════════════════════════════════════════════════════════════

class Quality(Enum):
    PERFECT, EXTRA, MISSING, MALFORMED, TRUNCATED, WRONG_TYPE, NOT_JSON = range(7)

def _fake_response(schema_name, quality):
    if schema_name == "person":
        base = {"name": "Alice Zhang", "age": 34, "occupation": "Software Engineer", "active": True}
        return {
            Quality.PERFECT: json.dumps(base, indent=2),
            Quality.EXTRA: json.dumps({**base, "favorite_color": "blue"}, indent=2),
            Quality.MISSING: json.dumps({k: v for k, v in base.items() if k != "occupation"}),
            Quality.MALFORMED: '{"name": "Alice Zhang", "age": 34, "occupation": "Software Engineer",}',
            Quality.TRUNCATED: '{"name": "Alice Zhang", "age": 34, "occupation":',
            Quality.WRONG_TYPE: json.dumps({**base, "age": "thirty-four"}),
            Quality.NOT_JSON: "I think the person is Alice, a 34-year-old engineer.",
        }[quality]
    # action_items
    base = {"items": [{"owner": "Bob", "task": "Review PR #42", "deadline": "2026-07-15", "priority": "high"}]}
    return {
        Quality.PERFECT: json.dumps(base, indent=2),
        Quality.EXTRA: json.dumps({**base, "meeting_date": "2026-07-08"}),
        Quality.MISSING: json.dumps({"items": [{"owner": "Bob", "deadline": "2026-07-15", "priority": "high"}]}),
        Quality.MALFORMED: '{"items": [{"owner": "Bob", "task": "Review PR #42",]}]}',
        Quality.TRUNCATED: '{"items": [{"owner": "Bob", "task": "Review PR #42", "deadline": "2026-07-15',
        Quality.WRONG_TYPE: json.dumps({**base, "items": "not-an-array"}),
        Quality.NOT_JSON: "Bob reviews PR #42 by July 15. Carol updates docs.",
    }[quality]

def simulate_llm(prompt, schema_name, quality=Quality.PERFECT):
    return _fake_response(schema_name, quality)


# ═══════════════════════════════════════════════════════════════════════════════
# 3.  OUTPUT PARSING AND VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Result:
    success: bool = False
    data: dict | None = None
    errors: list = field(default_factory=list)
    raw: str = ""

def _validate(inst, schema, path="$"):
    """Lightweight schema validator (no external lib)."""
    errs = []
    type_map = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}
    expected = schema.get("type")
    if expected:
        t = type_map.get(expected)
        if t and not isinstance(inst, t) or (expected == "integer" and isinstance(inst, bool)):
            errs.append(f"{path}: expected {expected}, got {type(inst).__name__}")
            return errs
    if expected == "object":
        props, required = schema.get("properties", {}), schema.get("required", [])
        additional = schema.get("additionalProperties", True)
        for r in required:
            if r not in inst:
                errs.append(f"{path}: missing required '{r}'")
        for k, v in inst.items():
            p = f"{path}.{k}"
            if k not in props:
                if not additional:
                    errs.append(f"{p}: unexpected (additionalProperties=False)")
                continue
            ps = props[k]
            pt = ps.get("type")
            if pt and not isinstance(v, type_map.get(pt, object)):
                errs.append(f"{p}: expected {pt}, got {type(v).__name__}")
                continue
            if "enum" in ps and v not in ps["enum"]:
                errs.append(f"{p}: {v!r} not in {ps['enum']}")
            if isinstance(v, (int, float)):
                if "minimum" in ps and v < ps["minimum"]:
                    errs.append(f"{p}: {v} < min {ps['minimum']}")
                if "maximum" in ps and v > ps["maximum"]:
                    errs.append(f"{p}: {v} > max {ps['maximum']}")
            if isinstance(v, dict) and pt == "object":
                errs.extend(_validate(v, ps, p))
        if "items" in schema and isinstance(inst, list):
            items_schema = schema["items"]
            if len(inst) < schema.get("minItems", 0):
                errs.append(f"{path}: min {schema['minItems']} items, got {len(inst)}")
            for i, item in enumerate(inst):
                if isinstance(item, dict) and items_schema.get("type") == "object":
                    errs.extend(_validate(item, items_schema, f"{path}[{i}]"))
    return errs

def parse_and_validate(raw, schema_name):
    r = Result(raw=raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        r.errors.append(f"JSON error: {e.msg} (line {e.lineno})")
        return r
    if not isinstance(data, dict):
        r.errors.append(f"Expected object, got {type(data).__name__}")
        return r
    sd = SCHEMAS.get(schema_name)
    if not sd:
        r.errors.append(f"Unknown schema: {schema_name}")
        return r
    errs = _validate(data, sd)
    if errs:
        r.errors.extend(errs)
        r.data = data
        return r
    r.success, r.data = True, data
    return r


# ═══════════════════════════════════════════════════════════════════════════════
# 4.  ERROR RECOVERY
# ═══════════════════════════════════════════════════════════════════════════════

def _try_parse(text):
    try: json.loads(text); return text
    except json.JSONDecodeError: return None

def recover_malformed(raw):
    """Remove trailing commas, extract first balanced block, strip trailing junk."""
    c = re.sub(r",\s*([}\]])", r"\1", raw.strip())
    if _try_parse(c): return c
    for opener, closer in [("{", "}"), ("[", "]")]:
        s = c.find(opener)
        if s < 0: continue
        d = 0
        for i in range(s, len(c)):
            if c[i] == opener: d += 1
            elif c[i] == closer:
                d -= 1
                if d == 0:
                    r = _try_parse(c[s:i+1])
                    if r: return r
                    break
    for _ in range(5):
        for ch in ["}", "]", ",", ":"]:
            if c.endswith(ch):
                t = c[:-1].rstrip()
                r = _try_parse(t)
                if r: return r
                c = t
                break
    return None

def recover_truncated(raw):
    """Close unclosed strings and brackets using a stack."""
    t = raw.strip()
    t = re.sub(r'[,":]\s*$', '', t)
    # Close unclosed string
    if t.count('"') % 2:
        t += '"'
    stack = []
    i = 0
    while i < len(t):
        ch = t[i]
        if ch in '({[':
            stack.append(ch)
        elif ch == ')' and stack and stack[-1] == '(':
            stack.pop()
        elif ch == '}' and stack and stack[-1] == '{':
            stack.pop()
        elif ch == ']' and stack and stack[-1] == '[':
            stack.pop()
        elif ch in '"\'':
            i += 1
            while i < len(t):
                if t[i] == '\\': i += 2; continue
                if t[i] == ch: break
                i += 1
        i += 1
    closing = ''.join(')' if o == '(' else ']' if o == '[' else '}' for o in reversed(stack))
    if closing:
        r = _try_parse(t + closing)
        if r: return r
    for n in range(len(closing)-1, 0, -1):
        r = _try_parse(t + closing[:n])
        if r: return r
    return None

def recover_prose(raw, schema_name):
    """Extract structured info from plain text with regex."""
    if schema_name == "person":
        m = re.search(r"(\w[\w\s]+?)\s+is\s+a(?:n)?\s+(\d+)-year-old\s+(\w[\w\s&]+)", raw)
        if m:
            return json.dumps({"name": m.group(1).strip(), "age": int(m.group(2)),
                               "occupation": m.group(3).strip(), "active": True})
    elif schema_name == "action_items":
        items = []
        for pat in [r"(\w+)\s+(?:reviews?|updates?|fix(?:es)?)\s+(.+?)(?:\.|$)",
                     r"(\w+)[:：]\s*(.+?)(?:\.|$)"]:
            for m in re.finditer(pat, raw):
                items.append({"owner": m.group(1).strip(), "task": m.group(2).strip(), "priority": "medium"})
            if items: break
        if items: return json.dumps({"items": items})
    return None

def recover(raw, schema_name):
    """Full recovery pipeline: malformed -> truncated -> prose extraction."""
    for fn in [recover_malformed, recover_truncated]:
        r = fn(raw)
        if r:
            result = parse_and_validate(r, schema_name)
            if result.success: return result
    r = recover_prose(raw, schema_name)
    if r:
        result = parse_and_validate(r, schema_name)
        if result.success: return result
    return Result(success=False, errors=["All recovery strategies failed"], raw=raw)


# ═══════════════════════════════════════════════════════════════════════════════
# 5.  ORCHESTRATOR & DEMO
# ═══════════════════════════════════════════════════════════════════════════════

def structured_call(prompt, schema_name, quality=Quality.PERFECT):
    """End-to-end: simulate LLM, parse, validate, recover if needed."""
    raw = simulate_llm(prompt, schema_name, quality)
    result = parse_and_validate(raw, schema_name)
    if result.success: return result
    return recover(raw, schema_name)

def demo():
    print("=" * 62)
    print("  structured-output.py -- Structured Output Control")
    print("=" * 62)

    # Schemas
    print("\n--- 1. JSON Schemas ---")
    for name, sd in SCHEMAS.items():
        print(f"\n  {sd['title']}: {sd['description']}")
        for pn, pi in sd.get("properties", {}).items():
            req = "required" if pn in sd.get("required", []) else "optional"
            print(f"    {pn} ({pi.get('type','any')}, {req})")

    # Parse & validate all qualities
    print("\n--- 2. Parse & Validate (person) ---")
    for q in Quality:
        raw = simulate_llm("extract person", "person", q)
        r = parse_and_validate(raw, "person")
        status = "OK" if r.success else "FAIL"
        print(f"  {q.name:12s} -> {status}")
        for e in r.errors: print(f"    {e}")

    # Recovery demo
    print("\n--- 3. Error Recovery ---")
    for q in [Quality.MALFORMED, Quality.TRUNCATED, Quality.NOT_JSON]:
        raw = simulate_llm("extract items", "action_items", q)
        r = recover(raw, "action_items")
        status = "OK" if r.success else "FAIL"
        print(f"  {q.name:12s} -> {status}")
        if r.success and r.data:
            print(f"    Data: {json.dumps(r.data, ensure_ascii=False)}")
        elif r.errors:
            for e in r.errors: print(f"    {e}")

    # Full pipeline
    print("\n--- 4. Full Pipeline (structured_call) ---")
    for q in Quality:
        r = structured_call("extract person", "person", q)
        status = "OK" if r.success else "FAIL"
        print(f"  {q.name:12s} -> {status}")
        if r.success and r.data:
            print(f"    Data: {json.dumps(r.data, ensure_ascii=False)}")
        elif r.errors:
            for e in r.errors[:2]: print(f"    {e}")

    print("\n" + "=" * 62)
    print("  Done.")
    print("=" * 62)

if __name__ == "__main__":
    demo()
