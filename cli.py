"""Command-line interface for DrugVerify.

Usage:
    python cli.py --example
    python cli.py --nafdac A4-1234 --barcode 8901234567890
    python cli.py --nafdac A2-9876 --batch DC-2026-03
    python cli.py --barcode 8901234567890 --flag broken_seal --flag expired
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

The registry and recall data are fictional DEMO data. This tool does
not query any real NAFDAC registry, and a pass here is not proof a
drug is genuine.
"""

from __future__ import annotations

import argparse
import json
import sys

from verifier import (
    PACKAGING_FLAGS,
    Report,
    lookup_registry,
    verify,
)


def _print_report(report: Report) -> None:
    print(f"\nSuspicion score: {report.score}/100 — {report.verdict} risk")
    print("=" * 52)
    if report.registry_entry is not None:
        entry = report.registry_entry
        print("DEMO registry match (fictional data):")
        print(f"  {entry.brand} — {entry.generic}, {entry.strength}")
        print(f"  Manufacturer: {entry.manufacturer} (DEMO)")
        print(f"  NAFDAC: {entry.nafdac} | GTIN: {entry.gtin}")
        print(f"  Known batches: {', '.join(entry.batches)}")
    if report.recall is not None:
        print(f"DEMO RECALL: batch {report.recall.batch} — "
              f"{report.recall.reason}")
    for finding in report.findings:
        print(f"[{finding.points:>2} pts] {finding.check}")
        print(f"         {finding.detail}")
    print("\nWhat to do:")
    for tip in report.advice:
        print(f"  - {tip}")


def _report_json(report: Report) -> dict:
    return {
        "score": report.score,
        "verdict": report.verdict,
        "nafdac_valid": report.nafdac_valid,
        "barcode_valid": report.barcode_valid,
        "registry_entry": (
            {
                "brand": report.registry_entry.brand,
                "generic": report.registry_entry.generic,
                "strength": report.registry_entry.strength,
                "manufacturer": report.registry_entry.manufacturer,
                "nafdac": report.registry_entry.nafdac,
                "gtin": report.registry_entry.gtin,
                "batches": report.registry_entry.batches,
                "demo": True,
            }
            if report.registry_entry is not None
            else None
        ),
        "recall": (
            {
                "batch": report.recall.batch,
                "product": report.recall.product,
                "reason": report.recall.reason,
                "demo": True,
            }
            if report.recall is not None
            else None
        ),
        "findings": [
            {"check": f.check, "points": f.points, "detail": f.detail}
            for f in report.findings
        ],
        "advice": report.advice,
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _interactive() -> Report:
    print("Enter what is printed on the pack. Leave a field blank "
          "if it is not there.\n")
    nafdac = _ask("NAFDAC registration number (e.g. A4-1234): ")
    barcode = _ask("Barcode / GTIN (digits only): ")
    batch = _ask("Batch number: ")
    print("\nPackaging checklist — answer y/n for each:")
    flags: list[str] = []
    for key, _points, label, _detail in PACKAGING_FLAGS:
        answer = _ask(f"  {label}? (y/n): ").lower()
        if answer.startswith("y"):
            flags.append(key)
    return verify(nafdac=nafdac or None, barcode=barcode or None,
                  batch=batch or None, packaging_flags=flags)


def _example() -> Report:
    """A clean DEMO example: ReliefPlus, found in the DEMO registry."""
    entry = lookup_registry(nafdac="A4-1234")
    assert entry is not None  # the DEMO registry always holds A4-1234
    return verify(nafdac=entry.nafdac, barcode=entry.gtin,
                  batch=entry.batches[0])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a medicine's NAFDAC number and barcode "
                    "against format rules and a DEMO registry."
    )
    parser.add_argument("--nafdac",
                        help="NAFDAC registration number, e.g. A4-1234")
    parser.add_argument("--barcode", help="Barcode / GTIN digits")
    parser.add_argument("--batch", help="Batch number printed on the pack")
    parser.add_argument("--flag", action="append", default=[],
                        choices=[key for key, _, _, _ in PACKAGING_FLAGS],
                        help="Packaging red flag to tick (repeatable)")
    parser.add_argument("--example", action="store_true",
                        help="Verify the built-in DEMO example product")
    parser.add_argument("--interactive", action="store_true",
                        help="Enter the product details interactively")
    parser.add_argument("--json", action="store_true",
                        help="Print the report as JSON")
    args = parser.parse_args(argv)

    if args.example:
        report = _example()
    elif args.interactive or len(sys.argv) == 1:
        report = _interactive()
    else:
        report = verify(nafdac=args.nafdac, barcode=args.barcode,
                        batch=args.batch, packaging_flags=args.flag)

    if args.json:
        print(json.dumps(_report_json(report), indent=2))
    else:
        _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
