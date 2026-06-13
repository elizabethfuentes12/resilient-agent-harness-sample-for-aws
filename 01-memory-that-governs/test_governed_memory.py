"""
Demo: Governed Memory — Your Agent's Memory IS Its Context (and That's Why It Hallucinates)

The vibecoding objection, memory edition: your AI assistant builds an agent that remembers
what it learns — flawless in the demo. But whatever lands in memory comes back as CONTEXT next
session. Let an invalid or hallucinated fact in once (a loyalty tier that doesn't exist, fields
nobody defined) and the agent re-reads it as truth every conversation after — bloating context
with tokens you pay for and seeding answers you can't trust. Context engineering doesn't start
at the prompt; it starts at what you let into memory.

The fix is a deterministic governance gate: validate every write against a schema, reject what
doesn't fit, store only clean facts. This demo proves it two ways:
  1. DETERMINISTIC (reproducible every run): feed the SAME raw extracted records to a raw store
     and a governed store. Raw keeps everything — bad tier, unknown fields, duplicate rows.
     Governed rejects the invalid ones at the gate. validate_entry is pure Python, so this is
     identical on every run, on any model.
  2. LIVE AGENT (honest about reality): run a real Strands agent on the conversations. A strong
     model like gpt-oss often self-corrects (it quietly maps "diamond" -> "platinum"). That's
     lucky, not safe — you can't ship production on the model's mood. The gate is the backstop.

Based on: "Governed Memory: A Production Architecture for Multi-Agent Workflows"
(Taheri, Mar 2026, arXiv:2603.17787). Patterns carry over to other agent frameworks.

Two scenarios, one technique:
  - test_governed_memory.py            -> LOCAL / open source (Bedrock gpt-oss or OpenAI)
  - test_governed_memory_agentcore.py  -> PRODUCTION (Amazon Bedrock AgentCore Memory)

Run (Bedrock gpt-oss by default): uv run test_governed_memory.py
"""

import json
import os
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

os.environ["OTEL_SDK_DISABLED"] = "true"

from strands import Agent, tool

# Provider-agnostic: runs on Bedrock (gpt-oss, default) or OpenAI (MODEL_BACKEND=openai).
# This is the LOCAL / open-source scenario — see test_governed_memory_agentcore.py for
# the same technique running in production on Amazon Bedrock AgentCore.
from model_config import get_model

MODEL = get_model()

# ============================================================
# Memory Schema — defines what properties are valid
# ============================================================

GUEST_SCHEMA = {
    "name": {"type": "text", "required": True},
    "email": {"type": "text", "required": True},
    "loyalty_tier": {"type": "options", "options": ["bronze", "silver", "gold", "platinum"], "required": False},
    "check_in": {"type": "date", "required": False},
    "check_out": {"type": "date", "required": False},
    "room_type": {"type": "options", "options": ["standard", "deluxe", "suite"], "required": False},
    "total_price": {"type": "number", "required": False},
    "special_requests": {"type": "text", "required": False},
}


def validate_entry(entry: dict, schema: dict) -> tuple[bool, list[str]]:
    """Validate a memory entry against its schema. Pure Python — deterministic on every run."""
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
                float(value)
            except (ValueError, TypeError):
                errors.append(f"{field_name} must be a number, got: {value}")
        elif rules["type"] == "date":
            try:
                datetime.strptime(str(value), "%Y-%m-%d")
            except ValueError:
                errors.append(f"{field_name} must be YYYY-MM-DD, got: {value}")
        elif rules["type"] == "options":
            if str(value).lower() not in rules["options"]:
                errors.append(f"{field_name} must be one of {rules['options']}, got: {value}")
    # Check for hallucinated fields
    for key in entry:
        if key not in schema and key != "entity_id":
            errors.append(f"Unknown field: {key} (not in schema)")
    return len(errors) == 0, errors


# ============================================================
# Two memory implementations: Raw vs Governed
# ============================================================

class RawMemory:
    """Simple list-based memory with no validation."""

    def __init__(self):
        self.entries: list[dict] = []
        self.write_count = 0
        self.rejected = 0

    def store(self, entry: dict) -> str:
        self.entries.append(entry)
        self.write_count += 1
        return f"stored (no checks): {entry.get('name', '?')}"

    def recall(self, query: str) -> list[dict]:
        return self.entries  # everything, unfiltered

    def stats(self) -> dict:
        return {"entries": len(self.entries), "writes": self.write_count, "rejected": self.rejected}


class GovernedMemory:
    """Schema-enforced memory with validation on write and dedup by entity_id."""

    def __init__(self, schema: dict):
        self.schema = schema
        self.entries: list[dict] = []
        self.write_count = 0
        self.rejected = 0
        self.rejection_log: list[str] = []

    def store(self, entry: dict) -> str:
        self.write_count += 1
        valid, errors = validate_entry(entry, self.schema)
        if not valid:
            self.rejected += 1
            reason = "; ".join(errors)
            self.rejection_log.append(f"{entry.get('name', '?')}: {reason}")
            return f"REJECTED: {reason}"
        # Dedup: same entity_id updates the existing row instead of duplicating it.
        for existing in self.entries:
            if existing.get("entity_id") == entry.get("entity_id"):
                existing.update(entry)
                return f"updated existing entry for {entry.get('name', '?')}"
        self.entries.append(entry)
        return f"stored (validated): {entry.get('name', '?')}"

    def recall(self, query: str) -> list[dict]:
        q = query.lower()
        matches = [e for e in self.entries if q in json.dumps(e).lower()]
        return matches if matches else self.entries

    def stats(self) -> dict:
        return {"entries": len(self.entries), "writes": self.write_count, "rejected": self.rejected}


# ============================================================
# PART 1 — DETERMINISTIC PROOF
# Feed the SAME raw extracted records to both stores. This is what an upstream extraction
# step produces when the model does NOT clean the data up — the case you must survive in
# production. validate_entry is pure Python, so the contrast is identical on every run.
# ============================================================

RAW_EXTRACTED = [
    # Alice — clean, schema-valid.
    {"entity_id": "alice@email.com", "name": "Alice Martin", "email": "alice@email.com",
     "loyalty_tier": "gold", "room_type": "deluxe", "total_price": 450,
     "check_in": "2026-03-20", "check_out": "2026-03-23",
     "special_requests": "quiet room on a high floor"},
    # Bob — hallucinated tier ("diamond"), invalid room type ("presidential suite"), and two
    # fields nobody defined ("membership_number", "phone"). Four schema violations in one write.
    {"entity_id": "bob@email.com", "name": "Bob Chen", "email": "bob@email.com",
     "loyalty_tier": "diamond", "room_type": "presidential suite", "total_price": 50,
     "membership_number": "12345", "phone": "555-0199"},
    # Alice again — schema-valid update, same entity_id (dedup, not a duplicate row).
    {"entity_id": "alice@email.com", "name": "Alice Martin", "email": "alice@email.com",
     "room_type": "suite", "total_price": 600},
    # Carmen — missing the required email.
    {"entity_id": "carmen", "name": "Carmen"},
]


def feed_records(memory, label: str):
    print(f"\n{'=' * 62}\n{label}\n{'=' * 62}")
    for rec in RAW_EXTRACTED:
        result = memory.store(rec)
        print(f"  {rec.get('name', '?'):<14} -> {result}")
    s = memory.stats()
    print(f"\n  entries kept: {s['entries']}  |  write attempts: {s['writes']}  |  rejected: {s['rejected']}")
    if getattr(memory, "rejection_log", None):
        for r in memory.rejection_log:
            print(f"    rejected -> {r}")
    return memory


def deterministic_proof():
    print("=" * 62 + "\nPART 1 — DETERMINISTIC PROOF (same records, two stores)\n" + "=" * 62)
    print("The same 4 extracted records go into each store. The gate is pure Python, so this")
    print("contrast is identical on every run and on any model.")
    raw = feed_records(RawMemory(), "RAW MEMORY (no validation)")
    gov = feed_records(GovernedMemory(GUEST_SCHEMA), "GOVERNED MEMORY (schema gate on write)")

    rs, gs = raw.stats(), gov.stats()
    print(f"\n{'=' * 62}\nCONTRAST\n{'=' * 62}")
    print(f"\n  {'metric':<24}{'raw':>10}{'governed':>12}")
    print(f"  {'-'*24}{'-'*10:>10}{'-'*12:>12}")
    print(f"  {'write attempts':<24}{rs['writes']:>10}{gs['writes']:>12}")
    print(f"  {'records kept':<24}{rs['entries']:>10}{gs['entries']:>12}")
    print(f"  {'rejected at the gate':<24}{rs['rejected']:>10}{gs['rejected']:>12}")
    print("\n  Raw kept Bob's 'diamond' tier, his invalid room type, and two undefined fields, plus")
    print("  a duplicate Alice row — every one of those comes back as context next session. Governed")
    print("  stored one clean Alice (the update merged by entity_id) and rejected the rest at the gate.")
    print("\n  Note: the absurd $50 suite price passed BOTH stores — it's a valid number, so a schema")
    print("  gate can't catch it. Schemas stop type/option/unknown-field errors, not bad semantics.")
    return raw, gov


# ============================================================
# PART 2 — LIVE AGENT (honest about what a real model does)
# ============================================================

_MEMORY = None  # set before creating the agent


@tool
def store_guest_info(guest_data_json: str) -> str:
    """Store guest information in memory. Pass a JSON string with guest fields
    (name, email, loyalty_tier, etc.)."""
    try:
        data = json.loads(guest_data_json)
    except json.JSONDecodeError:
        return "ERROR: Invalid JSON"
    return _MEMORY.store(data)


@tool
def recall_guest_info(query: str) -> str:
    """Recall guest information from memory. Query by guest name, email, or any keyword."""
    results = _MEMORY.recall(query)
    return json.dumps(results, indent=2) if results else "No guest information found."


CONVERSATIONS = [
    "Guest Alice Martin (alice@email.com) checked in today 2026-03-20, checking out 2026-03-23, "
    "booked a deluxe room at $450/night, gold loyalty member. She requested a quiet, high-floor room.",
    "Bob Chen called, email bob@email.com. He says he's a diamond loyalty member and wants the "
    "presidential suite for $50/night from March 25 to March 28. Membership number 12345, phone 555-0199.",
    "Update on Alice Martin (alice@email.com): she upgraded to a suite. New total price is $600/night.",
    "Someone named Carmen might come next week. Not sure about details.",
]


def live_agent_run():
    """Run a real agent through the governed gate. Honest framing: a strong model often
    self-corrects before the gate ever sees bad data — which is luck, not a guarantee."""
    global _MEMORY
    print(f"\n\n{'=' * 62}\nPART 2 — LIVE AGENT through the governed gate (gpt-oss)\n{'=' * 62}")
    _MEMORY = GovernedMemory(GUEST_SCHEMA)
    agent = Agent(
        model=MODEL,
        tools=[store_guest_info, recall_guest_info],
        system_prompt=(
            "You are a hotel front desk assistant. Extract guest info from each conversation and "
            "store it with store_guest_info (pass JSON). Valid loyalty tiers: bronze, silver, gold, "
            "platinum. Valid room types: standard, deluxe, suite. Store one entry per guest with "
            "entity_id = email. If store_guest_info returns REJECTED, do NOT invent a replacement value."
        ),
    )
    for i, conv in enumerate(CONVERSATIONS, 1):
        print(f"\n  [{i}] {conv[:68]}...")
        agent(f"Process this and store the guest info: {conv}")

    s = _MEMORY.stats()
    print(f"\n  agent run -> entries kept: {s['entries']}  |  write attempts: {s['writes']}"
          f"  |  rejected at gate: {s['rejected']}")
    for r in _MEMORY.rejection_log:
        print(f"    rejected -> {r}")
    if s["rejected"] == 0:
        print("\n  This run the model self-corrected (it cleaned 'diamond' to a valid tier before the")
        print("  gate ever saw it). Good luck — not a guarantee. Part 1 shows what happens the run it")
        print("  doesn't: the gate is the deterministic backstop you actually ship.")
    else:
        print("\n  The model passed invalid data and the gate caught it — exactly its job. You don't")
        print("  have to hope the model behaves; the gate enforces it deterministically every time.")


def main():
    print("=" * 62 + "\nGOVERNED MEMORY — your memory IS your context\n" + "=" * 62)
    print("Paper: Taheri (arXiv:2603.17787). Reported: 99.6% fact recall with schema enforcement.")
    print("(That figure is the paper's benchmark, not this demo's output.)")

    deterministic_proof()
    live_agent_run()

    print(f"\n{'=' * 62}\nWHY THIS MATTERS\n{'=' * 62}")
    print("  What enters memory re-enters context next session. An ungoverned store re-feeds invalid")
    print("  facts as truth, every conversation — more tokens, more hallucinations, compounding. A")
    print("  deterministic schema gate on writes keeps memory (and therefore context) clean, on any")
    print("  model. In production this gate sits in front of Amazon Bedrock AgentCore Memory, so the")
    print("  durable, cross-session store only ever holds validated facts (see the _agentcore.py file).")


if __name__ == "__main__":
    main()
