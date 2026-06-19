"""
Layer 0 — Baseline: a single SQLite database, no sandboxing.

This is the "production database" with nothing protecting it. An agent (or any
script) connects directly to the one real file and runs SQL against it. Any
mutation is immediate and irreversible. This is what we are protecting against.
"""

import os
import sqlite3

# The one and only real database file. Everything talks to this directly.
DB_PATH = os.path.join(os.path.dirname(__file__), "main.db")


def seed():
    """Create main.db fresh with a tiny `users` table and a few rows."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    con = sqlite3.connect(DB_PATH)
    con.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, plan TEXT)"
    )
    con.executemany(
        "INSERT INTO users (id, name, plan) VALUES (?, ?, ?)",
        [
            (1, "Alice", "free"),
            (2, "Bob", "pro"),
            (3, "Carol", "free"),
        ],
    )
    con.commit()
    con.close()


def dump(db_path, label):
    """Print every row of the users table for the given db file."""
    con = sqlite3.connect(db_path)
    rows = con.execute("SELECT id, name, plan FROM users ORDER BY id").fetchall()
    con.close()
    print(f"  [{label}] {rows}")


if __name__ == "__main__":
    seed()
    print("Baseline database seeded.")
    dump(DB_PATH, "main.db (before)")

    # An agent runs a query directly against production. Notice: no safety net.
    print("\nAgent runs a destructive UPDATE directly on production:")
    con = sqlite3.connect(DB_PATH)
    con.execute("UPDATE users SET plan = 'free' WHERE plan = 'pro'")
    con.commit()
    con.close()

    dump(DB_PATH, "main.db (after)")
    print("\nBob was silently downgraded. There is no undo. This is the risk.")
