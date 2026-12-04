import pytest
import requests

from email_triage.config import Settings
from email_triage.models import EmailAnalysis, EmailCategory, EmailMessage
from email_triage.pipeline import run_triage


class FakeGmailClient:
    def __init__(self, emails: list[EmailMessage]) -> None:
        self._emails = emails
        self.labeled: list[tuple[str, EmailCategory]] = []

    def fetch_unread_unprocessed(self, max_results: int = 10) -> list[EmailMessage]:
        return self._emails[:max_results]

    def apply_category_label(self, message_id: str, category: EmailCategory) -> None:
        self.labeled.append((message_id, category))


class FakeAnalyzer:
    def analyze(self, email: EmailMessage) -> EmailAnalysis:
        return EmailAnalysis(
            category=EmailCategory.WAZNE,
            priority=4,
            summary=f"Summary for {email.subject}",
            action_required=True,
        )


class FailingNotifier:
    def send_digest(self, items: list[tuple[EmailMessage, EmailAnalysis]]) -> bool:
        raise requests.HTTPError("503 Discord unavailable")


class RecordingNotifier:
    def __init__(self, gmail: FakeGmailClient) -> None:
        self._gmail = gmail
        self.sent_count = 0
        self.labeled_before_send = -1

    def send_digest(self, items: list[tuple[EmailMessage, EmailAnalysis]]) -> bool:
        self.labeled_before_send = len(self._gmail.labeled)
        self.sent_count = len(items)
        return True


def _settings() -> Settings:
    return Settings(
        gemini_api_key="test-key",
        gemini_model="gemini-3.5-flash-lite",
        discord_webhook_url="https://example.com/webhook",
        max_emails_per_run=10,
    )


def test_pipeline_does_not_label_emails_when_discord_fails() -> None:
    email = EmailMessage(id="msg-1", sender="hr@example.com", subject="Interview")
    gmail = FakeGmailClient([email])

    with pytest.raises(requests.HTTPError):
        run_triage(
            _settings(),
            dry_run=False,
            gmail=gmail,
            analyzer=FakeAnalyzer(),
            notifier=FailingNotifier(),
        )

    assert gmail.labeled == []


class FailingAnalyzer:
    def analyze(self, email: EmailMessage) -> EmailAnalysis:
        raise RuntimeError("API key invalid")


def test_pipeline_raises_when_all_analyses_fail() -> None:
    email = EmailMessage(id="msg-1", sender="hr@example.com", subject="Interview")
    gmail = FakeGmailClient([email])
    notifier = RecordingNotifier(gmail)

    with pytest.raises(RuntimeError, match="All 1 email analyses failed"):
        run_triage(
            _settings(),
            dry_run=False,
            gmail=gmail,
            analyzer=FailingAnalyzer(),
            notifier=notifier,
        )

    assert notifier.sent_count == 0
    assert gmail.labeled == []


def test_pipeline_sends_discord_before_applying_labels() -> None:
    email = EmailMessage(id="msg-1", sender="hr@example.com", subject="Interview")
    gmail = FakeGmailClient([email])
    notifier = RecordingNotifier(gmail)

    results = run_triage(
        _settings(),
        dry_run=False,
        gmail=gmail,
        analyzer=FakeAnalyzer(),
        notifier=notifier,
    )

    assert len(results) == 1
    assert notifier.sent_count == 1
    assert notifier.labeled_before_send == 0
    assert gmail.labeled == [("msg-1", EmailCategory.WAZNE)]
