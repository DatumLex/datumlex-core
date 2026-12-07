"""Administrative test cleanup must not weaken the actual history guards."""

from importlib import import_module

from django.db import DatabaseError, connection, transaction

from tests.snapshot_helpers import SnapshotTestCase


class SnapshotHistoryGuardTests(SnapshotTestCase):
    def test_history_guards_remain_active_during_transactional_tests(self):
        tables = import_module("src.db.migrations.0011_nlp_history_guards").TABLES
        with connection.cursor() as cursor:
            if connection.vendor == "postgresql":
                cursor.execute("SELECT tgname, tgenabled FROM pg_trigger WHERE tgname IN ('nlp_no_truncate', 'nlp_no_change')")
                guards = cursor.fetchall()
                self.assertEqual(len(guards), len(tables) * 2)
                self.assertTrue(all(enabled == "O" for _, enabled in guards))
            else:
                cursor.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
                guards = {name for name, in cursor.fetchall()}
                self.assertTrue(all(f"{table}_{action}" in guards for table in tables for action in ("update", "delete")))
        if connection.vendor == "postgresql":
            with self.assertRaisesRegex(DatabaseError, "NLP history is append-only"), transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("TRUNCATE warehouse_nlpdocument CASCADE")
