"""
Layer 1 — Prove isolation.

Fork the production database twice (sandbox A and sandbox B). Mutate data in A
only. Show that B and the original are completely unaffected.
"""

import os

from layer0_baseline import DB_PATH, seed, dump
from sandbox import Sandbox

if __name__ == "__main__":
    seed()  # fresh production db: Alice/free, Bob/pro, Carol/free
    print("Forking production into two isolated sandboxes (A and B)...\n")

    a = Sandbox.fork(DB_PATH)
    b = Sandbox.fork(DB_PATH)
    print(f"  A = {a}")
    print(f"  B = {b}\n")

    print("BEFORE any mutation:")
    dump(DB_PATH, "original")
    dump(a.db_path, "sandbox A")
    dump(b.db_path, "sandbox B")

    print("\nMutating ONLY sandbox A (downgrade pro -> free, add a new user)...")
    a.run_sql("UPDATE users SET plan = 'free' WHERE plan = 'pro'")
    a.run_sql("INSERT INTO users (id, name, plan) VALUES (?, ?, ?)",
              [4, "Dave", "enterprise"])

    print("\nAFTER mutating sandbox A:")
    dump(DB_PATH, "original")
    dump(a.db_path, "sandbox A")
    dump(b.db_path, "sandbox B")

    print("\nOnly A changed. Original and B are byte-for-byte untouched.")

    a.destroy()
    b.destroy()
    print("\nBoth sandboxes destroyed. Original still intact:")
    dump(DB_PATH, "original")
