import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from main import main
from schemas import Ledger
from verifier import verify, verify_json


def txn(i="T1", kind="credit", amount="100.00", **extra):
    return {"txn_id": i, "date": "2027-01-01", "type": kind,
            "amount": amount, "reference": f"REF-{i}", **extra}


def ledger(txns, closing, opening="0.00"):
    return Ledger(account_id="A1", currency="INR", opening_balance=opening,
                  closing_balance=closing, transactions=txns)


def codes(report):
    return [i.code for i in report.issues]


def test_pass():
    r = verify(ledger([txn(), txn("T2", "debit", "40.00")], "60.00"))
    assert r.status == "PASS"
    assert r.computed_closing == Decimal("60.00")


def test_no_float_drift():
    r = verify(ledger([txn("T1", amount="0.10"), txn("T2", amount="0.20")], "0.30"))
    assert r.status == "PASS"


@pytest.mark.parametrize("bad", [10.5, "-1", "0", "1.005", "NaN", "Infinity", True])
def test_bad_amounts_rejected(bad):
    with pytest.raises(ValidationError):
        ledger([txn(amount=bad)], "0.00")


def test_duplicate_with_new_id_is_excluded():
    a = txn("T1", reference="UTR9")
    b = txn("T2", amount="100", reference=" utr9 ")
    r = verify(ledger([a, b], "100.00"))
    assert r.duplicates == 1
    assert r.transactions_counted == 1
    assert codes(r) == ["DUPLICATE_TXN"]


def test_duplicate_id():
    r = verify(ledger([txn(), txn(amount="5.00")], "105.00"))
    assert codes(r) == ["DUPLICATE_ID"]


def test_mismatches():
    r = verify(ledger([txn(balance_after="99.00")], "90.00"))
    assert codes(r) == ["RUNNING_BALANCE_MISMATCH", "CLOSING_MISMATCH"]
    assert r.difference == Decimal("-10.00")


def test_currency_mismatch():
    r = verify(ledger([txn(currency="USD")], "0.00"))
    assert codes(r) == ["CURRENCY_MISMATCH"]


def test_deterministic_and_order_independent_hash():
    a, b = txn("T1"), txn("T2")
    first = verify(ledger([a, b], "200.00"))
    assert first == verify(ledger([a, b], "200.00"))
    assert first.ledger_hash == verify(ledger([b, a], "200.00")).ledger_hash
    assert len(first.ledger_hash) == 64


def test_json_numbers_stay_exact():
    raw = json.dumps({"account_id": "A1", "currency": "INR", "opening_balance": 0,
                      "closing_balance": 0.3,
                      "transactions": [txn("T1", amount=0.1), txn("T2", amount=0.2)]})
    assert verify_json(raw).status == "PASS"


def test_cli_exit_codes(tmp_path):
    f = tmp_path / "l.json"
    f.write_text(ledger([txn()], "100.00").model_dump_json())
    assert main([str(f)]) == 0
    f.write_text(ledger([txn()], "1.00").model_dump_json())
    assert main([str(f)]) == 1
    f.write_text("not json")
    assert main([str(f)]) == 2
