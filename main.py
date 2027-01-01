"""CLI. Exit codes: 0 = PASS, 1 = FAIL, 2 = bad input."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from verifier import verify_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="finverify", description="Verify a JSON ledger")
    parser.add_argument("ledger", type=Path, help="path to ledger JSON file")
    parser.add_argument("-o", "--output", type=Path, help="also save the report here")
    args = parser.parse_args(argv)

    try:
        # utf-8-sig also accepts files saved with a BOM (common on Windows)
        report = verify_json(args.ledger.read_text(encoding="utf-8-sig"))
        result = report.model_dump_json(indent=2)
        if args.output:
            args.output.write_text(result, encoding="utf-8")
    except (OSError, ValueError) as exc:  # pydantic/JSON errors are ValueError
        print(f"Input error: {exc}", file=sys.stderr)
        return 2

    print(result)
    return 0 if report.status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
