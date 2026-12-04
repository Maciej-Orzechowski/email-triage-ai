import traceback
import pytest
import requests

from email_triage.discord_notifier import (
    COLOR_IMPORTANT,
    COLOR_NORMAL,
    COLOR_URGENT,
    MAX_CHARS_PER_EMBED,
    MAX_FIELDS_PER_EMBED,
    DiscordNotifier,
    build_discord_payloads,
)
from email_triage.models import EmailAnalysis, EmailCategory, EmailMessage


def _sample_pair(
    priority: int,
    subject: str = "Test",
    summary: str = "Krotkie podsumowanie.",
) -> tuple[EmailMessage, EmailAnalysis]:
    return (
        EmailMessage(id=f"id-{priority}-{subject}", sender="a@example.com", subject=subject),
        EmailAnalysis(
            category=EmailCategory.WAZNE,
            priority=priority,
            summary=summary,
            action_required=priority >= 4,
            deadline="piatek" if priority == 5 else None,
        ),
    )


def test_build_discord_payloads_sorts_by_priority_descending() -> None:
    items = [_sample_pair(2, "Low"), _sample_pair(5, "Urgent"), _sample_pair(3, "Mid")]
    payloads = build_discord_payloads(items)

    assert len(payloads) == 1
    embed = payloads[0]["embeds"][0]
    assert embed["color"] == COLOR_URGENT
    assert "Urgent" in embed["fields"][0]["value"]
    assert "Mid" in embed["fields"][1]["value"]
    assert "Low" in embed["fields"][2]["value"]


def test_build_discord_payloads_color_by_max_priority() -> None:
    assert build_discord_payloads([_sample_pair(4)])[0]["embeds"][0]["color"] == COLOR_IMPORTANT
    assert build_discord_payloads([_sample_pair(2)])[0]["embeds"][0]["color"] == COLOR_NORMAL


def test_build_discord_payloads_splits_over_25_fields() -> None:
    items = [_sample_pair(3, f"Mail {i}") for i in range(30)]
    payloads = build_discord_payloads(items)

    assert len(payloads) == 2
    assert len(payloads[0]["embeds"][0]["fields"]) == MAX_FIELDS_PER_EMBED
    assert len(payloads[1]["embeds"][0]["fields"]) == 5
    assert "(1/2)" in payloads[0]["embeds"][0]["title"]
    assert "(2/2)" in payloads[1]["embeds"][0]["title"]


def test_build_discord_payloads_splits_when_exceeding_char_limit() -> None:
    long_summary = "A" * 900
    items = [_sample_pair(3, f"Mail {i}", summary=long_summary) for i in range(8)]
    payloads = build_discord_payloads(items)

    assert len(payloads) >= 2
    for payload in payloads:
        embed = payload["embeds"][0]
        total_chars = (
            len(embed["title"])
            + len(embed["footer"]["text"])
            + sum(len(f["name"]) + len(f["value"]) for f in embed["fields"])
        )
        assert total_chars <= MAX_CHARS_PER_EMBED


def test_build_discord_payloads_escapes_markdown_links() -> None:
    malicious = _sample_pair(5, subject="[Konto zablokowane](https://evil.example)")
    payloads = build_discord_payloads([malicious])

    value = payloads[0]["embeds"][0]["fields"][0]["value"]
    assert "[Konto zablokowane](https://evil.example)" not in value
    assert r"\[Konto zablokowane\]\(https://evil.example\)" in value


def test_notifier_skips_when_webhook_missing() -> None:
    notifier = DiscordNotifier(webhook_url=None)
    assert notifier.send_digest([_sample_pair(3)]) is False


def test_notifier_error_does_not_leak_webhook_url(monkeypatch: pytest.MonkeyPatch) -> None:
    secret_url = "https://discord.com/api/webhooks/123456/super-secret-token"

    class _BadResponse:
        ok = False
        status_code = 403

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: _BadResponse())
    notifier = DiscordNotifier(webhook_url=secret_url)

    with pytest.raises(RuntimeError, match="HTTP 403") as exc_info:
        notifier.send_digest([_sample_pair(3)])

    assert secret_url not in str(exc_info.value)
    assert "super-secret-token" not in str(exc_info.value)


def test_notifier_connection_error_does_not_leak_webhook_url(monkeypatch: pytest.MonkeyPatch) -> None:
    secret_url = "https://discord.com/api/webhooks/123456/super-secret-token"

    def _raise_conn_error(*args, **kwargs):
        raise requests.ConnectionError(f"Failed to connect to {secret_url}")

    monkeypatch.setattr(requests, "post", _raise_conn_error)
    notifier = DiscordNotifier(webhook_url=secret_url)

    with pytest.raises(RuntimeError, match="ConnectionError") as exc_info:
        notifier.send_digest([_sample_pair(3)])

    formatted = "".join(traceback.format_exception(exc_info.value))
    assert secret_url not in formatted
    assert "super-secret-token" not in formatted
