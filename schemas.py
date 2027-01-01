"""Pydantic models for FinVerify. All money is Decimal, never float."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from enum import Enum
from typing import Annotated, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


def _reject_float(value):
    if isinstance(value, (float, bool)):
        raise ValueError("float/bool not allowed for money; use a string or Decimal")
    return value


# 18 digits keeps every sum exact within Decimal's default 28-digit precision.
Money = Annotated[
    Decimal,
    BeforeValidator(_reject_float),
    Field(max_digits=18, decimal_places=2, allow_inf_nan=False),
]
PositiveMoney = Annotated[Money, Field(gt=0)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)


class TxnType(str, Enum):
    CREDIT = "credit"
    DEBIT = "debit"


class Transaction(StrictModel):
    txn_id: str = Field(min_length=1)
    date: dt.date
    type: TxnType
    amount: PositiveMoney
    description: str = ""
    reference: str = ""                    # bank ref / UTR / cheque no.
    currency: Optional[Currency] = None    # defaults to ledger currency
    balance_after: Optional[Money] = None  # optional running balance


class Ledger(StrictModel):
    account_id: str = Field(min_length=1)
    currency: Currency
    opening_balance: Money
    closing_balance: Money
    transactions: list[Transaction]


class Issue(StrictModel):
    code: str
    message: str
    row: Optional[int] = None  # 1-based position in the ledger
    txn_id: Optional[str] = None


class Report(StrictModel):
    status: str  # PASS or FAIL
    account_id: str
    currency: str
    opening_balance: Decimal
    declared_closing: Decimal
    computed_closing: Decimal
    difference: Decimal  # declared - computed
    total_credits: Decimal
    total_debits: Decimal
    transactions_received: int
    transactions_counted: int
    duplicates: int
    issues: list[Issue]
    ledger_hash: str
