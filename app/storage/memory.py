"""In-memory store for tests and ephemeral deployments."""

from __future__ import annotations

from copy import deepcopy


class InMemoryRunStore:
    def __init__(self) -> None:
        self._records: dict[str, dict] = {}

    def save(self, record: dict) -> None:
        self._records[str(record["run_id"])] = deepcopy(record)

    def get(self, run_id: str) -> dict | None:
        record = self._records.get(run_id)
        return deepcopy(record) if record else None

    def list_runs(self, limit: int = 20, owner: str | None = None) -> list[dict]:
        records = sorted(
            self._records.values(),
            key=lambda item: item.get("created_at", ""),
            reverse=True,
        )
        if owner is not None:
            records = [item for item in records if item.get("owner") == owner]
        return deepcopy(records[: max(1, min(int(limit), 100))])

    def count_runs(self, owner: str, since: str) -> int:
        return sum(
            1
            for record in self._records.values()
            if record.get("owner") == owner
            and str(record.get("created_at") or "") >= since
        )

    def close(self) -> None:
        return None