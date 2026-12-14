import asyncio

from fastapi.testclient import TestClient

from bead_api.api import app
from bead_api.request_limits import MAX_REQUEST_BODY_BYTES


def test_oversized_declared_body_is_rejected_before_authentication():
    body = b'{"ignored":"' + b"x" * MAX_REQUEST_BODY_BYTES + b'"}'

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/projects",
            content=body,
            headers={"content-type": "application/json"},
        )

    assert response.status_code == 413
    assert response.json() == {"detail": "Request body too large"}


def test_oversized_streamed_body_is_rejected_without_content_length():
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/projects",
        "raw_path": b"/api/v1/projects",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "client": ("testclient", 123),
        "server": ("testserver", 80),
        "root_path": "",
    }
    request_messages = iter(
        [
            {
                "type": "http.request",
                "body": b" " * MAX_REQUEST_BODY_BYTES,
                "more_body": True,
            },
            {"type": "http.request", "body": b"x", "more_body": True},
        ]
    )
    response_messages = []

    async def receive():
        return next(request_messages)

    async def send(message):
        response_messages.append(message)

    asyncio.run(app(scope, receive, send))

    start = next(
        message
        for message in response_messages
        if message["type"] == "http.response.start"
    )
    body = b"".join(
        message.get("body", b"")
        for message in response_messages
        if message["type"] == "http.response.body"
    )
    assert start["status"] == 413
    assert b"Request body too large" in body
