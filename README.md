# Email Triage AI

Automated Gmail inbox triage powered by **Google Gemini API (Structured Outputs + Pydantic)**, **Gmail API (OAuth2)**, **Discord Webhooks**, and **Microsoft Azure Functions**.

It fetches unread emails, classifies them into categories with priority scores (`1-5`), extracts deadlines and concise summaries, applies `AI/...` labels in Gmail, and sends a prioritized digest to Discord.

## Architecture

```mermaid
flowchart LR
    Timer["Azure Functions Timer Trigger / CLI"] --> GmailRead["Gmail API (OAuth2)<br/>Fetch unread & unlabeled"]
    GmailRead --> Gemini["Gemini API<br/>Structured JSON (Pydantic)"]
    Gemini --> GmailLabel["Gmail API<br/>Apply AI/* label"]
    Gemini --> Discord["Discord Webhook<br/>Prioritized Embed Digest"]
```

## Key Features
- **Strict Structured Outputs:** Uses Pydantic (`EmailAnalysis`, `EmailCategory`) as the Gemini `response_schema` for type-safe JSON responses.
- **Prompt Injection Defense:** System prompt isolates untrusted email bodies as data-only input and truncates oversized newsletters.
- **Idempotency without a Database:** Filters out emails that already carry any managed `AI/*` Gmail label ID.
- **Fault Isolation:** Per-email error handling ensures one malformed message does not abort the batch.
- **Safe Dry-Run Mode:** `--dry-run` flag previews AI classifications locally without modifying Gmail or sending notifications.
- **Cloud-Ready:** Supports OAuth2 token injection via `GMAIL_TOKEN_JSON` environment variable for serverless Azure Functions deployment.

## Project Structure

```text
.
├── src/email_triage/
│   ├── config.py            # Environment configuration loader
│   ├── models.py            # Pydantic schemas & EmailCategory enum
│   ├── analyzer.py          # Gemini API client with Structured Outputs
│   ├── gmail_client.py      # Gmail API OAuth2 client, HTML cleanup & labeling
│   ├── discord_notifier.py  # Discord Webhook Embed builder & sender
│   ├── pipeline.py          # Core orchestration pipeline (run_triage)
│   └── main.py              # CLI entrypoint (--dry-run support)
├── tests/                   # Offline unit tests (pytest)
├── function_app.py          # Azure Functions v2 Timer Trigger
├── host.json                # Azure Functions host configuration
└── .github/workflows/ci.yml # GitHub Actions CI pipeline
```

## Local Setup

1. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv .venv
   # Windows:
   .\.venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your `GEMINI_API_KEY` (from Google AI Studio) and `DISCORD_WEBHOOK_URL`.

3. **Configure Gmail API (OAuth2):**
   - Enable **Gmail API** in Google Cloud Console.
   - Configure OAuth consent screen (`External`, add your Gmail under Test Users).
   - Create an OAuth Client ID (`Desktop app`), download the JSON, and save it as `credentials.json` in the project root.

4. **Run locally:**
   ```bash
   # Preview without modifying Gmail or sending Discord alerts:
   python src/email_triage/main.py --dry-run

   # Live run:
   python src/email_triage/main.py
   ```

## Running Tests

```bash
pytest -v
```

## Deploying to Azure Functions

1. Create a **Python Function App** (Consumption plan) in Microsoft Azure.
2. Add the following **Application Settings** in Azure Portal (or via Azure Key Vault references):
   - `GEMINI_API_KEY`
   - `GEMINI_MODEL` (e.g. `gemini-3.5-flash-lite`)
   - `DISCORD_WEBHOOK_URL`
   - `MAX_EMAILS_PER_RUN` (e.g. `10`)
   - `TRIAGE_SCHEDULE` (NCrontab expression, e.g. `0 0 8 * * *` for 08:00 UTC daily)
   - `GMAIL_TOKEN_JSON` (full JSON contents of your locally generated `token.json`)
3. Deploy via Azure Functions Core Tools (`func azure functionapp publish <app-name>`) or VS Code Azure Functions extension.
