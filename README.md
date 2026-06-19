# Database Sandboxes for Agents — Learning Demo

A minimal, readable demo of **isolated, forkable, disposable database
environments** that an AI agent can use to safely run queries and migrations.
SQLite is the backing store, so a "fork" is literally a file copy — the core
concepts stay visible with no infrastructure.

## Why this exists

An agent given direct access to a production database can do irreversible
damage with a single bad statement (see `layer0_baseline.py`). Instead, the
agent works against a **sandbox**: a private copy it can mutate freely and
throw away. Good changes can later be reviewed and merged back.

## The agent's tools

The agent interacts with exactly one class, `Sandbox` (see `sandbox.py`), plus
two top-level helpers in `layer4_diff_merge.py`. There is **no LLM API call
anywhere** — these are plain Python methods an agent reads and calls directly.

| Tool | Signature | Takes | Returns / Effect |
|------|-----------|-------|------------------|
| `Sandbox.fork` | `Sandbox.fork(parent_db_path) -> Sandbox` | Path to a database file (production or another sandbox) | A new `Sandbox` with its own isolated copy. Mutations never touch the parent. |
| `sandbox.run_sql` | `sandbox.run_sql(sql, params=None) -> list` | One SQL statement; optional bind params | Result rows for `SELECT`, else `[]`. Commits to the sandbox's file only. |
| `sandbox.destroy` | `sandbox.destroy() -> bool` | nothing | Deletes the sandbox file. `True` if removed. Sandbox is unusable after. |
| `diff` | `diff(sandbox, parent_path) -> dict` | A sandbox and its parent db path | Schema + row-count differences between sandbox and parent. |
| `merge` | `merge(sandbox, parent_path) -> dict` | A sandbox and its parent db path | Applies sandbox changes to the parent **only if** validation passes; otherwise rejects. |

### Sandbox handle attributes

- `sandbox.id` — unique id, e.g. `sbx-1a2b3c4d`
- `sandbox.db_path` — path to this sandbox's private database file
- `sandbox.parent_path` — path of the database it was forked from

## Typical agent workflow

```python
from sandbox import Sandbox
from layer4_diff_merge import diff, merge

sbx = Sandbox.fork("main.db")          # 1. get a private copy
sbx.run_sql("ALTER TABLE users ADD COLUMN loyalty_points INTEGER DEFAULT 0")
sbx.run_sql("UPDATE users SET loyalty_points = 100")
print(diff(sbx, "main.db"))            # 2. inspect what changed
merge(sbx, "main.db")                  # 3. merge back if it validates
sbx.destroy()                          # 4. clean up
```

## Layers

- `layer0_baseline.py` — one db, no protection; shows the risk.
- `layer1_isolation.py` — `fork`/`run_sql`/`destroy`; proves isolation.
- `layer3_concurrent.py` — two threaded agents fork independently.
- `layer4_diff_merge.py` — `diff` + validated `merge`.
