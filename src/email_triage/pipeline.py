import logging

from email_triage.analyzer import EmailAnalyzer
from email_triage.config import Settings
from email_triage.discord_notifier import DiscordNotifier
from email_triage.gmail_client import GmailClient
from email_triage.models import EmailAnalysis, EmailMessage

logger = logging.getLogger(__name__)


def run_triage(
    settings: Settings,
    dry_run: bool = False,
) -> list[tuple[EmailMessage, EmailAnalysis]]:
    gmail = GmailClient()
    analyzer = EmailAnalyzer(settings)
    notifier = DiscordNotifier(settings.discord_webhook_url)

    emails = gmail.fetch_unread_unprocessed(max_results=settings.max_emails_per_run)
    if not emails:
        logger.info("No unread unprocessed emails found.")
        return []

    results: list[tuple[EmailMessage, EmailAnalysis]] = []

    for email in emails:
        try:
            analysis = analyzer.analyze(email)
            results.append((email, analysis))

            if dry_run:
                logger.info(
                    "[DRY-RUN] '%s' -> %s (priority %d/5)",
                    email.subject,
                    analysis.category.value,
                    analysis.priority,
                )
            else:
                gmail.apply_category_label(email.id, analysis.category)
        except Exception:
            logger.exception("Failed to process email '%s' (id=%s)", email.subject, email.id)

    if not dry_run and results:
        notifier.send_digest(results)

    return results
