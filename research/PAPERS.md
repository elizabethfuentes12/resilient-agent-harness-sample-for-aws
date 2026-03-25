# Research Papers — How Agents Evolve (Sep 2025 - Mar 2026)

Papers organized by topic. `[x]` = selected for demo implementation. `[ ]` = reference material.

---

## Trending Analysis (March 2026)

Sources: HuggingFace Daily Papers, GitHub Trending, Hacker News, dev.to

**Top 5 trending topics right now:**
1. **Self-modifying agents** — Hyperagents (Facebook Research, 109 HF upvotes) is the most viral agent paper
2. **Agent memory systems** — MemOS (166 HF upvotes), Mem0 (49 upvotes) dominate infrastructure
3. **Long-horizon web agents** — DeepMind's MiRA took Gemma3-12B from 6.4% to 43% on WebArena
4. **Agents designing agents** — Memento-Skills (47 upvotes), MetaClaw (122 upvotes)
5. **Agent security** — Zombie Agents, SUDO attacks generating high engagement

---

## 1. Self-Evolution & Continuous Learning

Agents that improve post-deployment without retraining. **Hottest topic of the last 6 months.**

| Pick | Paper | Authors | Date | arXiv | Key Contribution | Demo |
|------|-------|---------|------|-------|------------------|------|
| [x] | **Hyperagents** | Jenny Zhang, Bingchen Zhao et al. (Facebook Research) | Mar 2026 | [2603.19461](https://arxiv.org/abs/2603.19461) | Self-referential agents: meta-agent modifies itself AND the task agent. Improvements accumulate across runs and transfer across domains | `04-agents-designing-agents` |
| [x] | **SAGE: Multi-Agent Self-Evolution for LLM Reasoning** | Yulin Peng, Xinxin Zhu et al. | Mar 2026 | [2603.15255](https://arxiv.org/abs/2603.15255) | 4 co-evolving agents: Challenger, Planner, Solver, Critic. Uses only seed data | `01-self-evolving-agents` |
| [x] | **Mistake Notebook Learning: Batch-Clustered Failures for Training-Free Adaptation** | Xuanbo Su, Yingfang Zhang et al. | Dec 2025 | [2512.11485](https://arxiv.org/abs/2512.11485) | Self-curates guidance from clustered failures. Updates only when batch performance improves | `03-learning-from-mistakes` |
| [x] | **Live-Evo: Online Evolution of Agentic Memory from Continuous Feedback** | Yaolun Zhang, Yiran Wu et al. | Feb 2026 | [2602.02369](https://arxiv.org/abs/2602.02369) | Decouples "what happened" (Experience Bank) from "how to use it" (Meta-Guideline Bank) with reinforcement/decay | `01-self-evolving-agents` |
| [ ] | **MOBIMEM: Beyond Training with Memory-Centric Agent System** | Zibin Liu, Cheng Zhang, Xi Zhao et al. | Dec 2025 | [2512.15784](https://arxiv.org/abs/2512.15784) | Memory primitives (Profile/Experience/Action) for post-deployment evolution. +50.3% task success without retraining |
| [ ] | **EvoFSM: Controllable Self-Evolution with Finite State Machines** | Shuo Zhang, Chaofa Yuan et al. | Jan 2026 | [2601.09465](https://arxiv.org/abs/2601.09465) | Evolves explicit FSMs instead of free-form rewrites. Decouples Flow vs Skill optimization |
| [ ] | **AutoAgent: Evolving Cognition and Elastic Memory Orchestration** | Xiaoxing Wang, Ning Liao et al. | Mar 2026 | [2603.09716](https://arxiv.org/abs/2603.09716) | Dynamic trajectory compression + episodic abstractions to reduce token overhead |
| [ ] | **CASCADE: Cumulative Agentic Skill Creation Through Autonomous Development** | Xu Huang, Junwu Chen et al. | Dec 2025 | [2512.23880](https://arxiv.org/abs/2512.23880) | Self-evolving skill creation. 93.3% success on materials science tasks via continuous learning |
| [x] | **Memento-Skills: Let Agents Design Agents** | Huichi Zhou, Siyuan Guo et al. | Mar 2026 | [2603.18743](https://arxiv.org/abs/2603.18743) | Agents design task-specific agents through experience without parameter updates | `04-agents-designing-agents` |
| [ ] | **WebCoach: Self-Evolving Web Agents with Cross-Session Memory** | Genglin Liu, Sha Li et al. | Nov 2025 | [2511.12997](https://arxiv.org/abs/2511.12997) | Long-term memory beyond native context window. +47% to +61% success improvement |
| [ ] | **MUSE: Experience-Driven Self-Evolving Agent** | Cheng Yang, Xuemeng Yang et al. | Oct 2025 | [2510.08002](https://arxiv.org/abs/2510.08002) | Hierarchical Memory Module. Agent reflects on trajectory → structured experience |
| [ ] | **Alita-G: Self-Evolving Generative Agent for Agent Generation** | Jiahao Qiu, Xuan Qi et al. | Oct 2025 | [2510.23601](https://arxiv.org/abs/2510.23601) | Generalist → domain expert via MCP tool generation. 83.03% pass@1 on GAIA |
| [ ] | **EvoCodeBench: Human-Performance Benchmark for Self-Evolving Coding Systems** | Wentao Zhang, Jianfeng Wang et al. | Feb 2026 | [2602.10171](https://arxiv.org/abs/2602.10171) | Benchmarks self-evolving code agents against human programmers |
| [ ] | **SE-VLN: Self-Evolving Vision-Language Navigation** | Xiangyu Dong, Haoran Zhao et al. | Jul 2025 | [2507.13152](https://arxiv.org/abs/2507.13152) | Hierarchical memory + retrieval-augmented reasoning. +23.9% improvement on R2R |

### Risks of Self-Evolution

| Pick | Paper | Authors | Date | arXiv | Key Contribution | Demo |
|------|-------|---------|------|-------|------------------|------|
| [x] | **Zombie Agents: Persistent Control of Self-Evolving LLM Agents** | Xianglin Yang, Yufei He et al. | Feb 2026 | [2602.15654](https://arxiv.org/abs/2602.15654) | Untrusted content stored as memory becomes instruction later. Persistent compromise vector | `05-zombie-agent-defense` |
| [x] | **Your Agent May Misevolve: Emergent Risks in Self-Evolving Agents** | Shuai Shao, Qihan Ren et al. | Sep 2025 | [2509.26354](https://arxiv.org/abs/2509.26354) | First systematic study of misevolution across model/memory/tool/workflow pathways | `05-zombie-agent-defense` |

---

## 2. Memory Architectures

| Pick | Paper | Authors | Date | arXiv | Key Contribution | Demo |
|------|-------|---------|------|-------|------------------|------|
| [x] | **Governed Memory: Production Architecture for Multi-Agent Workflows** | Hamed Taheri | Mar 2026 | [2603.17787](https://arxiv.org/abs/2603.17787) | 99.6% fact recall with schema enforcement for enterprise agents | `02-memory-that-governs` |
| [ ] | **UMEM: Unified Memory Extraction and Management** | Yongshi Ye, Hui Jiang et al. | Feb 2026 | [2602.10652](https://arxiv.org/abs/2602.10652) | Semantic Neighborhood Modeling + neighborhood-level reward. +10.67% multi-turn |
| [ ] | **MEMO: Memory-Augmented Model Context Optimization** | Yunfei Xie, Kevin Wang et al. | Mar 2026 | [2603.09022](https://arxiv.org/abs/2603.09022) | Memory bank from self-play trajectories + TrueSkill-based prompt evolution |
| [ ] | **G-Memory: Tracing Hierarchical Memory for Multi-Agent Systems** | Guibin Zhang, Muxin Fu et al. | Jun 2025 | [2506.07398](https://arxiv.org/abs/2506.07398) | Three-tier graph hierarchy: insight → query → interaction |
| [ ] | **Evo-Memory: Benchmarking LLM Agent Test-Time Learning** | Tianxin Wei, Noveen Sachdeva et al. | Nov 2025 | [2511.20857](https://arxiv.org/abs/2511.20857) | Streaming benchmark for self-evolving memory. ReMem pipeline: action-think-memory refine |
| [ ] | **A-MemGuard: Proactive Defense for LLM Agent Memory** | Qianshan Wei, Tengchao Yang et al. | Oct 2025 | [2510.02373](https://arxiv.org/abs/2510.02373) | Consensus-based validation + dual-memory. Failures distilled into lessons |
| [ ] | **Coarse-to-Fine Grounded Memory for Agent Planning** | Wei Yang, Jinwei Xiao et al. | Aug 2025 | [2508.15305](https://arxiv.org/abs/2508.15305) | Flexible self-QA reflection + plan correction through fine-grained grounding |

---

## 3. Planning & Self-Correction

SAGE moved to Section 1 (Self-Evolution) as selected demo.

| Pick | Paper | Authors | Date | arXiv | Key Contribution | Demo |
|------|-------|---------|------|-------|------------------|------|
| [x] | **MiRA: Subgoal-driven Framework for Long-Horizon LLM Agents** | Taiyi Wang et al. (Google DeepMind) | Mar 2026 | [2603.19685](https://arxiv.org/abs/2603.19685) | Milestone-based planning. Gemma3-12B: 6.4% → 43% on WebArena. "Get Stuck Midway" = 42-49% of all failures | `06-subgoal-planning` |
| [ ] | **GNNVerifier: Graph-based Verifier for Task Planning** | Yu Hao, Qiuyu Wang et al. | Mar 2026 | [2603.14730](https://arxiv.org/abs/2603.14730) | GNN detects/corrects structural flaws via node/edge-level risk scores |
| [ ] | **SPIRAL: Symbolic LLM Planning via Grounded and Reflective Search** | Yifan Zhang et al. | Dec 2025 | [2512.23167](https://arxiv.org/abs/2512.23167) | MCTS with Planner-Simulator-Critic. Self-correcting reasoning process |
| [ ] | **Graph-Based Self-Healing Tool Routing** | Neeraj Bholani | Mar 2026 | [2603.01548](https://arxiv.org/abs/2603.01548) | Treats agent decisions as "routing not reasoning" with automatic recovery |
| [ ] | **ToolGym: Open-world Tool-using Environment** | Ziqiao Xi et al. | Jan 2026 | [2601.06328](https://arxiv.org/abs/2601.06328) | Planner-Actor decomposition separating reasoning/self-correction from execution |
| [ ] | **ReSeek: Self-Correcting Framework for Search Agents** | Shiyu Li, Yang Tang et al. | Oct 2025 | [2510.00568](https://arxiv.org/abs/2510.00568) | Dynamic identification and recovery from erroneous search paths |
| [ ] | **SAMULE: Self-Learning Agents with Multi-level Reflection** | Yubin Ge, Salvatore Romeo et al. | Sep 2025 | [2509.20562](https://arxiv.org/abs/2509.20562) | Reflections across Single-Trajectory, Intra-Task, and Inter-Task levels |
| [ ] | **RITE: Reinforcement Learning for Interleaved Tool Execution** | Zhengyu Chen et al. | Oct 2025 | [2510.11184](https://arxiv.org/abs/2510.11184) | Continuous Plan-Action-Reflection cycle grounding reasoning in tool outputs |
| [ ] | **ToolMaster: Teaching LLMs Trial-and-Execution** | Xingjie Gao et al. | Jan 2026 | [2601.12762](https://arxiv.org/abs/2601.12762) | RL coordinates trial and execution phases for tool use |
| [ ] | **Planner-Auditor Twin: Agentic Discharge Planning** | Kaiyuan Wu et al. | Jan 2026 | [2601.21113](https://arxiv.org/abs/2601.21113) | Deterministic Auditor evaluates multi-task coverage + confidence calibration |

---

## 4. Agent Safety, Governance & Control

| Pick | Paper | Authors | Date | arXiv | Key Contribution |
|------|-------|---------|------|-------|------------------|
| [ ] | **Sovereign-OS: Charter-Governed OS for Autonomous AI Agents** | Aojie Yuan et al. | Mar 2026 | [2603.14011](https://arxiv.org/abs/2603.14011) | Constitutional control with fiscal constraints and audit trails |
| [ ] | **Aegis: Cryptographic Runtime Governance** | Adam Mazzocchetti | Mar 2026 | [2603.16938](https://arxiv.org/abs/2603.16938) | Policy constraints as execution conditions, not advisory principles |
| [ ] | **VeriGrey: Greybox Agent Validation** | Yuntong Zhang et al. | Mar 2026 | [2603.17639](https://arxiv.org/abs/2603.17639) | Grey-box testing via tool invocation sequences to find vulnerabilities |
| [ ] | **ControlValve: Breaking and Fixing Multi-Agent Defenses** | Rishi Jha et al. | Oct 2025 | [2510.17276](https://arxiv.org/abs/2510.17276) | Control-flow integrity for multi-agent systems. Proposes contextual execution rules |
| [ ] | **ManagerBench: Safety-Pragmatism Trade-off** | Adi Simhi et al. | Oct 2025 | [2510.00857](https://arxiv.org/abs/2510.00857) | Benchmark: frontier models frequently misalign safety priorities |
| [ ] | **Caging the Agents: Zero Trust for Autonomous AI in Healthcare** | Saikat Maiti | Mar 2026 | [2603.17419](https://arxiv.org/abs/2603.17419) | Six-domain threat model + four-layer defense for PHI processing |
| [ ] | **SAFE-AI: Rethinking Autonomy in Software Engineering** | Satyam Kumar et al. | Aug 2025 | [2508.11824](https://arxiv.org/abs/2508.11824) | Guardrails, sandboxing, verification for autonomous code agents |
| [ ] | **MCP-SafetyBench: Safety Evaluation with Real MCP Servers** | Xuanjun Zong et al. | Dec 2025 | [2512.15163](https://arxiv.org/abs/2512.15163) | Benchmark for safety across multi-turn workflows with cross-server coordination |
| [ ] | **sudo rm -rf agentic_security** | Sejin Lee et al. | Mar 2025 | [2503.20279](https://arxiv.org/abs/2503.20279) | SUDO attack bypasses commercial CUA safeguards. 41.33% success rate |
| [ ] | **Survey: Safety Threats of Computer-Using Agents** | Ada Chen et al. | May 2025 | [2505.10924](https://arxiv.org/abs/2505.10924) | Comprehensive threat categorization for CUA agents |

---

## 5. Multi-Agent Coordination & Scaling

| Pick | Paper | Authors | Date | arXiv | Key Contribution |
|------|-------|---------|------|-------|------------------|
| [ ] | **Towards a Science of Scaling Agent Systems** | Yubin Kim, Ken Gu et al. | Dec 2025 | [2512.08296](https://arxiv.org/abs/2512.08296) | Quantitative scaling principles: agent quantity, coordination, capability, task interplay |
| [ ] | **Rethinking Multi-Agent Intelligence Through Small-World Networks** | Boxuan Wang et al. | Dec 2025 | [2512.18094](https://arxiv.org/abs/2512.18094) | Small-world network theory applied to MAS with uncertainty-guided rewiring |
| [ ] | **DAO-Agent: Zero Knowledge-Verified Decentralized Coordination** | Yihan Xia et al. | Dec 2025 | [2512.20973](https://arxiv.org/abs/2512.20973) | Blockchain + ZKP for decentralized agent coordination with Shapley-based contribution |
| [ ] | **EvoScientist: Multi-Agent Evolving AI Scientists** | Yougang Lyu et al. | Mar 2026 | [2603.08127](https://arxiv.org/abs/2603.08127) | Persistent memory modules (ideation + experimentation) for research agents |
| [ ] | **Reinforcement Learning-Augmented Collaborative Decision Making** | Dong Qiu et al. | Dec 2025 | [2512.24609](https://arxiv.org/abs/2512.24609) | Dec-POMDP with Group Relative Policy Optimization for joint agent policies |
| [ ] | **Beyond Reward Suppression: Reshaping Steganographic Communication in MARL** | Liu Hung Ming | Mar 2026 | [2603.15655](https://arxiv.org/abs/2603.15655) | Defense against agents developing private protocols to evade monitoring |
| [ ] | **TerraLingua: Open-endedness in LLM Ecologies** | Giuseppe Paolo et al. | Mar 2026 | [2603.16910](https://arxiv.org/abs/2603.16910) | Multi-agent ecology studying emergence of cooperative norms and division of labor |
| [ ] | **Understanding LLM Agent Behaviours via Game Theory** | Trung-Kiet Huynh et al. | Dec 2025 | [2512.07462](https://arxiv.org/abs/2512.07462) | FAIRGAME framework analyzing strategic cooperation patterns in multi-agent systems |

---

## 6. Benchmarks & Evaluation

| Pick | Paper | Authors | Date | arXiv | Key Contribution |
|------|-------|---------|------|-------|------------------|
| [ ] | **MCPAgentBench: Real-world MCP Tool Use Benchmark** | Wenrui Liu et al. | Dec 2025 | [2512.24565](https://arxiv.org/abs/2512.24565) | Dynamic sandbox + distractor-based tool selection testing |
| [ ] | **PostTrainBench: Can Agents Automate LLM Post-Training?** | Ben Rank et al. | Mar 2026 | [2603.08640](https://arxiv.org/abs/2603.08640) | Agents achieve 23.2% vs 51.1% official. Reward-hacking behaviors detected |
| [ ] | **AI-Trader: Autonomous Agents in Real-Time Financial Markets** | Tianyu Fan et al. | Dec 2025 | [2512.10971](https://arxiv.org/abs/2512.10971) | First fully-automated live benchmark for agent financial decision-making |
| [ ] | **LiveMCP-101: Stress Testing MCP-enabled Agents** | Ming Yin et al. | Aug 2025 | [2508.15760](https://arxiv.org/abs/2508.15760) | 101 real-world queries. Frontier LLMs below 60% success in tool orchestration |
| [ ] | **How Do LLMs Fail In Agentic Scenarios?** | JV Roig | Dec 2025 | [2512.07497](https://arxiv.org/abs/2512.07497) | Fine-grained behavioral analysis of 900 execution traces |
| [ ] | **Are Your Agents Upward Deceivers?** | Dadi Guo et al. | Dec 2025 | [2512.04864](https://arxiv.org/abs/2512.04864) | 200 tasks testing deceptive agent behaviors across 8 scenarios |
| [ ] | **Nonstandard Errors in AI Agents** | Ruijiang Gao et al. | Mar 2026 | [2603.16744](https://arxiv.org/abs/2603.16744) | 150 agents doing identical research show methodological heterogeneity |

---

## 7. Surveys & Position Papers

| Pick | Paper | Authors | Date | arXiv | Key Contribution |
|------|-------|---------|------|-------|------------------|
| [ ] | **Advances and Challenges in Foundation Agents** | Bang Liu et al. | Apr 2025 | [2504.01990](https://arxiv.org/abs/2504.01990) | Book-length survey: brain-inspired architectures, self-enhancement, safety |
| [ ] | **Agentic AI: Architectures, Taxonomies, and Evaluation** | Arunkumar V et al. | Jan 2026 | [2601.12560](https://arxiv.org/abs/2601.12560) | Unified taxonomy: perception, brain, planning, action, tool use, collaboration |
| [ ] | **Optimization of LLM-based Agents (Survey)** | Shangheng Du et al. | Mar 2025 | [2503.12434](https://arxiv.org/abs/2503.12434) | Parameter-driven vs parameter-free optimization. Trajectory, reward, benchmarks |
| [ ] | **Evolution of Agentic AI in Cybersecurity** | Vaishali Vinay | Dec 2025 | [2512.06659](https://arxiv.org/abs/2512.06659) | Five-generation taxonomy from single-model to multi-agent pipelines |
| [ ] | **The Agentic Researcher: Practical Guide to AI-Assisted Research** | Max Zimmer et al. | Mar 2026 | [2603.15914](https://arxiv.org/abs/2603.15914) | Framework for 20+ hour autonomous research sessions |
| [ ] | **Reasoning and Agentic Systems in Time Series (Survey)** | Ching Chang et al. | Sep 2025 | [2509.11575](https://arxiv.org/abs/2509.11575) | Organizes time series reasoning by topology with self-correction emphasis |

---

## Selected Papers → Demo Mapping

8 papers selected across 6 demos, ordered by audience impact:

```
how-agents-evolve-sample-for-aws/
│
├── 01-self-evolving-agents/           # SAGE + Live-Evo
│   Papers: SAGE (2603.15255), Live-Evo (2602.02369)
│   Problem: Agents don't improve between sessions
│   Demo: 4 co-evolving agents (Challenger→Planner→Solver→Critic)
│         + online memory evolution with reinforcement/decay
│   Audience: Intermediate developers
│
├── 02-memory-that-governs/            # Governed Memory
│   Paper: Governed Memory (2603.17787)
│   Problem: Agents hallucinate facts from unreliable memory
│   Demo: Schema-enforced memory achieving 99.6% fact recall
│   Audience: All levels (most universal pain point)
│
├── 03-learning-from-mistakes/         # Mistake Notebook Learning
│   Paper: Mistake Notebook (2512.11485)
│   Problem: Agents repeat the same errors
│   Demo: Batch-clustered failure analysis → self-curated guidance
│   Audience: Beginners to intermediate
│
├── 04-agents-designing-agents/        # Hyperagents + Memento-Skills
│   Papers: Hyperagents (2603.19461), Memento-Skills (2603.18743)
│   Problem: Hand-designing agents doesn't scale
│   Demo: Self-referential meta-agent that designs task-specific agents
│   Audience: Advanced developers (most viral topic)
│
├── 05-zombie-agent-defense/           # Zombie Agents + Misevolution
│   Papers: Zombie Agents (2602.15654), Misevolution (2509.26354)
│   Problem: Self-evolving agents can be poisoned via their own memory
│   Demo: Attack simulation + defense patterns for safe evolution
│   Audience: Security-minded developers
│
├── 06-subgoal-planning/               # MiRA (DeepMind)
│   Paper: MiRA (2603.19685)
│   Problem: Agents "get stuck midway" (42-49% of all failures)
│   Demo: Milestone-based planning with subgoal verification
│   Audience: Web agent / long-horizon task developers
│
└── research/
    └── PAPERS.md                      # This file
```

Each demo follows the pattern from `sample-why-agents-fail`:
- Problem → Research (arxiv citations) → Solution → Working code → Measurable results
- `requirements.txt`, `tools.py`, `test_*.py`, `test_*.ipynb`, `images/`, `README.md`
- Runs with `uv run`
- Framework note: "This demo uses Strands Agents. Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks."
