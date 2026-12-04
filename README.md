# Email Triage AI

Scheduled Gmail triage tool built with Python, Google Gemini API, Gmail API (OAuth2), Discord Webhooks, and Microsoft Azure Functions.

On each run, it pulls unread inbox messages that have not been processed yet, classifies them with Gemini into a typed Pydantic schema (category, priority 1-5, short summary, action flag, deadline), posts a prioritized summary embed to Discord (if configured), and then applies the matching `AI/*` label in Gmail. Prompts, labels, and digest summaries are currently in Polish.

![Discord Digest Example](docs/discord-digest.png)

## How it works

```mermaid
flowchart LR
    Timer["Azure Functions Timer / CLI"] --> GmailRead["Gmail API (OAuth2)<br/>Unread inbox messages"]
    GmailRead --> Gemini["Gemini API<br/>JSON response_schema (Pydantic)"]
    Gemini --> Discord["Discord Webhook<br/>Prioritized digest"]
    Discord --> GmailLabel["Gmail API<br/>Add AI/* label"]
```

- Uses Pydantic models (`EmailAnalysis`, `EmailCategory`) as the Gemini `response_schema`, so responses are validated before any side effects happen.
- Truncates email bodies to 4000 characters and strips HTML (`<script>`, `<style>`, markup) with BeautifulSoup before sending text to the model.
- Skips messages that already have any managed `AI/*` label ID, avoiding duplicate processing without needing a separate database.
- Isolates per-email errors inside the batch loop so one failed API call does not stop the remaining messages.
- Splits long digests into multiple Discord messages so embeds stay under Discord's 25-field and 6000-character limits.
- Sends the Discord digest before applying Gmail labels, so a webhook failure leaves emails unlabeled for retry on the next run.
- Supports `--dry-run` locally (still reads Gmail and calls Gemini, but skips Gmail labeling and Discord notifications).

## Project structure

```text
.
├── src/email_triage/
│   ├── config.py
│   ├── models.py
│   ├── analyzer.py
│   ├── gmail_client.py
│   ├── discord_notifier.py
│   ├── pipeline.py
│   └── main.py
├── tests/
├── function_app.py
├── host.json
├── requirements.txt
├── requirements-dev.txt
└── .github/workflows/
```

## Local setup

1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows
   .\.venv\Scripts\activate
   # Linux/macOS
   source .venv/bin/activate

   pip install -r requirements-dev.txt
   ```

2. Copy `.env.example` to `.env` and fill in:
   - `GEMINI_API_KEY` (from Google AI Studio)
   - `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`)
   - `DISCORD_WEBHOOK_URL` (optional; omit to apply Gmail labels only)
   - `MAX_EMAILS_PER_RUN` (default: `10`)

3. Set up Gmail API OAuth2:
   - Enable **Gmail API** in Google Cloud Console.
   - Configure the OAuth consent screen (`External`) and switch its publishing status to **In production** (apps left in `Testing` expire refresh tokens after 7 days).
   - Create a **Desktop app** OAuth client and save the downloaded JSON as `credentials.json` in the project root.
   - The first local run opens a browser login flow and stores the refreshable token in `token.json`.

4. Run locally:
   ```bash
   python src/email_triage/main.py --dry-run
   python src/email_triage/main.py
   ```

## Tests

```bash
pytest -v
```

Unit tests run completely offline (no external API calls) and execute automatically on pushes to `main` and on pull requests via GitHub Actions (`.github/workflows/ci.yml`).

## Azure Functions deployment

The repository is configured for Azure Functions v2 (Python 3.12, Flex Consumption plan) with GitHub Actions continuous deployment:

1. Create a Python 3.12 Function App (Flex Consumption).
2. Configure Application Settings:
   - `GEMINI_API_KEY`
   - `GEMINI_MODEL` (e.g. `gemini-3.5-flash-lite`)
   - `DISCORD_WEBHOOK_URL` (optional; omit to apply Gmail labels only)
   - `MAX_EMAILS_PER_RUN` (e.g. `20`)
   - `TRIAGE_SCHEDULE` (NCrontab expression in UTC - Flex Consumption on Linux evaluates timers in UTC and does not support `WEBSITE_TIME_ZONE`, e.g. `0 0 8 * * *` for 08:00 UTC)
   - `GMAIL_TOKEN_JSON` (full JSON content of your locally generated `token.json`)
3. Connect the repository in **Deployment Center** (GitHub Actions) to run tests, build `.python_packages/lib/site-packages`, and deploy on pushes to `main`.

## Privacy note

Each processed message sends the sender, subject, and truncated plain-text body (up to 4000 characters) to the Gemini API, and (if configured) posts the sender, subject, and AI summary to your Discord webhook. Application logs record Gmail message IDs rather than raw subjects or bodies. Review your Gemini API / Vertex AI terms before running this on sensitive or work mailboxes.
