"""Deterministic ledger verification: same input always gives the same report."""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from schemas import Issue, Ledger, Report, Transaction, TxnType

CENT = Decimal("0.01")


def _money(value: Decimal) -> str:
    """Canonical text so 10, 10.0 and 10.00 hash the same."""
    if value == 0:
        value = Decimal(0)  # turns -0.00 into 0.00
    return format(value.quantize(CENT), "f")


def _text(value: str) -> str:
    return " ".join(value.split()).casefold()


def _sha256(data) -> str:
    # JSON encoding avoids delimiter collisions such as "a|b" + "c".
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def fingerprint(account_id: str, currency: str, txn: Transaction) -> str:
    """Business identity of a transaction. txn_id is deliberately excluded."""
    return _sha256([
        account_id,
        txn.date.isoformat(),
        txn.type.value,
        _money(txn.amount),
        txn.currency or currency,
        _text(txn.reference),
        _text(txn.description),
    ])


def verify(ledger: Ledger) -> Report:
    issues: list[Issue] = []
    seen_ids: set[str] = set()
    seen_prints: dict[str, str] = {}  # fingerprint -> first txn_id
    prints: list[str] = []
    credits = debits = Decimal("0.00")
    balance = ledger.opening_balance
    counted = duplicates = 0

    for row, txn in enumerate(ledger.transactions, start=1):
        def flag(code: str, message: str) -> None:
            issues.append(Issue(code=code, message=message, row=row, txn_id=txn.txn_id))

        fp = fingerprint(ledger.account_id, ledger.currency, txn)
        prints.append(fp)

        if fp in seen_prints:
            duplicates += 1
            flag("DUPLICATE_TXN", f"Same content as {seen_prints[fp]}; excluded from totals")
            seen_ids.add(txn.txn_id)
            continue
        seen_prints[fp] = txn.txn_id

        if txn.txn_id in seen_ids:
            flag("DUPLICATE_ID", "txn_id reused with different content")
        seen_ids.add(txn.txn_id)

        if txn.currency and txn.currency != ledger.currency:
            flag("CURRENCY_MISMATCH", f"{txn.currency} != {ledger.currency}; excluded from totals")
            continue

        if txn.type is TxnType.CREDIT:
            credits += txn.amount
            balance += txn.amount
        else:
            debits += txn.amount
            balance -= txn.amount
        counted += 1

        if txn.balance_after is not None and txn.balance_after != balance:
            flag("RUNNING_BALANCE_MISMATCH",
                 f"Declared {_money(txn.balance_after)}, computed {_money(balance)}")

    difference = ledger.closing_balance - balance
    if difference != 0:
        issues.append(Issue(code="CLOSING_MISMATCH",
                            message=f"Declared - computed = {_money(difference)}"))

    # Sorted, so reordering rows does not change the ledger hash.
    ledger_hash = _sha256([
        ledger.account_id,
        ledger.currency,
        _money(ledger.opening_balance),
        _money(ledger.closing_balance),
        sorted(prints),
    ])

    return Report(
        status="FAIL" if issues else "PASS",
        account_id=ledger.account_id,
        currency=ledger.currency,
        opening_balance=ledger.opening_balance.quantize(CENT),
        declared_closing=ledger.closing_balance.quantize(CENT),
        computed_closing=balance.quantize(CENT),
        difference=difference.quantize(CENT),
        total_credits=credits,
        total_debits=debits,
        transactions_received=len(ledger.transactions),
        transactions_counted=counted,
        duplicates=duplicates,
        issues=issues,
        ledger_hash=ledger_hash,
    )


def verify_json(text: str) -> Report:
    """Parse JSON with numbers as Decimal (never float), then verify."""
    data = json.loads(text, parse_float=Decimal)
    return verify(Ledger.model_validate(data))
