"""Persistence contracts."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunStore(Protocol):
    def save(self, record: dict) -> None: ...

    def get(self, run_id: str) -> dict | None: ...

    def list_runs(self, limit: int = 20) -> list[dict]: ...

    def close(self) -> None: ...