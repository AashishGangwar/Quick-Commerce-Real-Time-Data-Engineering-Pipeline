# Phase 7B — LLM-assisted question interpretation

The optional LLM selects only one of six approved analysis IDs (or `unsupported`). It never generates SQL. The API validates the selection and executes an existing server-owned, read-only SQL template. If no API key is configured or the provider is unavailable, deterministic intent routing remains active.

## Apply
Extract this ZIP into the existing `QuickCommerce-Intelligence-Recoverd` project folder and replace files when prompted. It contains `app/semantic_analytics.py`, new `app/llm_router.py`, `dashboard/app.py`, `docker-compose.yml`, `tests/phase7b_test.py`, and this README.

Do not reset PostgreSQL or delete the database volume.

## Optional LLM setup (PowerShell)
From the project root, in the same PowerShell window:

```powershell
$env:OPENAI_API_KEY="YOUR_API_KEY"
$env:OPENAI_MODEL="gpt-4o-mini"
```

For another OpenAI-compatible provider, set `OPENAI_BASE_URL` to its Chat Completions endpoint.

Rebuild API and dashboard:

```powershell
docker compose -p quickcommerce-intelligence -f .\docker-compose.yml up -d --build --no-deps api dashboard
```

Without a key, the system stays functional in deterministic fallback mode.

## Test

```powershell
python tests/phase7b_test.py
```

## Security
The LLM receives only the question and approved analysis descriptions. Model output is checked against an intent allowlist. SQL, parameters, schema access, read-only transaction, row limits and statement timeout remain controlled by the application.
