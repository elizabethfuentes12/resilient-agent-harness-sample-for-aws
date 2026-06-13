"""
Demo: Mistake Notebook Learning for SQL Generation Agents

Shows how an agent learns from batch-clustered failures WITHOUT model fine-tuning.
The Mistake Notebook pattern extracts structured guidance from past mistakes
and injects it as context at inference time.

Based on: "Mistake Notebook Learning" (Su et al., Dec 2025, arXiv:2512.11485)
Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks.

Run: uv run test_mistake_notebook.py
"""

import json
import os

from dotenv import load_dotenv

load_dotenv()

os.environ["OTEL_SDK_DISABLED"] = "true"

from strands import Agent

# Provider-agnostic: Bedrock gpt-oss by default, or OpenAI via MODEL_BACKEND=openai.
from model_config import get_model

from data.dataset import SCHEMA, SEED_DATA, TRAIN_QUESTIONS, TEST_QUESTIONS
import tools as sql_tools
from tools import setup_database, execute_sql
from mistake_notebook import (
    MistakeNotebook,
    MistakeEntry,
    CLUSTER_PROMPT,
    GUIDANCE_PROMPT,
    RETRIEVAL_CONTEXT_TEMPLATE,
    format_failures,
    format_lessons,
)

MODEL = get_model()

SYSTEM_PROMPT = f"""You are a SQL assistant. Answer questions about a hotel database by writing and executing SQL.

DATABASE SCHEMA:
{SCHEMA}

Call execute_sql with your SQL query. This is a SQLite database."""


def ask_sql(agent: Agent, question: str) -> dict:
    """Ask the agent a SQL question and capture what it executed."""
    sql_tools.last_sql = ""
    sql_tools.last_result = ""
    agent(question)
    return {"sql": sql_tools.last_sql, "result": sql_tools.last_result}


def _norm(rows):
    """Order-insensitive, value-based view of a result set so we compare CONTENT, not just
    row count. Each row's cells are stringified and the row is sorted; the set of rows is
    compared as a multiset-like sorted tuple."""
    return sorted(tuple(sorted(str(c) for c in row)) for row in rows)


def evaluate(conn, generated_sql: str, question: dict) -> bool:
    """Check if generated SQL returns the CORRECT data (not just the right row count).
    A query that returns the right number of rows with wrong values now fails, which is
    what makes the before/after contrast meaningful."""
    if not generated_sql:
        return False
    try:
        rows = conn.execute(generated_sql).fetchall()
        gt_rows = conn.execute(question["ground_truth"]).fetchall()
        return _norm(rows) == _norm(gt_rows)
    except Exception:
        return False


def run_batch(agent, questions, conn, label):
    """Run agent on questions, return results with pass/fail."""
    results = []
    for q in questions:
        print(f"\n  [{q['id']}] {q['question']}")
        output = ask_sql(agent, q["question"])
        correct = evaluate(conn, output["sql"], q)
        icon = "+" if correct else "x"
        print(f"       [{icon}] {'PASS' if correct else 'FAIL'}", end="")
        if not correct and output["sql"]:
            print(f"  (got SQL but wrong result count)")
        elif not correct:
            print(f"  (no SQL captured)")
        else:
            print()
        results.append({
            "question": q["question"],
            "generated_sql": output["sql"],
            "correct": correct,
            "error": "" if correct else "incorrect result",
        })
    return results


def learn_from_mistakes(failures, tuner_agent):
    """MNL: Cluster failures by subject and extract structured guidance."""
    if not failures:
        return []

    # Cluster failures
    print("\n  Clustering failures by subject...")
    resp = tuner_agent(CLUSTER_PROMPT.format(failures=format_failures(failures)))
    text = str(resp)
    try:
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        clusters = json.loads(text.strip())
    except (json.JSONDecodeError, IndexError):
        clusters = [{"subject": "SQL generation errors", "indices": list(range(len(failures)))}]

    # Extract guidance per cluster
    entries = []
    for cluster in clusters:
        subject = cluster["subject"]
        indices = cluster.get("indices", [])
        cluster_failures = [failures[i] for i in indices if i < len(failures)]
        if not cluster_failures:
            continue

        print(f"  Extracting guidance: {subject}")
        resp = tuner_agent(GUIDANCE_PROMPT.format(
            schema=SCHEMA, subject=subject, failures=format_failures(cluster_failures),
        ))
        text = str(resp)
        try:
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            g = json.loads(text.strip())
        except (json.JSONDecodeError, IndexError):
            g = {
                "corrected_examples": "", "correct_approach": "",
                "mistake_summary": f"Errors in {subject}",
                "generalizable_strategy": "", "anti_patterns": "",
            }

        entries.append(MistakeEntry(
            subject=subject,
            corrected_examples=str(g.get("corrected_examples", "")),
            correct_approach=str(g.get("correct_approach", "")),
            mistake_summary=str(g.get("mistake_summary", "")),
            generalizable_strategy=str(g.get("generalizable_strategy", "")),
            anti_patterns=str(g.get("anti_patterns", "")),
        ))
    return entries


def main():
    print("=" * 60)
    print("MISTAKE NOTEBOOK LEARNING — SQL Agent Demo")
    print("=" * 60)
    print("\nPaper: Su et al. (arXiv:2512.11485)")
    print("Pattern: Batch failures -> Cluster -> Guidance -> Retrieve")
    print("No fine-tuning — improvement via external memory only.\n")

    conn = setup_database(SCHEMA, SEED_DATA)
    notebook = MistakeNotebook("mistake_notebook.jsonl")
    notebook.clear()

    # ============================================================
    # PHASE 1: Baseline
    # ============================================================
    print("=" * 60)
    print("PHASE 1: BASELINE (no memory)")
    print("=" * 60)

    agent = Agent(model=MODEL, tools=[execute_sql], system_prompt=SYSTEM_PROMPT)
    baseline = run_batch(agent, TRAIN_QUESTIONS, conn, "baseline")
    baseline_score = sum(1 for r in baseline if r["correct"])
    print(f"\n  Result: {baseline_score}/{len(TRAIN_QUESTIONS)} correct")

    failures = [r for r in baseline if not r["correct"]]
    if not failures:
        print("\n  No failures to learn from!")
        return

    # ============================================================
    # PHASE 2: Learn from mistakes
    # ============================================================
    print(f"\n{'=' * 60}")
    print(f"PHASE 2: LEARNING ({len(failures)} failures)")
    print("=" * 60)

    tuner = Agent(model=MODEL, tools=[], system_prompt="You are a SQL analysis expert. Return only valid JSON.")
    entries = learn_from_mistakes(failures, tuner)
    for e in entries:
        notebook.add(e)

    print(f"\n  Notebook: {len(notebook)} entries")
    for e in notebook.entries:
        print(f"    - {e.subject}")

    # ============================================================
    # PHASE 3: Re-evaluate with memory
    # ============================================================
    print(f"\n{'=' * 60}")
    print("PHASE 3: WITH MEMORY (training questions)")
    print("=" * 60)

    memory_results = []
    for q in TRAIN_QUESTIONS:
        lessons = notebook.retrieve(q["question"], top_k=3)
        lesson_text = format_lessons(lessons)

        if lesson_text:
            ctx = RETRIEVAL_CONTEXT_TEMPLATE.format(lessons=lesson_text)
            prompt = SYSTEM_PROMPT + "\n\n" + ctx
        else:
            prompt = SYSTEM_PROMPT

        agent_m = Agent(model=MODEL, tools=[execute_sql], system_prompt=prompt)
        print(f"\n  [{q['id']}] {q['question']}")
        if lessons:
            print(f"       Lessons: {[l.subject for l in lessons]}")

        output = ask_sql(agent_m, q["question"])
        correct = evaluate(conn, output["sql"], q)
        icon = "+" if correct else "x"
        print(f"       [{icon}] {'PASS' if correct else 'FAIL'}")
        memory_results.append(correct)

    memory_score = sum(memory_results)

    # Test on unseen questions
    print(f"\n{'=' * 60}")
    print("PHASE 4: WITH MEMORY (unseen test questions)")
    print("=" * 60)

    test_results = []
    for q in TEST_QUESTIONS:
        lessons = notebook.retrieve(q["question"], top_k=3)
        lesson_text = format_lessons(lessons)

        if lesson_text:
            ctx = RETRIEVAL_CONTEXT_TEMPLATE.format(lessons=lesson_text)
            prompt = SYSTEM_PROMPT + "\n\n" + ctx
        else:
            prompt = SYSTEM_PROMPT

        agent_t = Agent(model=MODEL, tools=[execute_sql], system_prompt=prompt)
        print(f"\n  [{q['id']}] {q['question']}")
        if lessons:
            print(f"       Lessons: {[l.subject for l in lessons]}")

        output = ask_sql(agent_t, q["question"])
        correct = evaluate(conn, output["sql"], q)
        icon = "+" if correct else "x"
        print(f"       [{icon}] {'PASS' if correct else 'FAIL'}")
        test_results.append(correct)

    test_score = sum(test_results)

    # ============================================================
    # Results
    # ============================================================
    print(f"\n{'=' * 60}")
    print("RESULTS")
    print("=" * 60)
    print(f"""
  Training ({len(TRAIN_QUESTIONS)} questions):
    Baseline:    {baseline_score}/{len(TRAIN_QUESTIONS)} ({100*baseline_score//len(TRAIN_QUESTIONS)}%)
    With Memory: {memory_score}/{len(TRAIN_QUESTIONS)} ({100*memory_score//len(TRAIN_QUESTIONS)}%)
    Delta:       {memory_score - baseline_score:+d}

  Test ({len(TEST_QUESTIONS)} unseen questions):
    With Memory: {test_score}/{len(TEST_QUESTIONS)} ({100*test_score//len(TEST_QUESTIONS)}%)

  Notebook entries: {len(notebook)}
""")

    if memory_score > baseline_score:
        print(f"  The agent improved by {memory_score - baseline_score} question(s)")
        print("  by learning from its own mistakes — no fine-tuning needed.")
    else:
        print("  Note: LLMs have inherent variance. Run multiple times for")
        print("  statistically significant results (paper uses batch size 16).")

    notebook.clear()
    conn.close()


if __name__ == "__main__":
    main()
