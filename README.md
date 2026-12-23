# Security Signal

**Know which account deserves attention — and why.**

An evidence-backed account intelligence prototype. It ingests company records and
public evidence, detects potential security and compliance buying signals with
transparent rules, scores accounts, and writes research briefs with Claude that
separate facts, inferences and unknowns.

> Independent portfolio demonstration. Not an official Secfix product or integration.
> The bundled sample companies and evidence are fictional.

![Overview dashboard](docs/screenshots/overview.png)

More screenshots (demo mode, fictional data):
[import preview](docs/screenshots/import-preview.png),
[account intelligence](docs/screenshots/account.png),
[research brief](docs/screenshots/research.png),
[pipeline activity](docs/screenshots/pipeline.png).

## Setup

Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # optional; the app runs without any keys
```

## Run

From the project folder:

```bash
streamlit run dashboard/streamlit_app.py     # dashboard: http://localhost:8501
uvicorn app.main:app                         # API docs:  http://127.0.0.1:8000/docs
pytest                                       # tests (no API key or network needed)
```

The dashboard calls the service layer directly, so it does not need the API running.
Both use the same SQLite file (`security_signal.db`).

In the dashboard: **Import data** → *Use the bundled illustrative sample* → **Confirm
import** → **Account intelligence** → **Generate research**.

## Research modes

| Mode | When | Behaviour |
|---|---|---|
| Demo | No `ANTHROPIC_API_KEY` (default), or `RESEARCH_MODE=demo` | Rule-based template. Labelled as demo; Claude is not called. |
| Live | `ANTHROPIC_API_KEY` set, or `RESEARCH_MODE=live` | Calls `ANTHROPIC_MODEL` (default `claude-opus-5-6`) with structured output. |

For live mode set `ANTHROPIC_API_KEY` in `.env`. Alternatively sign in with
`ant auth login` and set `RESEARCH_MODE=live`
([ant CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)).

Live calls cost money. The default model needs 30-day data retention on your
organisation. Where the model supports it, a request declined by a safety filter is
automatically retried on a fallback model (`fallbacks: "default"`); the model that
actually answered is what gets saved.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/accounts` | List; filters `band`, `signal_type`, `industry`, `q` |
| GET | `/api/accounts/{id}` | Detail, score breakdown, "why now", research |
| GET | `/api/accounts/{id}/evidence` | Evidence |
| POST | `/api/accounts/import` | CSV upload; `?dry_run=true` previews |
| POST | `/api/accounts/{id}/analyze` | Re-detect signals and rescore |
| POST | `/api/accounts/{id}/research` | Generate research (502 if it fails) |
| POST | `/api/accounts/{id}/outreach-draft` | Draft from the latest research; never sent |
| POST | `/api/webhooks/accounts` | Accept one company record |
| GET | `/api/pipeline/runs` | Pipeline history |

The webhook is disabled until `WEBHOOK_SECRET` is set. Put a value in `.env`, restart
the API, then:

```bash
export WEBHOOK_SECRET='the same value as in .env'
curl -X POST http://127.0.0.1:8000/api/webhooks/accounts \
  -H "X-Webhook-Secret: $WEBHOOK_SECRET" -H "Content-Type: application/json" \
  -d '{"company_name": "Example Technologies", "domain": "example.com",
       "evidence": [{"evidence_text": "Illustrative: preparing for SOC 2.",
                     "evidence_type": "trust_page", "evidence_date": "2026-01-10"}]}'
```

## Limitations

- **No authentication** except the webhook secret. Anyone who can reach the API can
  import data and trigger paid research calls. Run it on localhost only.
- **Keyword matching** ignores meaning: "we have no plans for SOC 2" still matches.
- **Score weights are illustrative**, not validated against sales outcomes.
- **Citation checks are partial.** Code verifies that cited evidence belongs to the
  account and that each fact's quote appears in it. It cannot verify that the claim
  follows from the quote, or check the summary, inferences or outreach text. Review them.
- Evidence is user-supplied and never independently retrieved or verified.
- No database migrations: after a model change, delete the SQLite file.
- Concurrent writes of the same new company can fail on the unique constraint; retry.
- The live Claude path is tested against a fake HTTP transport, not the real API.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).
