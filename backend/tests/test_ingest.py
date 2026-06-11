import sys
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.schemas.email import EmailIngestRequest
from pydantic import ValidationError
import pytest


def test_valid_email():
    payload = EmailIngestRequest(
        message_id="msg-test-1",
        thread_id="thread-test-1",
        sender="test@example.com",
        subject="Hello",
        body="This is a test email",
        timestamp=datetime.now(timezone.utc),
    )
    assert payload.message_id == "msg-test-1"
    assert payload.sender == "test@example.com"


def test_clean_body_whitespace():
    payload = EmailIngestRequest(
        message_id="msg-test-2",
        thread_id="thread-test-2",
        sender="test@example.com",
        subject="Spaces",
        body="   Hello World   ",
        timestamp=datetime.now(timezone.utc),
    )
    assert payload.body == "Hello World"


def test_clean_body_html_entities():
    payload = EmailIngestRequest(
        message_id="msg-test-3",
        thread_id="thread-test-3",
        sender="test@example.com",
        subject="HTML",
        body="&amp;&lt;&gt;",
        timestamp=datetime.now(timezone.utc),
    )
    assert payload.body == "&<>"


def test_body_truncated():
    long_body = "a" * 15000
    payload = EmailIngestRequest(
        message_id="msg-test-4",
        thread_id="thread-test-4",
        sender="test@example.com",
        subject="Long",
        body=long_body,
        timestamp=datetime.now(timezone.utc),
    )
    assert len(payload.body) == 10000 + len("\n[TRUNCATED — body exceeded 10,000 characters]")


def test_missing_message_id():
    with pytest.raises(ValidationError):
        EmailIngestRequest(
            thread_id="thread-test-5",
            sender="test@example.com",
            subject="Missing",
            body="Missing message_id",
            timestamp=datetime.now(timezone.utc),
        )


def test_invalid_email():
    with pytest.raises(ValidationError):
        EmailIngestRequest(
            message_id="msg-test-6",
            thread_id="thread-test-6",
            sender="not-an-email",
            subject="Bad Email",
            body="test",
            timestamp=datetime.now(timezone.utc),
        )
