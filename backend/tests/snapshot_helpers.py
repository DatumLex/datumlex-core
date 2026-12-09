"""Real request transaction boundaries for repeatable-read export tests."""

from importlib import import_module

from django.db import connection
from django.test import TestCase, TransactionTestCase


class SnapshotTestCase(TransactionTestCase if connection.vendor == "postgresql" else TestCase):
    """Commit fixtures before a request sets its PostgreSQL isolation level.

    Django TestCase wraps fixture writes and the request in the same transaction.
    PostgreSQL correctly rejects changing that transaction's isolation level after
    any query. TransactionTestCase preserves the actual production boundary.
    """

    def _fixture_teardown(self):
        if connection.vendor != "postgresql":
            return super()._fixture_teardown()
        name = connection.settings_dict["NAME"]
        if not name.startswith("test_datumlex_"):
            raise RuntimeError("Refusing administrative fixture cleanup outside a disposable DatumLex test database")
        tables = import_module("src.db.migrations.0011_nlp_history_guards").TABLES
        # Match the existing PostgreSQL fixture cleanup. Mutation/revision guards
        # stay active during tests; only administrative TRUNCATE during flush is allowed.
        try:
            with connection.cursor() as cursor:
                for table in tables:
                    cursor.execute(f"ALTER TABLE {table} DISABLE TRIGGER nlp_no_truncate")
            super()._fixture_teardown()
        finally:
            with connection.cursor() as cursor:
                for table in tables:
                    cursor.execute(f"ALTER TABLE {table} ENABLE TRIGGER nlp_no_truncate")
