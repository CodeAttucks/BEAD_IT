from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Iterable, Mapping
from uuid import UUID


def schedule_variance(
    baseline_finish: date,
    forecast_finish: date,
) -> int:
    return (forecast_finish - baseline_finish).days


def forecast_completion(
    percent_complete: float,
    actual_start: date,
    as_of: date,
) -> date | None:
    if percent_complete <= 0:
        return None
    if percent_complete >= 100:
        return as_of
    elapsed = max((as_of - actual_start).days, 0)
    projected_duration = elapsed * 100 / percent_complete
    from datetime import timedelta

    return actual_start + timedelta(days=round(projected_duration))


def budget_reconciliation(
    budget: Decimal,
    commitments: Decimal,
    actuals: Decimal,
    forecast_at_completion: Decimal,
) -> dict[str, Decimal]:
    remaining_commitment = max(budget - commitments - actuals, Decimal("0"))
    return {
        "budget": budget,
        "commitments": commitments,
        "actuals": actuals,
        "forecast_at_completion": forecast_at_completion,
        "remaining_commitment": remaining_commitment,
        "budget_variance": budget - forecast_at_completion,
    }


def kpi_value(
    *,
    numerator: Decimal | None,
    denominator: Decimal | None,
) -> Decimal | None:
    if numerator is None or denominator is None:
        return None
    if denominator <= 0:
        return None
    return numerator / denominator


def has_cycle(
    item_ids: Iterable[UUID],
    dependencies: Iterable[tuple[UUID, UUID]],
) -> bool:
    ids = set(item_ids)
    graph: dict[UUID, list[UUID]] = {item_id: [] for item_id in ids}
    for predecessor, successor in dependencies:
        if predecessor in ids and successor in ids:
            graph[predecessor].append(successor)

    visiting: set[UUID] = set()
    visited: set[UUID] = set()

    def visit(item_id: UUID) -> bool:
        if item_id in visiting:
            return True
        if item_id in visited:
            return False
        visiting.add(item_id)
        for successor in graph[item_id]:
            if visit(successor):
                return True
        visiting.remove(item_id)
        visited.add(item_id)
        return False

    return any(visit(item_id) for item_id in ids)


def critical_path(
    work_items: Iterable[Mapping[str, object]],
    dependencies: Iterable[tuple[UUID, UUID, int]],
) -> dict[str, object]:
    items = {item["id"]: item for item in work_items}
    successors: dict[UUID, list[tuple[UUID, int]]] = defaultdict(list)
    indegree = {item_id: 0 for item_id in items}
    for predecessor, successor, lag in dependencies:
        if predecessor not in items or successor not in items:
            continue
        successors[predecessor].append((successor, lag))
        indegree[successor] += 1

    queue = [item_id for item_id, degree in indegree.items() if degree == 0]
    earliest: dict[UUID, int] = {item_id: 0 for item_id in items}
    predecessor: dict[UUID, UUID | None] = {item_id: None for item_id in items}
    processed: list[UUID] = []
    while queue:
        item_id = queue.pop(0)
        processed.append(item_id)
        duration = int(items[item_id].get("duration_days", 0))
        for successor, lag in successors[item_id]:
            candidate = earliest[item_id] + duration + lag
            if candidate > earliest[successor]:
                earliest[successor] = candidate
                predecessor[successor] = item_id
            indegree[successor] -= 1
            if indegree[successor] == 0:
                queue.append(successor)

    if len(processed) != len(items):
        raise ValueError("Circular dependencies are not permitted")
    if not items:
        return {"duration_days": 0, "critical_path": []}

    end = max(items, key=lambda item_id: earliest[item_id] + int(items[item_id].get("duration_days", 0)))
    path: list[UUID] = []
    cursor: UUID | None = end
    while cursor is not None:
        path.append(cursor)
        cursor = predecessor[cursor]
    path.reverse()
    return {
        "duration_days": earliest[end] + int(items[end].get("duration_days", 0)),
        "critical_path": [str(item_id) for item_id in path],
    }
