"""DML session correction; preserve the recovery-pinned original adapter bytes."""

import time

from adapters.demo_population_odbc import Odbc as OriginalOdbc
from demo_population import DemoError, require


ENTRY_VARIABLES = """DECLARE @entry_count int = @@TRANCOUNT;
DECLARE @entry_state smallint = XACT_STATE();
"""
# Idle probes run in autocommit mode: Driver 18 manual execution can open a
# transaction before even DECLARE runs. Capture state before the SELECT too.
ENTRY_SQL = ENTRY_VARIABLES + """SELECT
    @entry_count AS transaction_count, @entry_state AS transaction_state,
    @@LOCK_TIMEOUT AS lock_timeout_ms,
    CASE WHEN (@@OPTIONS & 16384)=16384 THEN 1 ELSE 0 END AS xact_abort,
    CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS implicit_transactions"""
TRANSACTION_SQL = ENTRY_VARIABLES + """SELECT
    @entry_count AS transaction_count, @entry_state AS transaction_state,
    @@LOCK_TIMEOUT AS lock_timeout_ms,
    CASE WHEN (@@OPTIONS & 16384)=16384 THEN 1 ELSE 0 END AS xact_abort,
    CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS implicit_transactions,
    transaction_isolation_level AS isolation_level
FROM sys.dm_exec_sessions WHERE session_id=@@SPID"""


class Odbc(OriginalOdbc):
    def __init__(self, profile, token, *, autocommit, deadline, connector=None):
        require(type(autocommit) is bool, "transaction-unsupported")
        self.import_session = not autocommit
        # A requested import is manual only during its owned transaction.
        # Initial controls and idle checks must not themselves start one.
        super().__init__(profile, token, autocommit=True, deadline=deadline,
                         connector=connector)

    def begin(self):
        require(self.import_session and self.connection.autocommit is True,
                "transaction-unsupported")
        try:
            self.execute("SET XACT_ABORT ON")
            self.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            entry = self.query(ENTRY_SQL, (), 1)
            require(entry == [{
                "transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
                "xact_abort": 1, "implicit_transactions": 0,
            }], "transaction-unsupported")
            # No manual-mode probe or explicit BEGIN before locking: the driver
            # starts its one transaction as part of executing the locking read.
            self.connection.autocommit = False
            require(self.connection.autocommit is False, "transaction-unsupported")
            self.query(
                "SELECT extension_id FROM ontology_i2.DemoExtension WITH (UPDLOCK,HOLDLOCK)",
                (), 1)
            self.query(
                "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)",
                (), 2)
            settings = self.query(TRANSACTION_SQL, (), 1)
            # ODBC manual completion does not require T-SQL IMPLICIT_TRANSACTIONS
            # ON: this Driver 18 path owns one transaction with that option OFF.
            require(settings == [{
                "transaction_count": 1, "transaction_state": 1, "lock_timeout_ms": 15000,
                "xact_abort": 1, "implicit_transactions": 0, "isolation_level": 4,
            }], "transaction-unsupported")
            self.transaction_deadline = min(self.deadline, time.monotonic() + 60)
        except DemoError:
            raise
        except Exception:
            raise DemoError("transaction-unsupported") from None

    def rollback(self):
        self.connection.rollback()
        # Only a returned completion call admits the mode switch. There must be
        # no intervening manual-mode SQL, which would reopen a transaction.
        self._confirm_closed("rollback-unconfirmed")

    def commit(self):
        self.budget()
        require(self.connection.autocommit is False, "transaction-unsupported")
        require(time.monotonic() < self.transaction_deadline, "timeout")
        self.connection.commit()
        # A raised/lost acknowledgement never reaches the switch or probe.
        self._confirm_closed("commit-unknown")

    def _confirm_closed(self, code):
        self.connection.autocommit = True
        require(self.connection.autocommit is True, code)
        result = self.query(ENTRY_SQL, (), 1)
        require(len(result) == 1 and result[0]["transaction_count"] == 0
                and result[0]["transaction_state"] == 0
                and result[0]["implicit_transactions"] == 0, code)
