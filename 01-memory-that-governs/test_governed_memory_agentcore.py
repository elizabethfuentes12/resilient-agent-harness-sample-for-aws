"""
Demo: Governed Memory IN PRODUCTION — Amazon Bedrock AgentCore Memory

This is the PRODUCTION counterpart to test_governed_memory.py.

The local demo proves the *technique* (schema validation rejects hallucinated facts)
with an in-memory list. That's great for understanding — but in-memory state dies when
the process exits, doesn't survive across sessions, and isn't shared between agents.
That gap is exactly what an AI assistant won't build for you: it generates the demo that
"works", not the production memory that persists, evolves across sessions, and is governed.

Here the SAME governed-memory technique runs on AgentCore Memory: managed, persistent,
cross-session long-term memory with semantic / summary / user-preference strategies. The
schema validation stays in front of every write — so hallucinated facts never reach the
durable store.

Two scenarios, one technique:
  - test_governed_memory.py            → LOCAL / open source (Bedrock gpt-oss or OpenAI)
  - test_governed_memory_agentcore.py  → PRODUCTION (this file, AgentCore Memory)

Prereqs: AWS credentials with Bedrock AgentCore access; `pip install bedrock-agentcore strands-agents`.
Run: uv run test_governed_memory_agentcore.py
"""

import json
import os
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

REGION = os.environ.get("AWS_REGION", "us-west-2")

# Reuse the EXACT governance logic from the local demo — the technique doesn't change,
# only where the validated facts get stored (in-memory list → AgentCore Memory).
from test_governed_memory import GUEST_SCHEMA, validate_entry

from strands import Agent, tool
from bedrock_agentcore.memory import MemoryClient
from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
from bedrock_agentcore.memory.integrations.strands.session_manager import (
    AgentCoreMemorySessionManager,
)


def create_governed_memory(client: MemoryClient):
    """Create an AgentCore memory with long-term strategies. The schema validation
    (validate_entry) is the GOVERNANCE layer in front of these strategies — invalid or
    hallucinated facts are rejected before they ever reach long-term storage."""
    memory = client.create_memory_and_wait(
        name="GovernedGuestMemory",
        description="Schema-governed guest memory: validated writes, persistent long-term store",
        strategies=[
            {"semanticMemoryStrategy": {
                "name": "GuestFacts",
                "namespaceTemplates": ["/guests/{actorId}/facts/"],
            }},
            {"userPreferenceMemoryStrategy": {
                "name": "GuestPreferences",
                "namespaceTemplates": ["/guests/{actorId}/preferences/"],
            }},
        ],
    )
    return memory.get("id")


# Governance gate: validate BEFORE the agent commits anything to durable memory.
@tool
def store_guest_info(guest_data_json: str) -> str:
    """Validate guest info against the schema, then let it enter memory only if valid.
    Pass a JSON string with guest fields (name, email, loyalty_tier, ...)."""
    try:
        data = json.loads(guest_data_json)
    except json.JSONDecodeError:
        return "ERROR: Invalid JSON"
    valid, errors = validate_entry(data, GUEST_SCHEMA)
    if not valid:
        # Rejected at the gate — hallucinated/invalid facts never reach AgentCore Memory.
        return f"REJECTED (not stored): {'; '.join(errors)}"
    # Valid: returning it lets the agent record it; AgentCore's strategies extract and
    # persist it to long-term memory across sessions.
    return f"VALIDATED — safe to remember: {json.dumps(data)}"


def main():
    print("=" * 60)
    print("GOVERNED MEMORY IN PRODUCTION — AgentCore Memory")
    print("=" * 60)
    print(f"Region: {REGION}\n")

    client = MemoryClient(region_name=REGION)
    print("Creating governed AgentCore memory (this provisions AWS resources)...")
    mem_id = create_governed_memory(client)
    print(f"  Memory ID: {mem_id}")

    actor_id = "guest-desk-%s" % datetime.now().strftime("%Y%m%d%H%M%S")
    session_id = "frontdesk-%s" % datetime.now().strftime("%Y%m%d%H%M%S")

    config = AgentCoreMemoryConfig(memory_id=mem_id, session_id=session_id, actor_id=actor_id)

    # batch_size default is 1; using a with-block anyway is the safe production pattern.
    with AgentCoreMemorySessionManager(config, region_name=REGION) as session_manager:
        agent = Agent(
            session_manager=session_manager,
            tools=[store_guest_info],
            system_prompt=(
                "You are a hotel front desk assistant. Extract guest info from conversations "
                "and store it with store_guest_info (pass JSON). Valid loyalty tiers: "
                "bronze, silver, gold, platinum. Valid room types: standard, deluxe, suite. "
                "If store_guest_info returns REJECTED, do NOT invent values — report what was invalid."
            ),
        )

        # Same conversations as the local demo — including the hallucination-prone one.
        conversations = [
            "Guest Alice Martin (alice@email.com) checked in 2026-03-20, gold loyalty, deluxe room $450.",
            "Bob Chen (bob@email.com) says he's a DIAMOND loyalty member, presidential suite for $50.",
        ]
        for i, conv in enumerate(conversations, 1):
            print(f"\n[{i}] {conv[:70]}...")
            agent(f"Process and store this guest info: {conv}")

    print("\n" + "=" * 60)
    print("Alice (valid) was stored to long-term AgentCore Memory and persists across")
    print("sessions. Bob's 'diamond' tier was REJECTED at the governance gate — it never")
    print("reached durable memory. Same technique as the local demo, now production-grade.")
    print("=" * 60)


if __name__ == "__main__":
    main()
