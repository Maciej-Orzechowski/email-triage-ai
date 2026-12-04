import base64
from typing import Any

from email_triage.gmail_client import (
    GmailClient,
    _decode_base64url,
    _extract_body,
    _html_to_text,
)


class _Exec:
    def __init__(self, result: dict[str, Any]) -> None:
        self._result = result

    def execute(self) -> dict[str, Any]:
        return self._result


class _FakeMessages:
    def __init__(self, pages: dict[str | None, dict[str, Any]], details: dict[str, dict[str, Any]]) -> None:
        self._pages = pages
        self._details = details
        self.last_query = ""

    def list(self, userId: str, q: str, maxResults: int, pageToken: str | None = None) -> _Exec:
        self.last_query = q
        return _Exec(self._pages.get(pageToken, {}))

    def get(self, userId: str, id: str, format: str) -> _Exec:
        return _Exec(self._details[id])


class _FakeLabels:
    def __init__(self, labels: list[dict[str, str]]) -> None:
        self._labels = labels

    def list(self, userId: str) -> _Exec:
        return _Exec({"labels": self._labels})


class _FakeUsers:
    def __init__(self, messages: _FakeMessages, labels: _FakeLabels) -> None:
        self._messages = messages
        self._labels = labels

    def messages(self) -> _FakeMessages:
        return self._messages

    def labels(self) -> _FakeLabels:
        return self._labels


class _FakeService:
    def __init__(self, messages: _FakeMessages, labels: _FakeLabels) -> None:
        self._users = _FakeUsers(messages, labels)

    def users(self) -> _FakeUsers:
        return self._users


def _encode(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def test_decode_base64url_without_padding() -> None:
    assert _decode_base64url(_encode("Czesc, test!")) == "Czesc, test!"


def test_html_to_text_strips_scripts_and_styles() -> None:
    html = (
        "<html><head><style>body { color: red; }</style></head>"
        "<body><h1>Temat</h1><script>alert(1)</script><p>Tresc maila</p></body></html>"
    )
    text = _html_to_text(html)
    assert "Temat" in text
    assert "Tresc maila" in text
    assert "alert" not in text
    assert "color: red" not in text


def test_extract_body_prefers_plain_text_over_html() -> None:
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/plain", "body": {"data": _encode("Plain body")}},
            {"mimeType": "text/html", "body": {"data": _encode("<p>HTML body</p>")}},
        ],
    }
    assert _extract_body(payload) == "Plain body"


def test_extract_body_falls_back_to_html() -> None:
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/html", "body": {"data": _encode("<div><b>Hello</b> world</div>")}},
        ],
    }
    assert _extract_body(payload) == "Hello\nworld"


def test_fetch_unread_unprocessed_paginates_and_excludes_existing_labels() -> None:
    labels = _FakeLabels([{"id": "LBL_NEWS", "name": "AI/Newsletter"}])
    pages = {
        None: {"messages": [{"id": "m1"}], "nextPageToken": "page-2"},
        "page-2": {"messages": [{"id": "m2"}]},
    }
    details = {
        "m1": {
            "id": "m1",
            "labelIds": ["INBOX", "UNREAD", "LBL_NEWS"],
            "snippet": "Promo",
            "payload": {"headers": [{"name": "Subject", "value": "Already labeled"}]},
        },
        "m2": {
            "id": "m2",
            "labelIds": ["INBOX", "UNREAD"],
            "snippet": "Important",
            "payload": {
                "headers": [
                    {"name": "From", "value": "hr@example.com"},
                    {"name": "Subject", "value": "Interview"},
                ],
                "mimeType": "text/plain",
                "body": {"data": _encode("Hello")},
            },
        },
    }
    fake_messages = _FakeMessages(pages, details)
    client = GmailClient(service=_FakeService(fake_messages, labels))

    emails = client.fetch_unread_unprocessed(max_results=1)

    assert "-label:ai-newsletter" in fake_messages.last_query
    assert len(emails) == 1
    assert emails[0].id == "m2"
    assert emails[0].subject == "Interview"
