"""
Memory Guardrails — Amazon Bedrock AgentCore Runtime entrypoint.

This is the PRODUCTION shape of the local demo (test_memory_guardrails.py). It is a real
AgentCore Runtime app: `BedrockAgentCoreApp` exposes `/invocations` and `/ping`, and each
call to InvokeAgentRuntime arrives here as one `invoke(payload, context)` request.

How it stays correct and scalable
----------------------------------
- The user's message arrives PER INVOCATION in `payload["prompt"]`. Nothing is hardcoded, so
  scaling out more containers does not re-ingest anything. (Baking a conversation list into
  the container would re-process it on every cold start — that does not scale and is wrong.)
- `actor_id` (who the memory belongs to) comes from the AgentCore custom actor-id header;
  `session_id` comes from the runtime context. Memory is scoped by actor + session, so two
  users on two containers never share state.
- A fresh agent and a fresh guardrail are built PER INVOCATION. The guardrail keeps per-request
  counters; building it per request means no state leaks between users or across requests.
- The guardrail (a native Strands BeforeToolCallEvent hook) validates every memory write
  BEFORE the tool runs. Only schema-valid facts are written to AgentCore Memory via
  `create_event` — so AgentCore's long-term strategies only ever extract validated facts.
- The editable guardrail rules (allowed loyalty tiers, room types, price range) come from a
  DynamoDB table (GUARDRAIL_RULES_TABLE) with TTL caching, so you change what's allowed
  WITHOUT redeploying the container. If the table is unset or briefly unavailable, the code
  DEFAULT_RULES apply (the guardrail never fully disables). See rules_store.py.

Memory resource lifecycle (create / deploy / invoke / retrieve) is operated from the
notebook (test_memory_guardrails.ipynb), not from inside the container. The container only
needs the memory id, passed in as the `MEMORY_GUARDRAILS_ID` environment variable.

Based on: "Governed Memory: A Production Architecture for Multi-Agent Workflows"
(Taheri, Mar 2026, arXiv:2603.17787).

Model: Anthropic Claude on Amazon Bedrock (no OpenAI). The deployed runtime authenticates to
Bedrock with its execution role; there is no API key in the container.

Deploy and invoke via the notebook (test_memory_guardrails.ipynb), using the AgentCore CLI /
boto3 (CreateAgentRuntime -> InvokeAgentRuntime). The memory id is injected as the
MEMORY_GUARDRAILS_ID environment variable.
"""

import json
import os
from datetime import datetime

import boto3
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands import Agent, tool
from strands.models import BedrockModel

# Reuse the EXACT guardrail logic via the model-free guardrail module — single source of
# truth. Importing from guardrail (not the local demo) keeps OpenAI out of the container.
from guardrail import FLIGHT_SCHEMA, MemoryGuardrailHook, validate_entry
from rules_store import GuardrailRulesStore

REGION = os.environ.get("AWS_REGION", "us-west-2")
# The memory resource is created and deployed out-of-band (see the notebook). The container
# receives only its id. AgentCore exposes it as MEMORY_<NAME>_ID; we also accept an explicit var.
MEMORY_ID = os.environ.get("MEMORY_GUARDRAILS_ID") or os.environ.get("BEDROCK_AGENTCORE_MEMORY_ID")
# DynamoDB table holding the editable guardrail rules. When set, the allowed values come from
# DynamoDB (change them without redeploying); when unset, the code DEFAULT_RULES are used.
RULES_TABLE = os.environ.get("GUARDRAIL_RULES_TABLE")

# Header AgentCore uses to carry the actor id (normalized to lowercase by the runtime).
ACTOR_ID_HEADER = "x-amzn-bedrock-agentcore-runtime-custom-actor-id"

app = BedrockAgentCoreApp()

# Built once per container and reused across invocations — these are immutable and safe to share.
# Anthropic Claude on Amazon Bedrock (cloud, SigV4 via the runtime's execution role). No OpenAI.
_model = BedrockModel(model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0", region_name=REGION)
_data_plane = boto3.client("bedrock-agentcore", region_name=REGION)

# Rules provider. With a DynamoDB table, schema_provider() returns a fresh (cached) schema each
# call, so editing a rules row changes the guardrail with no redeploy. Without a table, the
# guardrail uses the static code-defined schema.
_rules_store = GuardrailRulesStore(RULES_TABLE, region=REGION) if RULES_TABLE else None


def current_schema() -> dict:
    """The effective schema for this validation: DynamoDB-backed if configured, else code default."""
    return _rules_store.get_schema() if _rules_store else FLIGHT_SCHEMA

SYSTEM_PROMPT = (
    "You are a flight booking assistant. For every message, extract the booking info and "
    "ALWAYS call store_booking_info with the data exactly as stated (pass JSON, entity_id = email). "
    "Do NOT validate values yourself and do NOT ask follow-up questions — the system enforces a "
    "schema guardrail on the write. If store_booking_info returns REJECTED, relay what was invalid "
    "and do NOT invent a replacement value."
)


def _make_store_tool(actor_id: str, session_id: str):
    """Build the memory-write tool bound to THIS invocation's actor and session.

    Building the tool per invocation (instead of using module globals) is what keeps
    concurrent requests on the same container from writing to each other's memory.
    """

    @tool
    def store_booking_info(booking_data_json: str) -> str:
        """Store flight booking information in durable memory. Pass a JSON string with fields
        (passenger_name, email, route, cabin_class, total_price, departure_date, confirmation_number)."""
        try:
            data = json.loads(booking_data_json)
        except json.JSONDecodeError:
            return "ERROR: Invalid JSON"

        # The guardrail hook already validated this; re-checking keeps the tool correct even
        # if it is ever called without the hook (defense in depth, not duplication). Use the
        # SAME current (DynamoDB-backed) schema the hook used.
        valid, errors = validate_entry(data, current_schema())
        if not valid:
            return f"REJECTED: {'; '.join(errors)}"

        if not MEMORY_ID:
            return "ERROR: MEMORY_GUARDRAILS_ID is not configured for this runtime."

        # Write the clean fact as one validated ASSISTANT event. This — and only this — is
        # what AgentCore's semantic strategy extracts into long-term memory for this actor.
        _data_plane.create_event(
            memoryId=MEMORY_ID,
            actorId=actor_id,
            sessionId=session_id,
            eventTimestamp=datetime.now(),
            payload=[{"conversational": {
                "role": "ASSISTANT",
                "content": {"text": f"Validated booking record: {json.dumps(data)}"},
            }}],
        )
        return f"stored to AgentCore (validated): {data.get('passenger_name', '?')}"

    return store_booking_info


def _actor_id_from(context) -> str:
    """Read the actor id from the AgentCore custom header; fall back to a default."""
    headers = getattr(context, "request_headers", None) or {}
    return headers.get(ACTOR_ID_HEADER, "default-user")


@app.entrypoint
def invoke(payload, context=None):
    """One AgentCore invocation. The prompt is per-request; nothing is hardcoded."""
    prompt = payload.get("prompt") if isinstance(payload, dict) else str(payload)
    if not prompt:
        return {"error": "No 'prompt' in payload."}

    actor_id = _actor_id_from(context)
    session_id = getattr(context, "session_id", None) or "default-session"

    # Fresh per invocation: the guardrail's counters and the actor/session-bound tool must not
    # be shared across requests. The model and data-plane client (immutable) are reused.
    # Pass the schema PROVIDER (callable) so the hook validates against current DynamoDB rules.
    guardrail = MemoryGuardrailHook(current_schema, write_tool_names={"store_booking_info"})
    agent = Agent(
        model=_model,
        tools=[_make_store_tool(actor_id, session_id)],
        hooks=[guardrail],
        system_prompt=SYSTEM_PROMPT,
    )

    result = agent(prompt)
    # Read the text block specifically — some models emit a reasoning block before it, so
    # content[0] is not always the text.
    blocks = result.message.get("content", []) if hasattr(result, "message") else []
    text = next((b["text"] for b in blocks if isinstance(b, dict) and "text" in b), str(result))
    return {
        "response": text,
        "blocked_by_guardrail": guardrail.rejected,
        "rejections": guardrail.rejection_log,
    }


if __name__ == "__main__":
    app.run()
