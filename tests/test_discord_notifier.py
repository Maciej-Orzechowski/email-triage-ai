from email_triage.discord_notifier import (
    COLOR_IMPORTANT,
    COLOR_NORMAL,
    COLOR_URGENT,
    DiscordNotifier,
    build_discord_payload,
)
from email_triage.models import EmailAnalysis, EmailCategory, EmailMessage


def _sample_pair(priority: int, subject: str = "Test") -> tuple[EmailMessage, EmailAnalysis]:
    return (
        EmailMessage(id=f"id-{priority}", sender="a@example.com", subject=subject),
        EmailAnalysis(
            category=EmailCategory.WAZNE,
            priority=priority,
            summary="Krotkie podsumowanie.",
            action_required=priority >= 4,
            deadline="piatek" if priority == 5 else None,
        ),
    )


def test_build_discord_payload_sorts_by_priority_descending() -> None:
    items = [_sample_pair(2, "Low"), _sample_pair(5, "Urgent"), _sample_pair(3, "Mid")]
    payload = build_discord_payload(items)

    embed = payload["embeds"][0]
    assert embed["color"] == COLOR_URGENT
    assert "Urgent" in embed["fields"][0]["value"]
    assert "Mid" in embed["fields"][1]["value"]
    assert "Low" in embed["fields"][2]["value"]


def test_build_discord_payload_color_by_max_priority() -> None:
    assert build_discord_payload([_sample_pair(4)])["embeds"][0]["color"] == COLOR_IMPORTANT
    assert build_discord_payload([_sample_pair(2)])["embeds"][0]["color"] == COLOR_NORMAL


def test_build_discord_payload_caps_fields_at_25() -> None:
    items = [_sample_pair(3, f"Mail {i}") for i in range(30)]
    payload = build_discord_payload(items)
    assert len(payload["embeds"][0]["fields"]) == 25


def test_notifier_skips_when_webhook_missing() -> None:
    notifier = DiscordNotifier(webhook_url=None)
    assert notifier.send_digest([_sample_pair(3)]) is False
