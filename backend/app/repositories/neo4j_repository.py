"""Neo4j repository: driver lifecycle, retry, batched UNWIND writes, reads. (Inc 5 fleshes out.)"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TypeVar

from app.core.config import get_settings
from app.core.exceptions import Neo4jUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


class Neo4jRepository:
    """Thin wrapper over the Neo4j Python driver with retry + batching."""

    def __init__(self) -> None:
        s = get_settings()
        self._uri = s.neo4j_uri
        self._user = s.neo4j_user
        self._password = s.neo4j_password
        self._database = s.neo4j_database
        self._max_retry = s.neo4j_max_retry
        self._batch_size = s.neo4j_batch_size
        self._driver = None  # type: ignore[assignment]

    def _connect(self):
        if self._driver is None:
            try:
                from neo4j import GraphDatabase

                self._driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))  # type: ignore[assignment]
            except Exception as exc:
                raise Neo4jUnavailableError("Failed to create Neo4j driver", detail=str(exc)) from exc
        return self._driver

    def verify_connectivity(self) -> bool:
        try:
            driver = self._connect()
            driver.verify_connectivity()
            return True
        except Exception:  # noqa: BLE001
            return False

    def diagnose_connection(self) -> dict[str, object]:
        """Safe diagnostic type only; never return raw driver output, URI credentials, or secrets."""
        try:
            driver = self._connect()
            driver.verify_connectivity()
            return {"reachable": True, "error_type": None, "message": "Neo4j connectivity verified"}
        except Exception as exc:  # noqa: BLE001 - return classification, not raw connection output
            root = exc.__cause__ or exc
            return {"reachable": False, "error_type": root.__class__.__name__, "message": "Neo4j connectivity check failed"}

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()  # type: ignore[union-attr]
            self._driver = None  # type: ignore[assignment]

    def __enter__(self) -> Neo4jRepository:
        self._connect()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def run(self, query: str, parameters: dict | None = None, *, database: str | None = None) -> list[dict]:
        """Run a read/write query with retry on transient failures. Returns list of records."""
        from neo4j.exceptions import (
            Neo4jError,
            ServiceUnavailable,
            SessionExpired,
            TransientError,
        )

        driver = self._connect()
        last_exc: Exception | None = None
        for attempt in range(self._max_retry):
            try:
                with driver.session(database=database or self._database) as session:
                    result = session.run(query, parameters or {})
                    return [dict(r) for r in result]
            except (ServiceUnavailable, SessionExpired, TransientError) as exc:
                last_exc = exc
                logger.warning("Transient Neo4j error (attempt %d/%d): %s", attempt + 1, self._max_retry, exc)
            except Neo4jError as exc:
                raise Neo4jUnavailableError("Cypher execution failed", detail=str(exc)) from exc
        raise Neo4jUnavailableError(
            f"Neo4j unavailable after {self._max_retry} attempts", detail=str(last_exc)
        )

    def run_write(self, query: str, parameters: dict | None = None) -> None:
        """Execute a write inside a transaction with retry."""
        from neo4j.exceptions import (
            Neo4jError,
            ServiceUnavailable,
            SessionExpired,
            TransientError,
        )

        driver = self._connect()
        last_exc: Exception | None = None
        for attempt in range(self._max_retry):
            try:
                with driver.session(database=self._database) as session:
                    session.execute_write(lambda tx: tx.run(query, parameters or {}).consume())
                return
            except (ServiceUnavailable, SessionExpired, TransientError) as exc:
                last_exc = exc
                logger.warning("Transient Neo4j write error (attempt %d/%d): %s", attempt + 1, self._max_retry, exc)
            except Neo4jError as exc:
                raise Neo4jUnavailableError("Cypher write failed", detail=str(exc)) from exc
        raise Neo4jUnavailableError(
            f"Neo4j write unavailable after {self._max_retry} attempts", detail=str(last_exc)
        )

    def batched_write(self, query: str, rows: Iterable[dict], *, batch_size: int | None = None,
                      key: str = "rows", on_batch: Callable[[int, int], None] | None = None) -> int:
        """UNWIND-batch insertion inside transactions. `query` references `$key`. Returns row count."""
        bs = batch_size or self._batch_size
        batch: list[dict] = []
        total = 0
        for row in rows:
            batch.append(row)
            if len(batch) >= bs:
                self.run_write(query, {key: batch})
                total += len(batch)
                if on_batch:
                    on_batch(total, len(batch))
                batch = []
        if batch:
            self.run_write(query, {key: batch})
            total += len(batch)
            if on_batch:
                on_batch(total, len(batch))
        return total

    def scalar(self, query: str, parameters: dict | None = None, field: str | None = None):
        rows = self.run(query, parameters)
        if not rows:
            return None
        row = rows[0]
        if field is not None:
            return row.get(field)
        return next(iter(row.values()))
