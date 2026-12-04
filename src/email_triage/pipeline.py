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
    gmail: GmailClient | None = None,
    analyzer: EmailAnalyzer | None = None,
    notifier: DiscordNotifier | None = None,
) -> list[tuple[EmailMessage, EmailAnalysis]]:
    gmail = gmail or GmailClient()
    analyzer = analyzer or EmailAnalyzer(settings)
    notifier = notifier or DiscordNotifier(settings.discord_webhook_url)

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
                    "[DRY-RUN] message=%s -> %s (priority %d/5)",
                    email.id,
                    analysis.category.value,
                    analysis.priority,
                )
        except Exception:
            logger.exception("Failed to analyze message %s", email.id)

    if not results:
        raise RuntimeError(f"All {len(emails)} email analyses failed.")

    if dry_run:
        return results

    # Send digest before labeling so a webhook failure does not hide emails from retries.
    notifier.send_digest(results)

    for email, analysis in results:
        try:
            gmail.apply_category_label(email.id, analysis.category)
        except Exception:
            logger.exception("Failed to apply label to message %s", email.id)

    return results
