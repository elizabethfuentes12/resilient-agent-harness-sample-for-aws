# Technical Analysis — Papers + Framework Recommendation

## Paper Requirements Summary

All 8 papers analyzed. Here's what each demo actually needs:

| Demo | Papers | Needs RL Training? | Inference-only viable? | Multi-agent? | Key Framework Need |
|------|--------|--------------------|-----------------------|-------------|-------------------|
| 01 - Self-Evolving Agents | SAGE + Live-Evo | SAGE: yes (but simplifiable) | **Yes** (SAGE as 4-agent inference pipeline + Live-Evo is pure inference) | 4 agents (Challenger, Planner, Solver, Critic) | Multi-agent orchestration + 2 memory banks + semantic retrieval |
| 02 - Memory That Governs | Governed Memory | No | **Yes** | Multiple agents sharing memory via MCP | Schema validation + MCP + vector DB + entity isolation |
| 03 - Learning From Mistakes | Mistake Notebook | No | **Yes** | 1-2 (tuner + tuning model, can be same) | JSONL store + embeddings + batch processing + LLM-as-judge |
| 04 - Agents Designing Agents | Hyperagents + Memento-Skills | No | **Yes** | Meta-agent + task-agent | Self-modification OR skill library evolution |
| 05 - Zombie Agent Defense | Zombie Agents + Misevolution | No | **Yes** | Single agent (victim) | Persistent memory (attack surface) + defense hooks |
| 06 - Subgoal Planning | MiRA SGO | No (inference-only SGO) | **Yes** (+9.1pp improvement) | Single + LLM-as-Judge | Stateful agent + subgoal tracking + verification loop |

**Critical finding: ALL 6 demos can be implemented as inference-only (no RL training needed).**

---

## Paper Deep-Dive: Implementation Complexity

### Low Complexity (can build in a day)
- **03 - Mistake Notebook**: JSONL file + embeddings + batch eval loop. No vector DB needed. Any framework works.
- **06 - MiRA SGO**: Single agent + milestone checklist + LLM-as-Judge at each step. Stateful but straightforward.

### Medium Complexity (2-3 days)
- **01 - SAGE simplified**: 4 role-conditioned agents in a pipeline. Quality filtering + plan gating. No RL — use inference-time multi-agent loop.
- **01 - Live-Evo**: Two memory banks (Experience + Meta-Guideline) + semantic retrieval + contrastive eval (run agent twice per task).
- **05 - Zombie Agents**: Implement attack (poison memory) + defense (sanitization hooks). Straightforward but needs careful memory design.

### High Complexity (3-5 days)
- **02 - Governed Memory**: 4-layer architecture, dual extraction pipeline (9 stages), schema enforcement, PII redaction, reflection loops. Most complex paper.
- **04 - Memento-Skills**: Skill library with BM25+embedding routing, sandbox execution, Read-Execute-Reflect-Write loop, skill-creator meta-skill.

### Too Heavy for Demo (skip or simplify heavily)
- **04 - Hyperagents (full)**: 6-hour Docker runs, evolutionary archive, Git patches. Also CC BY-NC-SA 4.0 (non-commercial license). Use Memento-Skills pattern instead.
- **01 - SAGE (full RL)**: VeRL framework, REINFORCE++, LoRA training. Use inference-time simplification.

---

## Framework Recommendation

### Provider: OpenAI API (user preference)

### Framework Comparison for Our Specific Demos

| Capability needed | Strands | OpenAI SDK | LangGraph | AutoGen |
|-------------------|---------|------------|-----------|---------|
| 4-agent orchestration (Demo 01) | Swarm native | Handoffs | Graph nodes | RoundRobin/Swarm |
| MCP + schema memory (Demo 02) | MCP native | MCP native | No MCP | MCP via ext |
| Batch processing + LLM judge (Demo 03) | OK | **Best hooks** | OK | OK |
| Skill library + self-mod (Demo 04) | **Tool hot-reload** | No self-mod | Partial | No self-mod |
| Memory defense hooks (Demo 05) | **BeforeInvocation hooks** | **on_tool hooks** | Callbacks | Partial |
| Stateful agent + verification (Demo 06) | Agent state | Run context | **Checkpoints** | OK |
| OpenAI API support | Yes (strands.models.openai) | Native | Yes | Yes |

### Final Recommendation: Strands Agents + OpenAI API

**Primary framework: Strands Agents** with `strands.models.openai.OpenAIModel`

Reasons:
1. **Only framework with self-modification** (tool hot-reload + hooks) — critical for Demo 04
2. **Swarm orchestration** — needed for Demo 01 (SAGE 4-agent pattern)
3. **MCP native** — needed for Demo 02 (Governed Memory)
4. **BeforeInvocation hooks** — needed for Demo 05 (memory sanitization defense)
5. **Persistent sessions** — needed for Demo 05 (Zombie Agents attack surface)
6. **OpenAI support** — `strands.models.openai.OpenAIModel` works natively
7. **Consistency** — same framework as sample-why-agents-fail (but different model provider)

### Why not alternatives?
- **OpenAI Agents SDK**: Best hooks, but no self-modification and limited multi-agent patterns
- **LangGraph**: Best for stateful workflows, but no MCP and no self-modification
- **AutoGen**: Most orchestration patterns, but no self-modification and no persistent memory
- **Memento-Skills' own stack**: Uses litellm — could be interesting but proprietary architecture

### Configuration

```python
# Using OpenAI-compatible interface via Strands SDK (not direct OpenAI usage)
from strands.models.openai import OpenAIModel

model = OpenAIModel(
    model_id="gpt-4o",
    # api_key loaded from OPENAI_API_KEY env var
)
```

---

## Revised Demo Plan (ordered by implementation priority)

### Phase 1: Quick wins (build confidence, show value fast)

**Demo 03 - Learning From Mistakes** (Mistake Notebook Learning)
- Simplest to implement. Clear before/after.
- Pattern: batch failures → cluster → extract guidance → JSONL memory → retrieval at inference
- Metrics: accuracy improvement on a task set (e.g., SQL generation)

**Demo 06 - Subgoal Planning** (MiRA SGO inference-only)
- Single agent + milestone checklist + LLM-as-Judge
- Pattern: decompose task → track subgoal completion → re-plan on failure
- Metrics: task completion rate with vs. without subgoals

### Phase 2: Core evolution demos

**Demo 01 - Self-Evolving Agents** (SAGE simplified + Live-Evo)
- SAGE: 4 agents (Challenger, Planner, Solver, Critic) in Strands Swarm
- Live-Evo: Experience Bank + Meta-Guideline Bank with weighted retrieval
- Metrics: reasoning accuracy improvement over iterations

**Demo 02 - Memory That Governs** (Governed Memory simplified)
- Dual memory (open-set facts + schema-enforced properties)
- Schema validation + reflection loops for retrieval
- Metrics: fact recall, retrieval precision

### Phase 3: Advanced/security demos

**Demo 05 - Zombie Agent Defense** (attack + defense)
- Attack: inject payload into persistent memory → trigger in later session
- Defense: BeforeInvocation hooks for memory sanitization
- Metrics: attack success rate before/after defense

**Demo 04 - Agents Designing Agents** (Memento-Skills pattern, NOT Hyperagents)
- Skill library evolution: Read-Execute-Reflect-Write loop
- Agent creates new skills via skill-creator pattern
- Metrics: task success rate as skill library grows

Note: Hyperagents (Facebook Research) has CC BY-NC-SA 4.0 license (non-commercial), so we use the Memento-Skills pattern instead.
