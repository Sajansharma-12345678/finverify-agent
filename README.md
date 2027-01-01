# FinVerify Agent

A deterministic ledger verification tool. No LLM and no floats: the same input
always produces the same report. It can be called as a tool by an AI agent.

## Quick start

    python -m venv .venv
    .venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt
    python main.py sample_ledger.json
    python -m pytest -q

Save the report with `-o report.json`.

## Project layout

| File | Purpose |
|---|---|
| `schemas.py` | Pydantic models and money validation |
| `verifier.py` | Verification logic and SHA-256 hashing |
| `main.py` | Command line interface |
| `tests/test_verifier.py` | Pytest suite |
| `sample_ledger.json` | Example input |

## Input

Required: `account_id`, `currency`, `opening_balance`, `closing_balance`, `transactions`.
Each transaction needs `txn_id`, `date` (YYYY-MM-DD), `type` (credit/debit) and a
positive `amount`. Optional: `description`, `reference`, `currency`, `balance_after`.

## Checks

| Code | Meaning |
|---|---|
| `DUPLICATE_TXN` | Same fingerprint as an earlier row (excluded from totals) |
| `DUPLICATE_ID` | Same `txn_id`, different content (still counted) |
| `CURRENCY_MISMATCH` | Currency differs from the ledger (excluded) |
| `RUNNING_BALANCE_MISMATCH` | `balance_after` is wrong |
| `CLOSING_MISMATCH` | Opening + credits - debits differs from closing |

Exit codes: `0` PASS, `1` FAIL, `2` invalid input.

## Deduplication

The SHA-256 fingerprint covers account, date, type, amount, currency, reference and
description (case and extra spaces ignored), but not `txn_id`. Give two genuine
identical payments different `reference` values, or the second is flagged.

`ledger_hash` does not depend on row order. Running balances do.

## Using it from Python

    from verifier import verify_json
    report = verify_json(json_text)
    print(report.status, report.ledger_hash)

## Limitations

- Amounts allow at most 2 decimal places (not suited to 3-decimal currencies).
- Duplicates are detected within one ledger only; nothing is stored between runs.
- A PASS means the arithmetic is consistent, not that the transactions are genuine.
