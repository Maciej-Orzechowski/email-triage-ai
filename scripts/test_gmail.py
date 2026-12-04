import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from email_triage.gmail_client import GmailClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")


def main() -> None:
    client = GmailClient()
    emails = client.fetch_unread_unprocessed(max_results=3)

    print(f"\nFetched {len(emails)} unread emails:")
    for email in emails:
        print(f"- [{email.id}] {email.sender} | {email.subject}")


if __name__ == "__main__":
    main()
