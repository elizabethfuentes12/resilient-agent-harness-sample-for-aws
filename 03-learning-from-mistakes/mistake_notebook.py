"""
Mistake Notebook Learning (MNL) — Training-free agent adaptation.

Based on: "Mistake Notebook Learning: Batch-Clustered Failures for
Training-Free Agent Adaptation" (Su et al., Dec 2025, arXiv:2512.11485)

The algorithm improves a frozen LLM by maintaining an external memory of
structured mistake notes. It clusters failures by subject, extracts
five-component guidance, and retrieves relevant lessons at inference time.

No model fine-tuning is involved — all improvement happens through
external memory augmentation.
"""

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"


@dataclass
class MistakeEntry:
    """Five-component structured guidance extracted from clustered failures."""
    subject: str
    corrected_examples: str
    correct_approach: str
    mistake_summary: str
    generalizable_strategy: str
    anti_patterns: str
    embedding: list[float] = field(default_factory=list)


class MistakeNotebook:
    """Persistent JSONL-backed memory of structured mistake notes."""

    def __init__(self, path: str = "mistake_notebook.jsonl"):
        self.path = Path(path)
        self.entries: list[MistakeEntry] = []
        self._embedder = SentenceTransformer(EMBEDDING_MODEL_NAME)
        if self.path.exists():
            self._load()

    def _load(self):
        with open(self.path) as f:
            for line in f:
                data = json.loads(line)
                self.entries.append(MistakeEntry(**data))

    def save(self):
        with open(self.path, "w") as f:
            for entry in self.entries:
                f.write(json.dumps(asdict(entry)) + "\n")

    def add(self, entry: MistakeEntry):
        if not entry.embedding:
            entry.embedding = self._embed(entry.subject).tolist()
        self.entries.append(entry)
        self.save()

    def _embed(self, text: str):
        return self._embedder.encode(text)

    def retrieve(self, query: str, top_k: int = 3, threshold: float = 0.3) -> list[MistakeEntry]:
        """Retrieve relevant mistake notes via cosine similarity."""
        if not self.entries:
            return []

        query_emb = self._embed(query)
        scored = []
        for entry in self.entries:
            if not entry.embedding:
                continue
            entry_emb = np.array(entry.embedding)
            sim = float(np.dot(query_emb, entry_emb) / (
                np.linalg.norm(query_emb) * np.linalg.norm(entry_emb) + 1e-9
            ))
            if sim >= threshold:
                scored.append((sim, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in scored[:top_k]]

    def clear(self):
        self.entries = []
        if self.path.exists():
            self.path.unlink()

    def __len__(self):
        return len(self.entries)


# --- Prompts for the MNL pipeline ---

CLUSTER_PROMPT = """You are analyzing SQL generation failures. Given these failed attempts,
group them by the underlying mistake subject (e.g., "LEFT JOIN for finding missing records",
"HAVING vs WHERE for aggregate filters", "date arithmetic in SQLite").

For each cluster, provide a high-specificity subject label.

Failed attempts:
{failures}

Return a JSON array where each element has:
- "subject": a specific subject label
- "indices": list of failure indices (0-based) belonging to this cluster

Return ONLY valid JSON, no other text."""

GUIDANCE_PROMPT = """You are a SQL expert analyzing a cluster of similar mistakes.
The database uses this schema:

{schema}

These failures all share the subject: "{subject}"

Failed attempts:
{failures}

Extract structured guidance with these five components:

1. **corrected_examples**: Show the incorrect SQL and the corrected version for 1-2 cases
2. **correct_approach**: Step-by-step methodology to solve this type of problem correctly
3. **mistake_summary**: Root cause analysis — why the agent made this error
4. **generalizable_strategy**: Reusable pattern for avoiding this class of mistakes
5. **anti_patterns**: Specific things NOT to do, with red flags to watch for

Return a JSON object with exactly these five keys. Return ONLY valid JSON, no other text."""

MERGE_PROMPT = """You are merging new SQL guidance with existing guidance on the same subject.

Existing guidance:
{existing}

New guidance:
{new_guidance}

Synthesize both into a single, improved guidance entry. Keep the best corrected examples
from both, combine strategies, and remove duplicates.

Return a JSON object with these five keys:
- corrected_examples
- correct_approach
- mistake_summary
- generalizable_strategy
- anti_patterns

Return ONLY valid JSON, no other text."""

RETRIEVAL_CONTEXT_TEMPLATE = """LEARNED LESSONS (from previous mistakes):
The following guidance was retrieved from past failures on similar problems.
Critically evaluate whether each lesson applies to the current question.

{lessons}

Use these lessons ONLY if they are directly relevant to the current question.
If a lesson does not apply, ignore it."""


def format_failures(failures: list[dict]) -> str:
    """Format a list of failures for prompt insertion."""
    lines = []
    for i, f in enumerate(failures):
        lines.append(f"[{i}] Question: {f['question']}")
        lines.append(f"    Generated SQL: {f['generated_sql']}")
        lines.append(f"    Error: {f['error']}")
        lines.append("")
    return "\n".join(lines)


def format_lessons(entries: list[MistakeEntry]) -> str:
    """Format retrieved mistake entries for prompt injection."""
    if not entries:
        return ""
    parts = []
    for i, e in enumerate(entries, 1):
        parts.append(f"--- Lesson {i}: {e.subject} ---")
        parts.append(f"Correct approach: {e.correct_approach}")
        parts.append(f"Strategy: {e.generalizable_strategy}")
        parts.append(f"Anti-patterns: {e.anti_patterns}")
        parts.append("")
    return "\n".join(parts)
