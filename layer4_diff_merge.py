"""
Layer 4 — diff and validated merge.

diff(sandbox, parent_path)  -> what schema/row-count changed vs the parent.
merge(sandbox, parent_path) -> apply the sandbox back to the parent, but ONLY
                               if a basic validation check passes.

Merge here is a whole-database replace: a validated sandbox file is copied over
the parent. That keeps the demo simple; a real system would replay only the
diff and resolve conflicts (noted in the project summary).
"""

import shutil
import sqlite3

from layer0_baseline import DB_PATH, seed, dump
from sandbox import Sandbox


def _schema(db_path):
    """Return {table_name: [column, ...]} for all user tables in a db."""
    con = sqlite3.connect(db_path)
    tables = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%'")]
    schema = {}
    for t in tables:
        schema[t] = [row[1] for row in con.execute(f"PRAGMA table_info({t})")]
    con.close()
    return schema


def _row_counts(db_path, tables):
    con = sqlite3.connect(db_path)
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in tables}
    con.close()
    return counts


def diff(sandbox, parent_path):
    """Report schema and row-count differences between a sandbox and parent.

    Args:
        sandbox: a Sandbox instance.
        parent_path: path to the parent database it was forked from.

    Returns:
        A dict per table with added_columns, removed_columns, parent_rows,
        sandbox_rows, and row_delta (sandbox_rows - parent_rows).
    """
    parent_schema = _schema(parent_path)
    sbx_schema = _schema(sandbox.db_path)
    all_tables = set(parent_schema) | set(sbx_schema)

    report = {}
    for t in sorted(all_tables):
        p_cols = parent_schema.get(t, [])
        s_cols = sbx_schema.get(t, [])
        p_count = _row_counts(parent_path, [t]).get(t, 0) if t in parent_schema else 0
        s_count = _row_counts(sandbox.db_path, [t]).get(t, 0) if t in sbx_schema else 0
        report[t] = {
            "added_columns": [c for c in s_cols if c not in p_cols],
            "removed_columns": [c for c in p_cols if c not in s_cols],
            "parent_rows": p_count,
            "sandbox_rows": s_count,
            "row_delta": s_count - p_count,
        }
    return report


def validate(diff_report):
    """Apply merge-safety rules to a diff. Returns (ok, [reasons])."""
    reasons = []
    for table, d in diff_report.items():
        if d["removed_columns"]:
            reasons.append(
                f"{table}: destructive column drop {d['removed_columns']}")
        if d["row_delta"] < 0:
            reasons.append(
                f"{table}: {-d['row_delta']} row(s) lost "
                f"({d['parent_rows']} -> {d['sandbox_rows']})")
    return (len(reasons) == 0, reasons)


def merge(sandbox, parent_path):
    """Merge a sandbox back into its parent, gated on validation.

    Args:
        sandbox: a Sandbox instance to merge.
        parent_path: path to the parent database to write into.

    Returns:
        A dict: {"merged": bool, "reasons": [...], "diff": <diff report>}.
        If validation fails, the parent is left untouched and merged is False.
    """
    report = diff(sandbox, parent_path)
    ok, reasons = validate(report)
    if ok:
        shutil.copyfile(sandbox.db_path, parent_path)  # validated whole-db swap
    return {"merged": ok, "reasons": reasons, "diff": report}


if __name__ == "__main__":
    seed()
    print("Original users:")
    dump(DB_PATH, "original")

    # --- Sandbox GOOD: add a column + backfill (no rows lost, no drops) ---
    good = Sandbox.fork(DB_PATH)
    good.run_sql("ALTER TABLE users ADD COLUMN loyalty_points INTEGER DEFAULT 0")
    good.run_sql("UPDATE users SET loyalty_points = 100")

    print("\n--- GOOD sandbox diff ---")
    print(diff(good, DB_PATH)["users"])
    result = merge(good, DB_PATH)
    print(f"merge -> merged={result['merged']} reasons={result['reasons']}")
    dump(DB_PATH, "original after good merge")
    good.destroy()

    # --- Sandbox BAD: deletes rows (validation must reject) ---
    bad = Sandbox.fork(DB_PATH)
    bad.run_sql("DELETE FROM users WHERE plan = 'free'")

    print("\n--- BAD sandbox diff ---")
    print(diff(bad, DB_PATH)["users"])
    result = merge(bad, DB_PATH)
    print(f"merge -> merged={result['merged']} reasons={result['reasons']}")
    dump(DB_PATH, "original after rejected merge")
    bad.destroy()

    print("\nGood change was applied; destructive change was rejected and the "
          "original kept its rows.")
