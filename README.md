# Email Triage AI

Scheduled Gmail triage tool built with Python, Google Gemini API, Gmail API (OAuth2), Discord Webhooks, and Microsoft Azure Functions.

On each run, it pulls unread inbox messages that have not been processed yet, classifies them with Gemini into a typed Pydantic schema (category, priority 1-5, short summary, action flag, deadline), applies the matching `AI/*` label in Gmail, and posts a prioritized summary embed to Discord.

## How it works

```mermaid
flowchart LR
    Timer["Azure Functions Timer / CLI"] --> GmailRead["Gmail API (OAuth2)<br/>Unread inbox messages"]
    GmailRead --> Gemini["Gemini API<br/>JSON response_schema (Pydantic)"]
    Gemini --> GmailLabel["Gmail API<br/>Add AI/* label"]
    Gemini --> Discord["Discord Webhook<br/>Prioritized digest"]
```

- Uses Pydantic models (`EmailAnalysis`, `EmailCategory`) as the Gemini `response_schema`, so responses are validated before any side effects happen.
- Truncates email bodies to 4000 characters and strips HTML (`<script>`, `<style>`, markup) with BeautifulSoup before sending text to the model.
- Skips messages that already have any managed `AI/*` label ID, avoiding duplicate processing without needing a separate database.
- Isolates per-email errors inside the batch loop so one failed API call does not stop the remaining messages.
- Supports `--dry-run` locally to preview classifications without touching Gmail labels or posting to Discord.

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
   - `DISCORD_WEBHOOK_URL`
   - `MAX_EMAILS_PER_RUN` (up to 25 per Discord embed)

3. Set up Gmail API OAuth2:
   - Enable **Gmail API** in Google Cloud Console.
   - Configure the OAuth consent screen (`External`) and create a **Desktop app** OAuth client.
   - Save the downloaded client JSON as `credentials.json` in the project root.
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

Unit tests run completely offline (no external API calls) and execute automatically on every push via GitHub Actions (`.github/workflows/ci.yml`).

## Azure Functions deployment

The repository is configured for Azure Functions v2 (Python 3.12, Flex Consumption plan) with GitHub Actions continuous deployment:

1. Create a Python 3.12 Function App (Flex Consumption).
2. Configure Application Settings:
   - `GEMINI_API_KEY`
   - `GEMINI_MODEL` (e.g. `gemini-3.5-flash-lite`)
   - `DISCORD_WEBHOOK_URL`
   - `MAX_EMAILS_PER_RUN` (e.g. `20`)
   - `TRIAGE_SCHEDULE` (NCrontab expression, e.g. `0 0 9 * * *`)
   - `WEBSITE_TIME_ZONE` (IANA timezone on Linux, e.g. `Europe/Warsaw`)
   - `GMAIL_TOKEN_JSON` (full JSON content of your locally generated `token.json`)
3. Connect the repository in **Deployment Center** (GitHub Actions) to build `.python_packages/lib/site-packages` and deploy on pushes to `main`.
