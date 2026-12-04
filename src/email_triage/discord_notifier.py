import logging
import re
import requests

from email_triage.models import EmailAnalysis, EmailMessage

logger = logging.getLogger(__name__)

COLOR_URGENT = 0xE74C3C
COLOR_IMPORTANT = 0xF39C12
COLOR_NORMAL = 0x3498DB

# Discord enforces max 25 fields per embed and 6000 total embed characters per message.
MAX_FIELDS_PER_EMBED = 25
MAX_CHARS_PER_EMBED = 5500

_DISCORD_MD_RE = re.compile(r"([\\\[\]()*_`~|>])")

PRIORITY_BADGE = {
    5: "🔴 PILNE (5/5)",
    4: "🟠 WAŻNE (4/5)",
    3: "🟡 NORMALNE (3/5)",
    2: "🔵 NISKIE (2/5)",
    1: "⚪ SZUM (1/5)",
}


def _escape_discord_markdown(text: str) -> str:
    return _DISCORD_MD_RE.sub(r"\\\1", text)


def _format_field(email: EmailMessage, analysis: EmailAnalysis) -> dict:
    badge = PRIORITY_BADGE.get(analysis.priority, f"{analysis.priority}/5")
    action_txt = " | ⚡ Wymaga akcji" if analysis.action_required else ""
    deadline_txt = (
        f"\n📅 **Deadline:** {_escape_discord_markdown(analysis.deadline)}"
        if analysis.deadline
        else ""
    )

    subject = _escape_discord_markdown(email.subject)
    sender = _escape_discord_markdown(email.sender)
    summary = _escape_discord_markdown(analysis.summary)

    field_name = f"{badge} • `{analysis.category.value}`{action_txt}"[:256]
    field_value = (
        f"**{subject}**\n"
        f"*Od:* {sender}\n"
        f"{summary}"
        f"{deadline_txt}"
    )[:1024]

    return {"name": field_name, "value": field_value, "inline": False}


def build_discord_payloads(items: list[tuple[EmailMessage, EmailAnalysis]]) -> list[dict]:
    sorted_items = sorted(items, key=lambda pair: pair[1].priority, reverse=True)
    max_priority = max(analysis.priority for _, analysis in sorted_items)

    if max_priority >= 5:
        color = COLOR_URGENT
    elif max_priority == 4:
        color = COLOR_IMPORTANT
    else:
        color = COLOR_NORMAL

    footer_text = "Automatycznie posegregowano i oznaczono etykietami w Gmailu"
    base_title = f"📬 Podsumowanie skrzynki ({len(items)} nowych maili)"
    overhead = len(base_title) + len(footer_text) + 32

    chunks: list[list[dict]] = []
    current_fields: list[dict] = []
    current_chars = overhead

    for email, analysis in sorted_items:
        field = _format_field(email, analysis)
        field_chars = len(field["name"]) + len(field["value"])

        if current_fields and (
            len(current_fields) >= MAX_FIELDS_PER_EMBED
            or current_chars + field_chars > MAX_CHARS_PER_EMBED
        ):
            chunks.append(current_fields)
            current_fields = []
            current_chars = overhead

        current_fields.append(field)
        current_chars += field_chars

    if current_fields:
        chunks.append(current_fields)

    total_parts = len(chunks)
    payloads: list[dict] = []
    for idx, fields in enumerate(chunks, start=1):
        title = base_title if total_parts == 1 else f"{base_title} ({idx}/{total_parts})"
        payloads.append(
            {
                "username": "Email Triage AI",
                "embeds": [
                    {
                        "title": title,
                        "color": color,
                        "fields": fields,
                        "footer": {"text": footer_text},
                    }
                ],
            }
        )

    return payloads


class DiscordNotifier:
    def __init__(self, webhook_url: str | None) -> None:
        self._webhook_url = webhook_url

    def send_digest(self, items: list[tuple[EmailMessage, EmailAnalysis]]) -> bool:
        if not items:
            return False

        if not self._webhook_url:
            logger.warning("DISCORD_WEBHOOK_URL is not configured; skipping notification.")
            return False

        payloads = build_discord_payloads(items)
        for payload in payloads:
            # Avoid raise_for_status() and exception chaining: both expose the webhook URL/token in logs.
            try:
                response = requests.post(self._webhook_url, json=payload, timeout=10)
            except requests.RequestException as exc:
                raise RuntimeError(f"Discord webhook request failed ({type(exc).__name__}).") from None
            if not response.ok:
                raise RuntimeError(f"Discord webhook failed with HTTP {response.status_code}.")

        logger.info("Sent Discord digest for %d emails (%d message(s))", len(items), len(payloads))
        return True
