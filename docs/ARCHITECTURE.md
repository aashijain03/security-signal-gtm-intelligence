# Architecture

```
CSV upload ─┐                     ┌─ signal rules ─ score ─┐
            ├─ validate ─ upsert ─┤                        ├─ SQLite ─┬─ FastAPI
Webhook ────┘  (one schema) (dedup)└─ evidence ─────────────┘          └─ Streamlit
                                              │
                          one account's evidence only
                                              ▼
                         Claude or demo template ─ schema + citation + quote checks
```

| Layer | Path | Responsibility |
|---|---|---|
| Routes | `app/api` | HTTP only |
| Services | `app/services` | All business logic, shared by API and dashboard |
| Models | `app/models` | SQLAlchemy tables |
| Schemas | `app/schemas` | Pydantic input, output and model-output validation |
| UI | `dashboard` | Streamlit pages |

## Data model

`accounts` 1—N `evidence`, `signals`, `research_runs`. Each `signals` row points to the
evidence that triggered it. `pipeline_runs` records imports, webhooks, analyses and
research.

## Key decisions

- **One validation path.** CSV rows and webhook bodies become the same
  `CompanyRecordIn`.
- **Deduplication.** Normalized domain first. Without one, normalized name, and never a
  guess between several companies. Evidence is unique per account by a hash of its
  text (case and spacing ignored) plus source URL.
- **Merge rule.** Non-empty new values overwrite; empty values never erase; the first
  company name is kept.
- **Preview equals import.** The preview runs the real import and rolls it back.
- **Scoring.** Each signal category counts once per account. Rules and weights are in
  `app/services/signal_rules.py`. After editing them, call `analyze` on stored accounts.
- **"Why now?"** is assembled from signals, evidence dates and the latest research
  without a model call, so it works in demo mode.
- **Dashboard calls services directly**, not the API: one process fewer for a local MVP.

## AI safeguards

1. Only the selected account's data is sent, as a JSON document the system prompt
   declares untrusted.
2. Claude has no tools, so injected text cannot trigger actions.
3. Output must match a strict schema.
4. Cited evidence IDs must belong to the account.
5. Each fact's supporting quote must appear in the cited evidence.
6. A rejected response is retried up to `ANTHROPIC_OUTPUT_ATTEMPTS`, then recorded as
   failed. No unvalidated output is saved, and there is no silent switch to demo mode.

## Failure handling

The SDK retries timeouts, 408, 409, 429 and 5xx with backoff and jitter, up to
`ANTHROPIC_MAX_RETRIES`. Authentication and request errors are not retried. Run records
are committed before work starts, so failures stay visible. Stored errors are short
safe messages; details go to the server log.
