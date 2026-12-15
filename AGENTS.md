# AGENTS.md

Five runnable Strands Agents demos (00-04) showing how a deterministic harness (hooks, graphs, self-written skills) catches what the model alone can't.

## Layout
- `00-agent-resilience-journey/`: notebook + `journey_tools.py` (chaos testing, no script).
- `01-memory-guardrails/`, `02-memory-poisoning-defense/`, `03-multi-step-task-planning/`: `test_*.py` script + notebook + `travel_tools.py`.
- `04-self-improving-skills/`: agent writes skills and runs them in AgentCore Code Interpreter (`test_self_improving_skills.py` + notebook).
- Each demo has its own `requirements.txt`, `.env.example`, `README.md`.

## Commands
`cd <demo> && uv venv && source .venv/bin/activate && uv pip install -r requirements.txt && uv run <script>.py`
Keys in `.env`: `OPENAI_API_KEY`, `DUFFEL_API_KEY` (demos 01-04), `AWS_REGION` (demo 04, default `us-west-2`).

## Conventions
- Demo 04: agent-written code must run only in the AgentCore Code Interpreter (`bedrock-agentcore==1.30.0`, 1-hour session set in `start_sandbox()`); never add host `shell`, `exec` or `eval` for model code.
- Demos use `gpt-4o-mini` and are non-deterministic: README claims must not promise a given model outcome.
- Keep READMEs in sync with scripts (commands, file names, versions, env vars). No account IDs, keys or profile names in tracked files.
- Python 3.10+ for demos 00-03, 3.12+ for demo 04.
