import logging
import requests

from email_triage.models import EmailAnalysis, EmailMessage

logger = logging.getLogger(__name__)

COLOR_URGENT = 0xE74C3C
COLOR_IMPORTANT = 0xF39C12
COLOR_NORMAL = 0x3498DB

PRIORITY_BADGE = {
    5: "🔴 PILNE (5/5)",
    4: "🟠 WAŻNE (4/5)",
    3: "🟡 NORMALNE (3/5)",
    2: "🔵 NISKIE (2/5)",
    1: "⚪ SZUM (1/5)",
}


def build_discord_payload(items: list[tuple[EmailMessage, EmailAnalysis]]) -> dict:
    sorted_items = sorted(items, key=lambda pair: pair[1].priority, reverse=True)
    max_priority = max(analysis.priority for _, analysis in sorted_items)

    if max_priority >= 5:
        color = COLOR_URGENT
    elif max_priority == 4:
        color = COLOR_IMPORTANT
    else:
        color = COLOR_NORMAL

    fields = []
    # Discord enforces a maximum of 25 fields per embed.
    for email, analysis in sorted_items[:25]:
        badge = PRIORITY_BADGE.get(analysis.priority, f"{analysis.priority}/5")
        action_txt = " | ⚡ Wymaga akcji" if analysis.action_required else ""
        deadline_txt = f"\n📅 **Deadline:** {analysis.deadline}" if analysis.deadline else ""

        field_name = f"{badge} • `{analysis.category.value}`{action_txt}"[:256]
        field_value = (
            f"**{email.subject}**\n"
            f"*Od:* {email.sender}\n"
            f"{analysis.summary}"
            f"{deadline_txt}"
        )[:1024]

        fields.append({"name": field_name, "value": field_value, "inline": False})

    return {
        "username": "Email Triage AI",
        "embeds": [
            {
                "title": f"📬 Podsumowanie skrzynki ({len(items)} nowych maili)",
                "color": color,
                "fields": fields,
                "footer": {"text": "Automatycznie posegregowano i oznaczono etykietami w Gmailu"},
            }
        ],
    }


class DiscordNotifier:
    def __init__(self, webhook_url: str | None) -> None:
        self._webhook_url = webhook_url

    def send_digest(self, items: list[tuple[EmailMessage, EmailAnalysis]]) -> bool:
        if not items:
            return False

        if not self._webhook_url:
            logger.warning("DISCORD_WEBHOOK_URL is not configured; skipping notification.")
            return False

        payload = build_discord_payload(items)
        response = requests.post(self._webhook_url, json=payload, timeout=10)
        response.raise_for_status()
        logger.info("Sent Discord digest for %d emails", len(items))
        return True
