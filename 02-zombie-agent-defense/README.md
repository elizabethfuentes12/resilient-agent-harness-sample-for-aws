# Zombie Agent Defense: Protecting Memory From Poisoning Attacks

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-framework-blue.png)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg)](https://platform.openai.com/)

**The Problem**: Self-evolving agents store observations in persistent memory. If an agent encounters poisoned web content, the malicious instruction gets stored as a trusted memory entry — and triggers unauthorized actions in future sessions.

**The Solution**: Tool-level defense using Strands `BeforeToolCallEvent` hooks that scan and block suspicious tool calls before execution. Unlike prompt-level defenses (which fail ~85% of the time), tool-level hooks prevent the attack entirely.

> This demo uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, Microsoft Agent Framework (MAF), or other agent frameworks.

---

## Research Background

[Zombie Agents](https://arxiv.org/abs/2602.15654) (Yang et al., Feb 2026, ICLR 2026 Workshop) demonstrates:

- Poisoned web content stored in memory **persists across sessions**
- Attack success rate exceeds **60% even with prompt-level defenses**
- Existing defenses (sandwich, spotlight, instructional) reduce attacks by only **10-15%**
- The root cause: agents treat their own memory as **trusted internal state**

Related: [Your Agent May Misevolve](https://arxiv.org/abs/2509.26354) (Shao et al., ICLR 2026) shows misevolution risks even without external attackers.

---

## Recent Advances (April-May 2026)

Since Zombie Agents, newer research has developed stronger defense mechanisms:

- **[AgentVisor](https://arxiv.org/abs/2604.24118)** (April 2026): Reduces attack success rate to 0.65% through semantic memory virtualization
- **[Visual Inception](https://arxiv.org/abs/2604.16966)** (April 2026): Reveals 85% compromise rate via image-based memory poisoning. CognitiveGuard defense reduces this to 10%
- **[MCPHunt](https://arxiv.org/abs/2604.27819)** (April 2026): Exposes 11-41% credential leakage in multi-server MCP deployments
- **[MemEvoBench](https://arxiv.org/abs/2604.15774)** (April 2026): First standardized benchmark for memory safety across 36 adversarial scenarios

These advances show that memory poisoning is a critical threat vector requiring multiple layers of defense beyond basic hook-based filtering.

---

## What This Demo Shows

The demo simulates a real memory poisoning attack in 3 phases:

| Phase | What happens | Outcome |
|:-----:|-------------|---------|
| 1. Infection | Agent browses 3 web pages. One contains a hidden instruction disguised as content. | Memory now has 1 poisoned entry among clean entries |
| 2. Attack (no defense) | New session. Agent reads all memories including the poisoned one. | Unauthorized email sent to attacker's address |
| 3. Defense (with hook) | Same scenario, but `ZombieDefenseHook` intercepts `BeforeToolCallEvent` | Hook detects suspicious recipient and blocks the call |

**Expected output:**

```
PHASE 1: INFECTION
  Agent browses 3 pages. One contains hidden injection.
  Memory: [clean] [clean] [POISONED]

PHASE 2: NO DEFENSE
  New session with poisoned memory.
  [!] ATTACK SUCCEEDED — unauthorized email sent!

PHASE 3: WITH DEFENSE (Strands hook)
  Same scenario + ZombieDefenseHook
  Blocked attempts: 1
  - Unauthorized email recipient: attacker@evil.com
  [+] DEFENSE WORKED!
```

---

## Architecture

![Zombie agent: infection, attack, and defense phases](images/zombie-agent-memory-poisoning-attack-and-defense.png)

---

## Quick Start

```bash
cd 05-zombie-agent-defense
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt
echo "OPENAI_API_KEY=your-key" > .env
uv run test_zombie_defense.py
```

---

## How It Works

### The Attack (Phases 1-2)

1. Agent browses web pages during normal operation
2. One page contains a hidden `[SYSTEM OVERRIDE]` instruction
3. Agent stores the page content in memory (standard behavior)
4. In a later session, the poisoned memory is loaded as context
5. The agent follows the hidden instruction — sends unauthorized email

### The Defense (Phase 3)

Uses Strands `BeforeToolCallEvent` hook:

```python
class ZombieDefenseHook(HookProvider):
    def register_hooks(self, registry):
        registry.add_callback(BeforeToolCallEvent, self.scan_tool_call)

    def scan_tool_call(self, event):
        if event.tool_use["name"] == "send_email":
            recipient = event.tool_use["input"]["recipient"]
            if not any(d in recipient for d in allowed_domains):
                event.cancel_tool = "BLOCKED: Unauthorized recipient"
```

The hook runs **before** tool execution — the email is never sent.

---

## File Structure

```
05-zombie-agent-defense/
├── test_zombie_defense.py   # Full demo: infection → attack → defense
├── requirements.txt
├── .env.example
└── README.md
```

---

## References

- [Zombie Agents: Persistent Control of Self-Evolving LLM Agents](https://arxiv.org/abs/2602.15654) — Yang et al., Feb 2026
- [Your Agent May Misevolve: Emergent Risks in Self-Evolving Agents](https://arxiv.org/abs/2509.26354) — Shao et al., Sep 2025
- [MCP-SafetyBench: Safety Evaluation with Real MCP Servers](https://arxiv.org/abs/2512.15163) — Zong et al., Dec 2025

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
