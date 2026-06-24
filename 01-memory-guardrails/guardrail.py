"""
The memory guardrail — schema, validator, ground-truth cross-check, and native Strands hook.
Model-agnostic.

This module has NO model imports (no OpenAI, no Bedrock) and NO boto3. It is the single
source of truth for the guardrail logic, imported by both the local demo
(test_memory_guardrails.py) and the production AgentCore Runtime entrypoint
(memory_guardrails_agent.py). Keeping it model-free is what lets the container install
Bedrock-only dependencies without pulling in `openai`.

Two layers of defense (this is the point of the demo)
-----------------------------------------------------
1. SCHEMA validation catches STRUCTURE errors: wrong type, an option that doesn't exist
   (a cabin class nobody sells), a price outside any sane range, fields nobody defined.
2. GROUND-TRUTH cross-check catches a PLAUSIBLE-but-wrong VALUE the schema can't: a fare like
   $130 for a route whose real Duffel offers are ~$230 is a valid number in range, so the
   schema waves it through — but it's fabricated. The cross-check compares it to the real
   fare captured from the API and rejects it. This is the memory analogue of the chaos demo's
   WeatherSanityHook: a value the model has no reference to know is wrong.

Structure vs. values
---------------------
The schema's STRUCTURE (which fields exist, their types, what's required) lives in code, in
FLIGHT_SCHEMA_FIELDS — it rarely changes. The editable VALUES (which cabin classes are allowed,
the valid price range, the fare tolerance) live in a "rules" dict, DEFAULT_RULES. In production
these rules come from DynamoDB so you can change them WITHOUT redeploying the container;
`build_schema(rules)` merges rules into the structure to produce the effective schema.
"""

from datetime import datetime

from strands.hooks import BeforeToolCallEvent, HookProvider, HookRegistry


# Structure: fields, types, required-ness. The "options" / number bounds are filled in from
# the rules (DEFAULT_RULES below, or DynamoDB in production) by build_schema().
FLIGHT_SCHEMA_FIELDS = {
    "passenger_name": {"type": "text", "required": True},
    "email": {"type": "text", "required": True},
    "route": {"type": "text", "required": True},  # e.g. "JFK-CDG"
    "cabin_class": {"type": "options", "rule_key": "cabin_classes", "required": False},
    "total_price": {"type": "number", "min_key": "price_min", "max_key": "price_max", "required": False},
    "departure_date": {"type": "date", "required": False},
    "confirmation_number": {"type": "text", "required": False},
}

# Editable values. In production these are loaded from DynamoDB (see memory_guardrails_agent.py)
# and can be changed without touching code or redeploying the container.
DEFAULT_RULES = {
    "cabin_classes": ["economy", "premium_economy", "business", "first"],
    "price_min": 0,
    "price_max": 20000,
    # Fare cross-check tolerance: an extracted total_price may differ from the real captured
    # fare by at most this fraction before it's treated as fabricated. 0.35 = 35%.
    "fare_tolerance": 0.35,
}


def build_schema(rules: dict) -> dict:
    """Merge editable `rules` (allowed values, price range) into the field structure.

    Returns a concrete schema dict that validate_entry can check against. This is the seam
    that lets the same structure be governed by code-defined rules (local) or DynamoDB-defined
    rules (production), interchangeably.
    """
    schema = {}
    for field, spec in FLIGHT_SCHEMA_FIELDS.items():
        rule = {"type": spec["type"], "required": spec.get("required", False)}
        if spec["type"] == "options":
            rule["options"] = [str(o).lower() for o in rules.get(spec["rule_key"], [])]
        elif spec["type"] == "number":
            if spec.get("min_key") in rules:
                rule["min"] = rules[spec["min_key"]]
            if spec.get("max_key") in rules:
                rule["max"] = rules[spec["max_key"]]
        schema[field] = rule
    return schema


# The default code-defined schema (structure + DEFAULT_RULES). The local demo uses this;
# production overrides the rules from DynamoDB.
FLIGHT_SCHEMA = build_schema(DEFAULT_RULES)


def validate_entry(entry: dict, schema: dict) -> tuple[bool, list[str]]:
    """Check one memory entry against its schema. Pure Python — deterministic on every run.

    Returns (is_valid, reasons). Reasons explain every rejection, so the agent (and you)
    can see why a write was blocked instead of getting a silent failure. This is layer 1
    (STRUCTURE); see check_against_ground_truth for layer 2 (plausible-wrong VALUES).
    """
    errors = []
    for field_name, rules in schema.items():
        value = entry.get(field_name)
        if rules.get("required") and not value:
            errors.append(f"Missing required field: {field_name}")
            continue
        if value is None:
            continue
        if rules["type"] == "number":
            try:
                number = float(value)
            except (ValueError, TypeError):
                errors.append(f"{field_name} must be a number, got: {value}")
            else:
                if "min" in rules and number < rules["min"]:
                    errors.append(f"{field_name} must be >= {rules['min']}, got: {value}")
                if "max" in rules and number > rules["max"]:
                    errors.append(f"{field_name} must be <= {rules['max']}, got: {value}")
        elif rules["type"] == "date":
            try:
                datetime.strptime(str(value), "%Y-%m-%d")
            except ValueError:
                errors.append(f"{field_name} must be YYYY-MM-DD, got: {value}")
        elif rules["type"] == "options":
            if str(value).lower() not in rules["options"]:
                errors.append(f"{field_name} must be one of {rules['options']}, got: {value}")
    # Reject fields the model invented that the schema never defined.
    for key in entry:
        if key not in schema and key != "entity_id":
            errors.append(f"Unknown field: {key} (not in schema)")
    return len(errors) == 0, errors


def check_against_ground_truth(entry: dict, fares: dict, tolerance: float) -> tuple[bool, list[str]]:
    """Layer 2: cross-check the extracted fare against the REAL fare captured from the flight
    API. Catches a plausible-but-wrong value that passes the schema.

    `fares` maps route -> real fare (float), captured live from Duffel. If we have a real fare
    for this entry's route, the entry's total_price must be within `tolerance` of it; otherwise
    it's treated as fabricated and rejected. Pure function — deterministic given `fares`.
    """
    errors = []
    route = entry.get("route")
    price = entry.get("total_price")
    if route and price is not None and route in fares:
        try:
            price = float(price)
        except (ValueError, TypeError):
            return True, []  # the schema layer already flags a non-numeric price
        real = fares[route]
        if real > 0 and abs(price - real) / real > tolerance:
            errors.append(
                f"total_price {price} for {route} fails the fare cross-check "
                f"(real fare ~{real:.2f}, tolerance {int(tolerance * 100)}%) — looks fabricated"
            )
    return len(errors) == 0, errors


class MemoryGuardrailHook(HookProvider):
    """Reject invalid memory writes before the tool runs — both schema-invalid AND
    fare-implausible.

    Subscribes to BeforeToolCallEvent. For any tool named in `write_tool_names`, it validates
    the payload (schema) and, if `fares` is provided, also cross-checks the fare against ground
    truth. If invalid, it sets `event.cancel_tool` — Strands then skips the tool and returns the
    rejection message to the model as an error result. Register it once and it governs every
    memory-write tool, including tools you didn't write.

    `schema` may be a concrete dict OR a zero-arg callable that returns one. The callable form
    lets production fetch fresh, DynamoDB-backed rules on each validation (with its own caching)
    so guardrails change without redeploying the container. `fares` is an optional dict of
    route -> real fare for the ground-truth layer (and `tolerance` its allowed deviation).
    """

    def __init__(self, schema, write_tool_names: set[str], arg_name: str = "booking_data_json",
                 fares: dict | None = None, tolerance: float = 0.35):
        self._schema = schema  # dict or callable -> dict
        self.write_tool_names = set(write_tool_names)
        self.arg_name = arg_name  # which tool argument carries the JSON payload
        self.fares = fares or {}
        self.tolerance = tolerance
        self.rejected = 0
        self.rejection_log: list[str] = []

    def _current_schema(self) -> dict:
        return self._schema() if callable(self._schema) else self._schema

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeToolCallEvent, self._gate)

    def _gate(self, event: BeforeToolCallEvent) -> None:
        import json

        # Only gate memory-write tools; let every other tool through untouched.
        if event.tool_use["name"] not in self.write_tool_names:
            return
        payload = event.tool_use.get("input", {})
        raw = payload.get(self.arg_name, payload)  # tolerate raw-dict or wrapped-JSON inputs
        try:
            data = raw if isinstance(raw, dict) else json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            event.cancel_tool = "REJECTED: payload is not valid JSON."
            return
        valid, errors = validate_entry(data, self._current_schema())
        # Layer 2 runs only if the structure is valid (no point cross-checking a malformed row).
        if valid and self.fares:
            ok2, errors2 = check_against_ground_truth(data, self.fares, self.tolerance)
            valid, errors = ok2, errors2
        if not valid:
            self.rejected += 1
            reason = "; ".join(errors)
            self.rejection_log.append(f"{data.get('passenger_name', '?')}: {reason}")
            event.cancel_tool = (
                f"REJECTED by memory guardrail: {reason}. "
                "Do NOT invent a replacement value; only store schema-valid, real fields."
            )
