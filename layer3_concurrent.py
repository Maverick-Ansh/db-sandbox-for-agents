"""
Layer 3 — Two concurrent agents, each in its own sandbox.

Two threads each independently fork the production db, then make CONFLICTING
schema changes at the same time:
  - Agent 1 adds a `loyalty_points` column and backfills it.
  - Agent 2 adds a `churn_risk` column and backfills it.

Because each sandbox is a separate file, the changes can never collide. We
prove neither sandbox saw the other's column, and the original saw neither.
"""

import threading

from layer0_baseline import DB_PATH, seed
from sandbox import Sandbox


def columns(db_path):
    """Return the column names of the users table in the given db."""
    con = __import__("sqlite3").connect(db_path)
    cols = [row[1] for row in con.execute("PRAGMA table_info(users)")]
    con.close()
    return cols


def agent_work(name, new_column, backfill_value, results):
    """One agent: fork, alter schema, backfill, record what it sees."""
    sbx = Sandbox.fork(DB_PATH)
    sbx.run_sql(f"ALTER TABLE users ADD COLUMN {new_column} INTEGER")
    sbx.run_sql(f"UPDATE users SET {new_column} = ?", [backfill_value])
    rows = sbx.run_sql("SELECT * FROM users ORDER BY id")
    results[name] = {
        "sandbox_id": sbx.id,
        "columns": columns(sbx.db_path),
        "rows": rows,
        "_sbx": sbx,
    }


if __name__ == "__main__":
    seed()
    print("Original columns:", columns(DB_PATH), "\n")

    results = {}
    t1 = threading.Thread(target=agent_work,
                          args=("agent1", "loyalty_points", 100, results))
    t2 = threading.Thread(target=agent_work,
                          args=("agent2", "churn_risk", 1, results))

    print("Launching two agents concurrently...\n")
    t1.start(); t2.start()
    t1.join(); t2.join()

    for name in ("agent1", "agent2"):
        r = results[name]
        print(f"{name} ({r['sandbox_id']}):")
        print(f"  columns: {r['columns']}")
        print(f"  rows:    {r['rows']}")

    print("\nProof of isolation under concurrency:")
    print("  original columns  :", columns(DB_PATH))
    print("  agent1 has churn? :", "churn_risk" in results["agent1"]["columns"])
    print("  agent2 has loyalty?:", "loyalty_points" in results["agent2"]["columns"])

    for name in ("agent1", "agent2"):
        results[name]["_sbx"].destroy()
    print("\nSandboxes destroyed; original unchanged:", columns(DB_PATH))
