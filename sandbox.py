"""
The Sandbox layer for the database-sandbox demo.

Core idea: SQLite stores a whole database in a single file, so an isolated,
disposable copy of a database is just a *file copy*. An agent never touches the
real database directly; it forks a sandbox, runs SQL against the copy, and
throws the copy away when done. Production is never at risk.
"""

import os
import shutil
import sqlite3
import uuid


# Where sandbox copies live. Kept separate from the real database file.
SANDBOX_DIR = os.path.join(os.path.dirname(__file__), "_sandboxes")


class Sandbox:
    """An isolated, disposable copy of a SQLite database.

    A Sandbox owns one copied database file. SQL run through it affects only
    that copy. Create instances with `Sandbox.fork(parent_db_path)` rather than
    constructing directly.

    Attributes:
        id: A unique identifier for this sandbox (e.g. "sbx-1a2b3c4d").
        db_path: Absolute path to this sandbox's private database file.
        parent_path: Path of the database this sandbox was forked from.
    """

    def __init__(self, sandbox_id, db_path, parent_path):
        self.id = sandbox_id
        self.db_path = db_path
        self.parent_path = parent_path

    @classmethod
    def fork(cls, parent_db_path):
        """Create a new isolated sandbox by copying an existing database file.

        Args:
            parent_db_path: Path to the database file to copy (the "parent",
                usually production or another sandbox).

        Returns:
            A new Sandbox whose db_path is an independent copy of the parent.
            Mutations through this sandbox never affect the parent.
        """
        os.makedirs(SANDBOX_DIR, exist_ok=True)
        sandbox_id = "sbx-" + uuid.uuid4().hex[:8]
        db_path = os.path.join(SANDBOX_DIR, f"{sandbox_id}.db")
        shutil.copyfile(parent_db_path, db_path)  # the "fork": a plain file copy
        return cls(sandbox_id, db_path, parent_db_path)

    def run_sql(self, sql, params=None):
        """Run a single SQL statement against this sandbox's private copy.

        Args:
            sql: One SQL statement (e.g. SELECT, INSERT, UPDATE, ALTER TABLE).
            params: Optional sequence of bind parameters for the statement.

        Returns:
            For statements that return rows (SELECT), a list of result rows.
            For other statements, an empty list. Changes are committed
            immediately to this sandbox's file only.
        """
        con = sqlite3.connect(self.db_path)
        try:
            cur = con.execute(sql, params or [])
            rows = cur.fetchall() if cur.description else []
            con.commit()
            return rows
        finally:
            con.close()

    def destroy(self):
        """Delete this sandbox's database file. The sandbox is unusable after.

        Returns:
            True if a file was deleted, False if there was nothing to delete.
        """
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
            return True
        return False

    def __repr__(self):
        return f"<Sandbox {self.id} db={os.path.basename(self.db_path)}>"
