"""
Strands tools for the SQL generation agent.
"""

import sqlite3
from strands import tool

_CONNECTION: sqlite3.Connection | None = None
last_sql: str = ""
last_result: str = ""


def setup_database(schema: str, seed_data: str) -> sqlite3.Connection:
    """Initialize an in-memory SQLite database with schema and seed data."""
    global _CONNECTION
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    for stmt in schema.strip().split(";"):
        if stmt.strip():
            conn.execute(stmt)
    for stmt in seed_data.strip().split(";"):
        if stmt.strip():
            conn.execute(stmt)
    conn.commit()
    _CONNECTION = conn
    return conn


@tool
def execute_sql(query: str) -> str:
    """Execute a SQL query against the hotel booking database and return results.

    Args:
        query: A valid SQLite SQL query to execute.

    Returns:
        The query results as formatted text, or an error message.
    """
    global last_sql, last_result
    last_sql = query

    if _CONNECTION is None:
        return "ERROR: Database not initialized."
    try:
        cursor = _CONNECTION.execute(query)
        columns = [d[0] for d in cursor.description] if cursor.description else []
        rows = cursor.fetchall()
        if not rows:
            result = f"Columns: {columns}. No rows returned."
        else:
            lines = [" | ".join(columns)]
            for row in rows:
                lines.append(" | ".join(str(v) for v in row))
            result = f"({len(rows)} rows):\n" + "\n".join(lines)
        last_result = result
        return result
    except Exception as e:
        last_result = f"SQL ERROR: {e}"
        return last_result
