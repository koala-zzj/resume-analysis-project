"""Persistence contracts."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunStore(Protocol):
    def save(self, record: dict) -> None: ...

    def get(self, run_id: str) -> dict | None: ...

    def list_runs(self, limit: int = 20, owner: str | None = None) -> list[dict]: ...

    def count_runs(self, owner: str, since: str) -> int: ...

    def close(self) -> None: ...