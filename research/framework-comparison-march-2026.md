# AI Agent Framework Comparison -- March 2026

This research compares eight major AI agent frameworks against ten specific capabilities needed for self-evolution demos.

---

## Framework Overview

| Framework | GitHub Stars | Latest Version | Last Active | Primary Backer |
|-----------|-------------|----------------|-------------|----------------|
| **Strands Agents** | 5.4k | Active dev (PyPI: strands-agents) | Mar 2026 | AWS |
| **LangGraph** | 27.3k | langgraph-cli 0.4.19 | Mar 2026 | LangChain |
| **AutoGen** | 56.1k | autogen-agentchat (stable) | Mar 2026 | Microsoft |
| **CrewAI** | 47k | Active dev | Mar 2026 | CrewAI Inc. |
| **OpenAI Agents SDK** | 20.2k | v0.13.0 | Mar 2026 | OpenAI |
| **Smolagents** | 26.2k | v1.24.0 | Mar 2026 | HuggingFace |
| **PydanticAI** | 15.7k | v1.70.0 | Mar 2026 | Pydantic |
| **AgentScope** | 18.8k | Active dev | Mar 2026 | ModelScope/Alibaba |

---

## Capability Comparison Matrix

| Capability | Strands | LangGraph | AutoGen | CrewAI | OpenAI SDK | Smolagents | PydanticAI | AgentScope |
|------------|---------|-----------|---------|--------|------------|------------|------------|------------|
| 1. Multi-agent orchestration | **YES** | **YES** | **YES** | **YES** | **YES** | **PARTIAL** | **PARTIAL** | **YES** |
| 2. Persistent memory | **YES** | **YES** | **PARTIAL** | **YES** | **YES** | **NO** | **YES** | **YES** |
| 3. Agent-to-agent comms | **YES** | **PARTIAL** | **YES** | **PARTIAL** | **YES** | **PARTIAL** | **PARTIAL** | **YES** |
| 4. Hooks/callbacks | **YES** | **PARTIAL** | **PARTIAL** | **NO** | **YES** | **PARTIAL** | **NO** | **PARTIAL** |
| 5. Self-modification | **PARTIAL** | **PARTIAL** | **NO** | **NO** | **NO** | **PARTIAL** | **NO** | **NO** |
| 6. Tool use (@tool) | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** | **YES** |
| 7. Shared state | **YES** | **YES** | **YES** | **YES** | **PARTIAL** | **NO** | **PARTIAL** | **YES** |
| 8. Schema validation | **PARTIAL** | **YES** | **PARTIAL** | **PARTIAL** | **PARTIAL** | **NO** | **YES** | **NO** |
| 9. AWS Bedrock support | **YES** | **YES** | **NO** | **PARTIAL** | **NO** | **YES** | **YES** | **NO** |
| 10. MCP support | **YES** | **NO** | **YES** | **NO** | **YES** | **YES** | **YES** | **YES** |

### Scoring Summary (YES=2, PARTIAL=1, NO=0)

| Framework | Score (/20) | Best For |
|-----------|-------------|----------|
| **Strands Agents** | **17** | AWS-native, self-evolution demos |
| **LangGraph** | **14** | Complex stateful workflows |
| **AutoGen** | **13** | Multi-agent team patterns |
| **AgentScope** | **13** | Research, distributed agents |
| **OpenAI Agents SDK** | **13** | Production handoffs, lifecycle hooks |
| **CrewAI** | **11** | Role-based agent teams |
| **Smolagents** | **9** | Lightweight code agents |
| **PydanticAI** | **12** | Type-safe, structured outputs |

---

## Detailed Assessment by Framework

### 1. Strands Agents (AWS)

**Architecture:** Model-driven agent framework with modular plugin system.

**Strengths for self-evolution demos:**
- **Multi-agent:** Dedicated `multiagent/` module with `graph.py` (graph orchestration), `swarm.py` (swarm patterns), and `a2a/` (agent-to-agent protocol). This is one of the most complete multi-agent implementations.
- **Persistent memory:** Session management with file-based, S3-based, and repository-based storage backends (`session/` module). True cross-session persistence.
- **Hooks system:** `HookRegistry` with `BeforeInvocationEvent`, `AfterInvocationEvent`, `MessageAddedEvent`, `AgentInitializedEvent`. Hooks can modify messages before processing, enabling runtime behavior changes.
- **Self-modification:** Hook system allows modifying conversation context dynamically via `BeforeInvocationEvent`. Tools can be hot-reloaded from directories at runtime.
- **MCP:** Native Model Context Protocol support.
- **Bedrock:** First-class AWS Bedrock integration (Amazon Nova models highlighted).
- **Tool system:** Python decorator-based tool creation with auto-reloading.

**Weaknesses:** Smaller community (5.4k stars). Documentation still maturing. Schema validation not deeply integrated (relies on types module).

**Unique for self-evolution:** Tool hot-reloading from directories + hook-based message modification + swarm patterns make this the strongest candidate for demos where agents modify their own behavior at runtime.

---

### 2. LangGraph (LangChain)

**Architecture:** Graph-based state machine for building agent workflows with durable execution.

**Strengths:**
- **Multi-agent:** Supports multi-agent orchestration through graph composition. "Deep Agents" feature for subagent planning.
- **Persistent memory:** Both short-term working memory and long-term persistent storage across sessions. Durable execution with automatic resume from failures.
- **Shared state:** TypedDict or Pydantic-based state that flows through the graph. Strong schema validation on state via type annotations.
- **Human-in-the-loop:** First-class support for inspecting and modifying agent state mid-execution.
- **Bedrock:** Supported via LangChain's model integrations (ChatBedrock).

**Weaknesses:** No native MCP support found. Hooks/callbacks are available through LangChain callbacks but not deeply integrated into LangGraph's own API. Self-modification is limited to dynamic state changes within a predefined graph structure. Agent-to-agent communication is implicit through shared state rather than direct message passing.

**Unique:** The state graph model with checkpointing is excellent for reproducible, debuggable workflows. LangSmith integration provides strong observability.

---

### 3. AutoGen (Microsoft)

**Architecture:** Layered framework (Core API, AgentChat API, Extensions) for multi-agent systems.

**Strengths:**
- **Multi-agent:** Strongest orchestration variety: `RoundRobinGroupChat`, `SelectorGroupChat`, `Swarm`, `MagenticOneGroupChat`, plus full graph-based orchestration via `DiGraph`, `DiGraphBuilder`, `GraphFlow`.
- **Agent-to-agent comms:** Agents communicate through group chat mechanisms with flexible routing.
- **MCP:** Dedicated MCP tool integration in extensions.
- **Tool use:** Function-based tools with AgentTool for wrapping agents as tools.
- **Shared state:** Team-level shared context through group chat mechanisms.

**Weaknesses:** No AWS Bedrock integration (supports Anthropic, OpenAI, Azure, Ollama, Llama.cpp). Memory module exists in extensions but persistent cross-session storage details unclear. Hook/callback system not prominently documented. No self-modification capabilities. Schema validation is partial.

**Unique:** The layered architecture (Core/AgentChat/Extensions) provides flexibility. AutoGen Studio offers no-code GUI. Cross-language support (.NET + Python).

---

### 4. CrewAI

**Architecture:** Role-based agent framework with Crews (autonomous teams) and Flows (event-driven workflows).

**Strengths:**
- **Multi-agent:** Strong crew-based orchestration. Agents have roles, goals, and backstories. Sequential and hierarchical process execution.
- **Persistent memory:** Supports short-term, long-term, entity, and user memory types. Long-term memory persists across sessions.
- **Shared state:** Flows use Pydantic BaseModel for structured state management with type safety.
- **Tool use:** `@tool` decorator pattern for custom tools. Large library of pre-built tools.
- **Community:** 100k+ certified developers, 47k GitHub stars.

**Weaknesses:** No MCP support found. No hooks/callbacks system documented. No self-modification capabilities. AWS Bedrock support is indirect (via LiteLLM or custom LLM wrappers). Agent-to-agent communication is implicit through task delegation rather than direct messaging.

**Unique:** The Flows system with `@listen`, `@start`, `or_`, `and_` operators is excellent for event-driven workflows. Strong role-based agent design pattern.

---

### 5. OpenAI Agents SDK

**Architecture:** Lightweight SDK focused on agent handoffs, tools, and guardrails.

**Strengths:**
- **Multi-agent:** Agent handoffs for delegation. Agents-as-tools pattern for hierarchical orchestration.
- **Hooks/callbacks:** Most comprehensive lifecycle hooks of any framework: `RunHooksBase` and `AgentHooksBase` with `on_llm_start/end`, `on_agent_start/end`, `on_tool_start/end`, `on_handoff`. Both run-level and agent-level hooks.
- **Persistent memory:** SQLiteSession for cross-session persistence. OpenAI-managed conversation sessions.
- **MCP:** Native MCP support as a tool type.
- **Agent-to-agent comms:** Handoff mechanism with `on_handoff` lifecycle events.
- **Guardrails:** Built-in safety guardrails system.

**Weaknesses:** No AWS Bedrock support (OpenAI-centric). Self-modification not supported. Shared state is limited to run context. Schema validation through Pydantic for structured output but not for state management.

**Unique:** The guardrails system and voice agent support (gpt-realtime-1.5) are distinctive. Strongest hooks/lifecycle system among all frameworks.

---

### 6. Smolagents (HuggingFace)

**Architecture:** Minimalist code-first agent framework (~1000 lines core logic).

**Strengths:**
- **Code agents:** Agents write Python code as actions (not JSON), enabling natural composability.
- **MCP:** Native MCP server tool integration via `mcp_client.py`.
- **Bedrock:** AmazonBedrockModel integration confirmed.
- **Tool use:** Function-based tools with validation (`tool_validation.py`).
- **Security:** Multiple sandboxed execution options (E2B, Docker, Modal, WebAssembly).
- **Hub integration:** Share/pull agents and tools from HuggingFace Hub.

**Weaknesses:** No persistent memory system (`memory.py` exists but is for within-session context). Multi-agent is limited to hierarchical agent nesting (ManagedAgent pattern). No hooks/callbacks beyond monitoring. No shared state mechanism. No schema validation. Agent-to-agent communication is basic (parent-child only).

**Unique:** The code-first approach where agents write actual Python code is powerful for self-modification scenarios -- an agent could theoretically write new tool code and execute it. Simplest framework to understand and modify.

---

### 7. PydanticAI

**Architecture:** Type-safe agent framework built on Pydantic validation.

**Strengths:**
- **Schema validation:** Strongest schema validation of any framework. Automatic retry on validation failures. Pydantic models for structured output.
- **Bedrock:** Native AWS Bedrock model support (`bedrock.py`).
- **MCP:** Full MCP integration with message format bridging.
- **Durable agents:** Agents that preserve progress across failures and restarts (`durable_exec/` module).
- **Tool use:** Decorator-based tools with docstring schema generation and dependency injection via RunContext.
- **Type safety:** IDE-friendly with full type checking support.
- **A2A:** Agent-to-Agent protocol support mentioned.

**Weaknesses:** Multi-agent orchestration is limited (no built-in team/crew patterns). No hooks/callbacks system. No self-modification. Shared state is through RunContext (limited). Persistent memory through durable execution rather than a dedicated memory store.

**Unique:** The type-safety focus and Pydantic validation make it excellent for production systems. Durable execution is distinctive. Best for scenarios requiring strict data contracts.

---

### 8. AgentScope (ModelScope/Alibaba)

**Architecture:** Production-ready framework with comprehensive abstractions for multi-agent systems.

**Strengths:**
- **Multi-agent:** MsgHub for flexible message routing with dynamic participant control. Sequential and concurrent pipelines.
- **Persistent memory:** Comprehensive memory: in-memory, long-term (ReMe integration), memory compression, SQLite sessions.
- **Agent-to-agent comms:** Dedicated `a2a/` module for Agent-to-Agent protocol. MsgHub for group communication.
- **MCP:** Full MCP integration module.
- **Shared state:** Session-based shared state with message routing.
- **Tool use:** Toolkit class for tool registration.
- **Hooks:** `hooks/` module exists (studio hooks confirmed).
- **Planning:** Dedicated `plan/` module for agent planning and orchestration.

**Weaknesses:** No AWS Bedrock support (Anthropic, OpenAI, Gemini, DashScope, Ollama, Trinity only). Schema validation not prominent. Hooks system appears limited to studio integration. Self-modification not supported. Smaller Western community (primarily Chinese documentation).

**Unique:** Agentic reinforcement learning integration (Trinity-RFT). RAG module built-in. Text-to-speech and real-time communication built-in. Most feature-complete framework overall.

---

## Capability Deep Dive

### 1. Multi-Agent Orchestration

**Tier 1 (Full Swarm/Graph patterns):**
- **AutoGen** -- Most orchestration variety (RoundRobin, Selector, Swarm, MagenticOne, GraphFlow)
- **Strands** -- Graph + Swarm + A2A in dedicated multiagent module
- **AgentScope** -- MsgHub + pipelines + planning module

**Tier 2 (Good multi-agent):**
- **LangGraph** -- Graph composition, Deep Agents with subagents
- **CrewAI** -- Crew-based with sequential/hierarchical processes
- **OpenAI SDK** -- Handoffs and agents-as-tools

**Tier 3 (Basic):**
- **PydanticAI** -- A2A protocol but no built-in team patterns
- **Smolagents** -- Hierarchical nesting only (ManagedAgent)

### 2. Persistent Memory

**Tier 1 (Production-ready cross-session):**
- **Strands** -- File, S3, Git-repo backends
- **LangGraph** -- Durable execution with short+long-term memory
- **CrewAI** -- Short-term, long-term, entity, user memory types
- **AgentScope** -- In-memory, long-term (ReMe), SQLite, compression

**Tier 2 (Functional):**
- **OpenAI SDK** -- SQLiteSession for persistence
- **PydanticAI** -- Durable execution module preserves state

**Tier 3 (Limited/None):**
- **AutoGen** -- Memory extension exists but limited documentation
- **Smolagents** -- Session-only memory, no cross-session persistence

### 3. Hooks/Callbacks

**Tier 1 (Comprehensive lifecycle hooks):**
- **OpenAI SDK** -- on_llm_start/end, on_agent_start/end, on_tool_start/end, on_handoff (both run-level and agent-level)
- **Strands** -- BeforeInvocationEvent, AfterInvocationEvent, MessageAddedEvent, AgentInitializedEvent (can modify execution)

**Tier 2 (Partial):**
- **LangGraph** -- Via LangChain callbacks (not native to LangGraph)
- **AutoGen** -- Event-driven core API, not well-documented hooks
- **Smolagents** -- monitoring.py for observability
- **AgentScope** -- hooks/ module with studio hooks

**Tier 3 (None/Minimal):**
- **CrewAI** -- No documented hook system
- **PydanticAI** -- No hook system (instrumentation for observability only)

### 4. Self-Modification Potential

This is the rarest capability. No framework explicitly supports "self-modification" as a feature, but some enable it architecturally:

- **Strands** -- BEST: Tool hot-reloading from directories + hook-based message modification. An agent could write a new tool file, and it auto-loads. Hooks can alter behavior before invocation.
- **Smolagents** -- Code agents write Python code as actions. Could theoretically generate and execute new tool code within sandboxed environments.
- **LangGraph** -- State can be modified mid-execution via human-in-the-loop patterns. Graph structure is fixed, but state-dependent branching allows dynamic behavior.
- **All others** -- Would require building self-modification on top of the framework.

### 5. AWS Bedrock Support

**Native/First-class:**
- **Strands** -- Built by AWS, Bedrock is the primary model provider
- **PydanticAI** -- Dedicated bedrock.py model file
- **Smolagents** -- AmazonBedrockModel class

**Via integration:**
- **LangGraph** -- Through LangChain's ChatBedrock
- **CrewAI** -- Via LiteLLM wrapper

**Not supported:**
- **AutoGen** -- No Bedrock integration
- **OpenAI SDK** -- OpenAI models only
- **AgentScope** -- No Bedrock integration

---

## Recommendations for Self-Evolution Demos

### Primary Framework: Strands Agents

**Rationale:** Scores highest overall (17/20). As the only AWS-native framework, it has first-class Bedrock support. The combination of tool hot-reloading, comprehensive hooks, multi-agent swarm patterns, and persistent session management makes it uniquely suited for self-evolution demos. The hook system allows agents to modify their own behavior before invocations. Tools can be dynamically loaded from directories, enabling agents to "create" new tools at runtime.

**Risk:** Smaller community (5.4k stars) means fewer examples and community support. Documentation still maturing.

### Secondary Framework: LangGraph

**Rationale:** Most mature graph-based workflow engine (27.3k stars). Excellent for demos requiring reproducible, stateful workflows with checkpointing. Durable execution and comprehensive memory make it production-ready. Bedrock support via LangChain.

**Risk:** No native MCP support. Self-modification limited to state changes within predefined graphs. More complex to set up.

### Tertiary Option: OpenAI Agents SDK

**Rationale:** Best hooks/lifecycle system for monitoring and controlling agent behavior. Clean handoff patterns. Growing rapidly (20.2k stars, v0.13.0).

**Risk:** No Bedrock support. Tied to OpenAI ecosystem.

### For Specific Use Cases:

- **Multi-agent team demos** -> AutoGen (most orchestration patterns)
- **Type-safe production agents** -> PydanticAI (Pydantic validation + Bedrock)
- **Code-generating agents** -> Smolagents (code-first approach + Bedrock)
- **Research/academic demos** -> AgentScope (RL integration, most feature-complete)
- **Role-based agent crews** -> CrewAI (largest community for crew patterns)

---

## Key Findings

1. **No framework fully supports all 10 capabilities.** Strands comes closest at 17/20.
2. **Self-modification is the rarest capability.** Only Strands (tool hot-reload + hooks) and Smolagents (code agents) offer architectural support for it.
3. **MCP adoption is accelerating.** 6 of 8 frameworks now support MCP (all except LangGraph and CrewAI).
4. **AWS Bedrock support is uneven.** Only 3 frameworks have native support (Strands, PydanticAI, Smolagents). 2 support it via wrappers. 3 do not support it at all.
5. **Hooks/callbacks are underinvested.** Only OpenAI SDK and Strands have comprehensive lifecycle hook systems. Most frameworks rely on external observability tools instead.
6. **AutoGen has the largest community** (56.1k stars) but gaps in Bedrock support and memory persistence limit its fit for AWS-native demos.
7. **The agent framework landscape is highly fragmented.** All 8 frameworks are actively maintained with recent March 2026 commits, but each has a different philosophy and trade-offs.

---

*Research conducted March 2026. Data sourced from GitHub repositories and official documentation.*
