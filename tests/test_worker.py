"""Unit regression tests for the durable advisory worker."""

from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

import pytest

from bead_api.models import AuditEvent, Recommendation
from bead_api.worker import process_one, retry_delay


class Result:
    def __init__(self, row=None, rows=None):
        self.row = row
        self.rows = rows or []

    def first(self):
        return self.row

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, task):
        self.task = task
        self.calls = []
        self.added = []
        self.completed_update = None
        self.retry_update = None

    def execute(self, statement, params=None):
        sql = str(statement)
        self.calls.append((sql, params or {}))
        if "FROM agent_tasks" in sql and "SELECT id" in sql:
            return Result(row=self.task)
        if "FROM grant_records" in sql:
            return Result(rows=[])
        if "SET completed=true" in sql:
            self.completed_update = params
            return Result()
        if "SET attempts=:attempt" in sql:
            self.retry_update = params
            return Result()
        return Result()

    def begin_nested(self):
        return nullcontext()

    def add(self, item):
        self.added.append(item)

    def flush(self):
        for item in self.added:
            if isinstance(item, Recommendation) and item.id is None:
                item.id = uuid4()


def task(kind="executive", attempts=0):
    return SimpleNamespace(
        id=uuid4(),
        project_id=uuid4(),
        kind=kind,
        created_by="synthetic-program-manager",
        attempts=attempts,
    )


@pytest.mark.parametrize(
    ("attempt", "expected"),
    [(1, 5), (2, 10), (3, 20)],
)
def test_retry_delay_is_bounded_exponential(attempt, expected):
    assert retry_delay(attempt) == expected


@pytest.mark.parametrize("attempt", [0, 4, -1])
def test_retry_delay_rejects_out_of_range_attempts(attempt):
    with pytest.raises(ValueError):
        retry_delay(attempt)


def test_process_one_returns_false_when_queue_is_empty():
    session = FakeSession(task=None)

    assert process_one(session, uuid4()) is False
    assert session.added == []
    assert session.completed_update is None
    assert session.retry_update is None


def test_process_one_creates_pending_recommendation_and_completion_audit():
    queued = task()
    session = FakeSession(queued)

    assert process_one(session, uuid4()) is True

    recommendation = next(item for item in session.added if isinstance(item, Recommendation))
    completion = next(
        item for item in session.added
        if isinstance(item, AuditEvent) and item.action == "task.completed"
    )
    assert recommendation.status == "pending"
    assert recommendation.proposed_by == queued.created_by
    assert recommendation.id is not None
    assert completion.resource_id == queued.id
    assert completion.details["recommendation_id"] == str(recommendation.id)
    assert session.completed_update["rec"] == recommendation.id


def test_process_one_retries_unknown_agent_and_records_retry_audit():
    queued = task(kind="not-an-agent")
    session = FakeSession(queued)

    assert process_one(session, uuid4()) is True

    retry_event = next(
        item for item in session.added
        if isinstance(item, AuditEvent) and item.action == "task.retry"
    )
    assert session.retry_update["attempt"] == 1
    assert session.retry_update["delay"] == 5
    assert retry_event.resource_id == queued.id
    assert retry_event.details["attempt"] == 1


def test_process_one_marks_final_failure_at_retry_limit():
    queued = task(kind="not-an-agent", attempts=2)
    session = FakeSession(queued)

    assert process_one(session, uuid4()) is True

    failure_event = next(
        item for item in session.added
        if isinstance(item, AuditEvent) and item.action == "task.failed"
    )
    assert session.retry_update["attempt"] == 3
    assert session.retry_update["delay"] == 20
    assert failure_event.details["attempt"] == 3
