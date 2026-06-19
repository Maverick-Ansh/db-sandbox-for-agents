"""
Agent demo: Claude Code acting as the agent, calling the Sandbox tools.

Task: enrich users with loyalty + churn data, verify, merge safely, and prove
a destructive sibling sandbox is rejected before it can reach production.
"""

from layer0_baseline import DB_PATH, seed, dump
from layer4_diff_merge import diff, merge
from sandbox import Sandbox


def cols(sbx):
    # Use run_sql so the connection is opened and CLOSED for us. (A leaked,
    # still-open connection here would lock the file and break destroy() on
    # Windows -- which is exactly the bug the first run hit.)
    return [r[1] for r in sbx.run_sql("PRAGMA table_info(users)")]


seed()
print("=" * 64)
print("PRODUCTION BEFORE THE AGENT TOUCHES ANYTHING")
dump(DB_PATH, "main.db")
print("=" * 64)

# 1. Fork: never work on production directly.
a = Sandbox.fork(DB_PATH)
print(f"\n[1] fork(main.db) -> {a.id}  (private copy at {a.db_path.split(chr(92))[-1]})")

# 2. Add loyalty_points column.
a.run_sql("ALTER TABLE users ADD COLUMN loyalty_points INTEGER DEFAULT 0")
print(f"[2] ALTER add loyalty_points -> columns now {cols(a)}")

# 3. Backfill loyalty by plan (pro/enterprise reward more).
a.run_sql("UPDATE users SET loyalty_points = CASE plan "
          "WHEN 'pro' THEN 500 WHEN 'enterprise' THEN 1000 ELSE 50 END")
print("[3] backfill loyalty_points by plan")

# 4. Add churn_risk column.
a.run_sql("ALTER TABLE users ADD COLUMN churn_risk TEXT")
print(f"[4] ALTER add churn_risk -> columns now {cols(a)}")

# 5. Backfill churn_risk: free users flagged higher risk.
a.run_sql("UPDATE users SET churn_risk = "
          "CASE WHEN plan = 'free' THEN 'high' ELSE 'low' END")
print("[5] backfill churn_risk by plan")

# 6. Insert a new enterprise signup.
a.run_sql("INSERT INTO users (id, name, plan, loyalty_points, churn_risk) "
          "VALUES (?, ?, ?, ?, ?)", [4, "Dave", "enterprise", 1000, "low"])
print("[6] INSERT new user Dave (enterprise)")

# 7. Read back to verify my own work before proposing a merge.
rows = a.run_sql("SELECT id, name, plan, loyalty_points, churn_risk "
                 "FROM users ORDER BY id")
print("[7] verify sandbox A contents:")
for r in rows:
    print("      ", r)

# 8. Diff against production so the change is reviewable.
print("\n[8] diff(A, main.db):")
print("      ", diff(a, DB_PATH)["users"])

# 9. Merge A back — gated on validation (added cols + Dave => no rows lost).
res = merge(a, DB_PATH)
print(f"\n[9] merge(A, main.db) -> merged={res['merged']} reasons={res['reasons']}")
print("    PRODUCTION AFTER ACCEPTED MERGE:")
print("      ", __import__("sqlite3").connect(DB_PATH)
      .execute("SELECT id, name, plan, loyalty_points, churn_risk "
               "FROM users ORDER BY id").fetchall())

# 10. Sibling sandbox B does something destructive -> must be rejected.
print("\n[10] sibling sandbox B attempts a destructive change:")
b = Sandbox.fork(DB_PATH)
b.run_sql("DELETE FROM users WHERE churn_risk = 'high'")
print("      diff(B, main.db):", diff(b, DB_PATH)["users"])
res_b = merge(b, DB_PATH)
print(f"      merge(B, main.db) -> merged={res_b['merged']} reasons={res_b['reasons']}")

# Clean up both sandboxes.
a.destroy(); b.destroy()
print("\n      destroy() called on A and B.")
print("\nPRODUCTION FINAL (good merge kept, destructive change blocked):")
print("   ", __import__("sqlite3").connect(DB_PATH)
      .execute("SELECT id, name, plan, loyalty_points, churn_risk "
               "FROM users ORDER BY id").fetchall())
