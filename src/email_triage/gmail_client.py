import base64
import json
import logging
import os
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from email_triage.models import EmailCategory, EmailMessage

logger = logging.getLogger(__name__)

# Narrowest Gmail scope that allows labeling messages (no permanent delete).
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]


def _decode_base64url(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")


def _html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    lines = (line.strip() for line in soup.get_text(separator="\n").splitlines())
    return "\n".join(line for line in lines if line)


def _extract_body(payload: dict[str, Any]) -> str:
    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data")

    if mime_type == "text/plain" and body_data:
        return _decode_base64url(body_data)

    parts = payload.get("parts", [])
    html_fallback = ""
    for part in parts:
        part_mime = part.get("mimeType", "")
        if part_mime == "text/plain" and part.get("body", {}).get("data"):
            return _decode_base64url(part["body"]["data"])
        if part_mime == "text/html" and part.get("body", {}).get("data"):
            html_fallback = _decode_base64url(part["body"]["data"])
        if part_mime.startswith("multipart/"):
            nested = _extract_body(part)
            if nested:
                return nested

    if html_fallback:
        return _html_to_text(html_fallback)

    if mime_type == "text/html" and body_data:
        return _html_to_text(_decode_base64url(body_data))

    return ""


class GmailClient:
    def __init__(
        self,
        credentials_path: Path = Path("credentials.json"),
        token_path: Path = Path("token.json"),
        service: Any | None = None,
    ) -> None:
        self._credentials_path = credentials_path
        self._token_path = token_path
        self._service = service if service is not None else self._build_service()
        self._label_cache: dict[str, str] | None = None

    def _load_credentials(self) -> Credentials:
        creds: Credentials | None = None

        token_env = os.getenv("GMAIL_TOKEN_JSON", "").strip()
        if token_env:
            creds = Credentials.from_authorized_user_info(json.loads(token_env), SCOPES)
        elif self._token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self._token_path), SCOPES)

        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired OAuth2 token")
            try:
                creds.refresh(Request())
            except Exception as exc:
                if token_env:
                    raise RuntimeError(
                        "Failed to refresh GMAIL_TOKEN_JSON. Regenerate token.json locally and update the app setting."
                    ) from exc
                raise
            if not token_env:
                self._token_path.write_text(creds.to_json(), encoding="utf-8")

        if not creds or not creds.valid:
            if token_env:
                raise RuntimeError(
                    "GMAIL_TOKEN_JSON is invalid or missing a refresh token. Regenerate token.json locally."
                )
            if not self._credentials_path.exists():
                raise FileNotFoundError(f"Missing {self._credentials_path}.")
            flow = InstalledAppFlow.from_client_secrets_file(str(self._credentials_path), SCOPES)
            creds = flow.run_local_server(port=0)
            self._token_path.write_text(creds.to_json(), encoding="utf-8")

        return creds

    def _build_service(self) -> Any:
        return build("gmail", "v1", credentials=self._load_credentials(), cache_discovery=False)

    def _load_labels(self) -> dict[str, str]:
        if self._label_cache is None:
            result = self._service.users().labels().list(userId="me").execute()
            self._label_cache = {
                lbl["name"]: lbl["id"] for lbl in result.get("labels", [])
            }
        return self._label_cache

    def _get_managed_labels(self) -> dict[str, str]:
        labels = self._load_labels()
        managed_names = {cat.value for cat in EmailCategory}
        return {name: lid for name, lid in labels.items() if name in managed_names}

    def fetch_unread_unprocessed(self, max_results: int = 10) -> list[EmailMessage]:
        managed_labels = self._get_managed_labels()
        managed_label_ids = set(managed_labels.values())

        # Query skips labeled messages; the labelIds check below is a fallback if search syntax differs.
        exclusions = " ".join(
            f"-label:{name.lower().replace('/', '-')}" for name in sorted(managed_labels)
        )
        query = f"is:unread in:inbox {exclusions}".strip()
        logger.info("Querying Gmail: %s", query)

        emails: list[EmailMessage] = []
        page_token: str | None = None

        while len(emails) < max_results:
            list_kwargs: dict[str, Any] = {
                "userId": "me",
                "q": query,
                "maxResults": max_results,
            }
            if page_token:
                list_kwargs["pageToken"] = page_token

            response = self._service.users().messages().list(**list_kwargs).execute()
            raw_messages = response.get("messages", [])
            if not raw_messages:
                break

            for item in raw_messages:
                if len(emails) >= max_results:
                    break
                msg = (
                    self._service.users()
                    .messages()
                    .get(userId="me", id=item["id"], format="full")
                    .execute()
                )
                if managed_label_ids.intersection(msg.get("labelIds", [])):
                    continue
                headers = {
                    h["name"].lower(): h["value"]
                    for h in msg.get("payload", {}).get("headers", [])
                }
                emails.append(
                    EmailMessage(
                        id=msg["id"],
                        sender=headers.get("from", "(unknown)"),
                        subject=headers.get("subject", "(no subject)"),
                        snippet=msg.get("snippet", ""),
                        body=_extract_body(msg.get("payload", {})),
                    )
                )

            page_token = response.get("nextPageToken")
            if not page_token:
                break

        return emails

    def _get_or_create_label_id(self, label_name: str) -> str:
        labels = self._load_labels()
        if label_name in labels:
            return labels[label_name]

        logger.info("Creating Gmail label: %s", label_name)
        created = (
            self._service.users()
            .labels()
            .create(
                userId="me",
                body={
                    "name": label_name,
                    "labelListVisibility": "labelShow",
                    "messageListVisibility": "show",
                },
            )
            .execute()
        )
        labels[label_name] = created["id"]
        return created["id"]

    def apply_category_label(self, message_id: str, category: EmailCategory) -> None:
        label_id = self._get_or_create_label_id(category.value)
        self._service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"addLabelIds": [label_id]},
        ).execute()
        logger.info("Applied label '%s' to message %s", category.value, message_id)
