"""DrugVerify — core checks for spotting suspicious medicines.

What this tool does:
  1. Validates the *format* of a NAFDAC registration number.
  2. Validates a barcode / GTIN (8, 12, 13 or 14 digits) by recomputing
     its GS1 check digit.
  3. Looks the number up in a built-in DEMO registry of fictional
     medicines and checks a built-in DEMO recall list.
  4. Scores a packaging red-flag checklist the user ticks through.

What it does NOT do: it never contacts NAFDAC or any real registry —
there is no public NAFDAC API for this — and the registry and recall
data below are fictional DEMO entries. A "pass" here is not proof a
drug is genuine. Real verification needs NAFDAC's own channels
(NAFDAC's verification services / the agency's published contacts).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Finding:
    """One check result (a pass, a warning, or a red flag)."""

    check: str
    points: int
    detail: str


@dataclass
class RegistryEntry:
    """One fictional medicine in the DEMO registry."""

    brand: str
    generic: str
    strength: str
    manufacturer: str  # fictional manufacturer name (DEMO data)
    nafdac: str
    gtin: str
    batches: list[str] = field(default_factory=list)


@dataclass
class Recall:
    """One fictional recalled batch in the DEMO recall list."""

    batch: str
    product: str
    reason: str


@dataclass
class Report:
    """The full result of verifying one product."""

    score: int  # 0-100, higher = more suspicious
    verdict: str  # LOW / MEDIUM / HIGH / VERY HIGH
    nafdac_valid: bool | None  # None = not supplied
    barcode_valid: bool | None  # None = not supplied
    registry_entry: RegistryEntry | None
    recall: Recall | None
    findings: list[Finding] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. NAFDAC registration number format
# ---------------------------------------------------------------------------
# Documented pattern used here (validated strictly against it):
#   ONE letter, ONE digit, a hyphen, FOUR digits — e.g. "A4-1234".
# NAFDAC registration numbers are commonly printed in this letter-digit
# form (for example "A4-1234"). This pattern is a *format* check only:
# it proves the number is shaped like a NAFDAC number, not that NAFDAC
# actually issued it. The exact formats NAFDAC uses have varied over
# the years, so a number that fails this pattern is "unrecognised
# format — check it with NAFDAC", not "definitely fake".
NAFDAC_PATTERN = re.compile(r"^[A-Z][0-9]-[0-9]{4}$")


def normalise_nafdac(value: str) -> str:
    """Upper-case and strip surrounding whitespace and spaces."""
    return re.sub(r"\s+", "", str(value or "").strip().upper())


def validate_nafdac(value: str) -> tuple[bool, str]:
    """Return (is_valid, detail) for a NAFDAC registration number.

    A valid number matches the documented pattern: one letter, one
    digit, a hyphen, four digits (e.g. "A4-1234").
    """
    cleaned = normalise_nafdac(value)
    if not cleaned:
        return False, "No NAFDAC number supplied."
    if NAFDAC_PATTERN.match(cleaned):
        return True, (
            f"'{cleaned}' matches the documented NAFDAC format "
            "(letter, digit, hyphen, four digits, e.g. A4-1234). "
            "Format alone does not prove NAFDAC issued it."
        )
    return False, (
        f"'{cleaned}' does not match the documented NAFDAC format "
        "(letter, digit, hyphen, four digits, e.g. A4-1234). "
        "Check the number with NAFDAC's own verification channels."
    )


# ---------------------------------------------------------------------------
# 2. Barcode / GTIN check digit (GS1 mod-10)
# ---------------------------------------------------------------------------

GTIN_LENGTHS = (8, 12, 13, 14)


def gtin_check_digit(payload: str) -> int:
    """Compute the GS1 check digit for the digits before the last one.

    Working from the right (excluding the check digit), multiply the
    digits alternately by 3 and 1, sum them, and take
    (10 - sum % 10) % 10.
    """
    total = 0
    for i, ch in enumerate(reversed(payload)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return (10 - total % 10) % 10


def validate_gtin(value: str) -> tuple[bool, str]:
    """Return (is_valid, detail) for a GTIN-8/12/13/14 barcode.

    The number must be all digits, 8, 12, 13 or 14 long, and its last
    digit must equal the GS1 check digit computed from the rest.
    A valid check digit only proves the barcode was printed correctly —
    it says nothing about whether the product inside is genuine.
    """
    cleaned = re.sub(r"[\s-]+", "", str(value or "").strip())
    if not cleaned:
        return False, "No barcode supplied."
    if not cleaned.isdigit():
        return False, f"'{cleaned}' is not all digits — a GTIN is digits only."
    if len(cleaned) not in GTIN_LENGTHS:
        return False, (
            f"'{cleaned}' is {len(cleaned)} digits long; a GTIN must be "
            "8, 12, 13 or 14 digits."
        )
    expected = gtin_check_digit(cleaned[:-1])
    actual = int(cleaned[-1])
    if actual == expected:
        return True, (
            f"GTIN-{len(cleaned)} '{cleaned}' has a valid check digit. "
            "That only proves the barcode was printed correctly."
        )
    return False, (
        f"GTIN-{len(cleaned)} '{cleaned}' has a bad check digit "
        f"(expected {expected}, got {actual}). A misprinted or invented "
        "barcode is a strong warning sign."
    )


# ---------------------------------------------------------------------------
# 3. DEMO registry and DEMO recall list (fictional data)
# ---------------------------------------------------------------------------
# *** DEMO DATA — fictional entries for demonstration only. ***
# These medicines, manufacturers, batches and recalls do not exist.
# They exist so the lookup and recall logic can be demonstrated and
# tested without claiming access to any real registry.

DEMO_REGISTRY: list[RegistryEntry] = [
    RegistryEntry(
        brand="ReliefPlus",
        generic="Paracetamol",
        strength="500 mg tablets",
        manufacturer="Demo Pharma Ltd",
        nafdac="A4-1234",
        gtin="8901234567890",
        batches=["RP-2026-01", "RP-2026-02"],
    ),
    RegistryEntry(
        brand="VitaCee",
        generic="Vitamin C",
        strength="1000 mg effervescent tablets",
        manufacturer="Demo Wellness Co",
        nafdac="B7-0456",
        gtin="5901234123457",
        batches=["VC-2025-11"],
    ),
    RegistryEntry(
        brand="Dermaclear",
        generic="Chlorhexidine antiseptic cream",
        strength="0.5% w/w, 30 g tube",
        manufacturer="Demo Derma Ltd",
        nafdac="A2-9876",
        gtin="4006381333931",
        batches=["DC-2026-03"],
    ),
    RegistryEntry(
        brand="Coughcalm",
        generic="Dextromethorphan syrup",
        strength="15 mg/5 ml, 100 ml bottle",
        manufacturer="Demo Pharma Ltd",
        nafdac="C1-2222",
        gtin="9780201379624",
        batches=["CC-2026-05"],
    ),
    RegistryEntry(
        brand="AmoxiCare",
        generic="Amoxicillin",
        strength="250 mg capsules",
        manufacturer="Demo Generics Ltd",
        nafdac="D3-7788",
        gtin="96385074",
        batches=["AC-2026-07"],
    ),
]

# *** DEMO DATA — fictional recalls for demonstration only. ***
DEMO_RECALLS: list[Recall] = [
    Recall(
        batch="DC-2026-03",
        product="Dermaclear (DEMO)",
        reason="Failed dissolution test in a DEMO quality-control scenario.",
    ),
    Recall(
        batch="RP-2025-99",
        product="ReliefPlus (DEMO)",
        reason="Packaging mix-up reported in a DEMO scenario.",
    ),
]


def lookup_registry(
    nafdac: str | None = None, gtin: str | None = None
) -> RegistryEntry | None:
    """Find a DEMO registry entry by NAFDAC number and/or GTIN.

    Returns the first matching entry, or None. A miss means "not in
    this small DEMO registry" — it is not evidence the product is fake,
    because the real NAFDAC registry is not consulted.
    """
    nafdac_clean = normalise_nafdac(nafdac) if nafdac else ""
    gtin_clean = re.sub(r"[\s-]+", "", str(gtin or "").strip())
    for entry in DEMO_REGISTRY:
        if nafdac_clean and entry.nafdac == nafdac_clean:
            return entry
        if gtin_clean and entry.gtin == gtin_clean:
            return entry
    return None


def check_recall(batch: str | None) -> Recall | None:
    """Return the DEMO recall for a batch number, or None."""
    cleaned = re.sub(r"\s+", "", str(batch or "").strip().upper())
    if not cleaned:
        return None
    for recall in DEMO_RECALLS:
        if recall.batch.upper() == cleaned:
            return recall
    return None


# ---------------------------------------------------------------------------
# 4. Packaging red-flag checklist
# ---------------------------------------------------------------------------

# Each flag: (key, points, label shown to the user, explanation)
PACKAGING_FLAGS: list[tuple[str, int, str, str]] = [
    ("spelling_errors", 15, "Spelling or grammar errors on the pack",
     "Misspelt words or broken English on labelling are a classic sign "
     "of a counterfeit pack."),
    ("no_nafdac_number", 25, "No NAFDAC number printed on the pack",
     "A medicine sold in Nigeria should carry its NAFDAC registration "
     "number. Its absence is a serious warning."),
    ("broken_seal", 25, "Seal broken, tampered with, or missing",
     "A broken or missing tamper-evident seal means the pack may have "
     "been opened and refilled."),
    ("suspiciously_low_price", 10, "Price far below every other seller",
     "A price far below the normal range often means the product was "
     "made cheaply — or is not the real product."),
    ("no_expiry_date", 20, "No expiry date (or no batch number) printed",
     "Every genuine medicine carries a batch number and an expiry date. "
     "Missing either is a serious warning."),
    ("expired", 30, "Already past its expiry date",
     "Expired medicine must not be used, whatever else checks out."),
    ("no_manufacturer_address", 10, "No manufacturer name or address",
     "A genuine pack names the manufacturer and where it was made."),
    ("blurry_printing", 10, "Blurry, smudged or uneven printing",
     "Poor print quality suggests the pack was printed outside the "
     "manufacturer's plant."),
    ("unusual_colour_smell", 15, "Unusual colour, smell or texture",
     "If the medicine looks, smells or feels different from the usual "
     "product, do not take it."),
    ("different_from_usual_pack", 10, "Pack looks different from usual",
     "A changed design, logo or colour scheme is worth checking with "
     "the manufacturer or pharmacist — packs do change, so this alone "
     "is only a prompt to verify."),
]

PACKAGING_FLAG_KEYS = {key for key, _, _, _ in PACKAGING_FLAGS}


def score_packaging(flags: list[str]) -> tuple[int, list[Finding]]:
    """Score the ticked packaging flags. Returns (points, findings)."""
    findings: list[Finding] = []
    total = 0
    for key, points, label, detail in PACKAGING_FLAGS:
        if key in flags:
            total += points
            findings.append(Finding(f"packaging:{key}", points,
                                    f"{label}. {detail}"))
    unknown = sorted(set(flags) - PACKAGING_FLAG_KEYS)
    if unknown:
        findings.append(Finding(
            "packaging:unknown_flag", 0,
            f"Unknown checklist item(s) ignored: {', '.join(unknown)}."))
    return total, findings


# ---------------------------------------------------------------------------
# Combined verification
# ---------------------------------------------------------------------------


def verify(
    nafdac: str | None = None,
    barcode: str | None = None,
    batch: str | None = None,
    packaging_flags: list[str] | None = None,
) -> Report:
    """Run every check and return a scored Report.

    Points: invalid NAFDAC format 15, invalid GTIN 20, not found in the
    DEMO registry 10 (informational — the real registry is not checked),
    recalled batch 60, plus the packaging checklist points.
    """
    flags = list(packaging_flags or [])
    findings: list[Finding] = []
    score = 0

    nafdac_valid: bool | None = None
    if nafdac:
        nafdac_valid, detail = validate_nafdac(nafdac)
        if nafdac_valid:
            findings.append(Finding("nafdac_format", 0, detail))
        else:
            score += 15
            findings.append(Finding("nafdac_format", 15, detail))

    barcode_valid: bool | None = None
    if barcode:
        barcode_valid, detail = validate_gtin(barcode)
        if barcode_valid:
            findings.append(Finding("gtin_check_digit", 0, detail))
        else:
            score += 20
            findings.append(Finding("gtin_check_digit", 20, detail))

    entry = lookup_registry(nafdac=nafdac, gtin=barcode)
    if entry is not None:
        findings.append(Finding(
            "registry_hit", 0,
            f"Found in the DEMO registry: {entry.brand} "
            f"({entry.generic}, {entry.strength}), "
            f"manufacturer {entry.manufacturer} (DEMO data). "
            "This is a fictional demo entry, not a real NAFDAC record."))
    elif nafdac or barcode:
        score += 10
        findings.append(Finding(
            "registry_miss", 10,
            "Not found in the small DEMO registry. That proves nothing "
            "on its own — the real NAFDAC registry is not consulted and "
            "this demo list holds only five fictional products."))

    recall = check_recall(batch) if batch else None
    if recall is not None:
        score += 60
        findings.append(Finding(
            "recalled_batch", 60,
            f"Batch {recall.batch} ({recall.product}) is on the DEMO "
            f"recall list: {recall.reason} Do not use this batch."))
    elif batch:
        findings.append(Finding(
            "recall_clear", 0,
            f"Batch {batch.strip().upper()} is not on the DEMO recall "
            "list (fictional list only)."))

    pack_points, pack_findings = score_packaging(flags)
    score += pack_points
    findings.extend(pack_findings)

    score = min(100, score)
    verdict = _verdict(score)
    return Report(
        score=score,
        verdict=verdict,
        nafdac_valid=nafdac_valid,
        barcode_valid=barcode_valid,
        registry_entry=entry,
        recall=recall,
        findings=findings,
        advice=_advice(verdict, recall is not None),
    )


def _verdict(score: int) -> str:
    if score >= 60:
        return "VERY HIGH"
    if score >= 40:
        return "HIGH"
    if score >= 20:
        return "MEDIUM"
    return "LOW"


def _advice(verdict: str, recalled: bool) -> list[str]:
    if recalled:
        return [
            "DO NOT USE this batch. Return it to the pharmacy or seller.",
            "Report it to NAFDAC through the agency's official channels.",
        ]
    base = [
        "A pass here is NOT proof the drug is genuine — this tool does "
        "not query any real NAFDAC registry.",
        "Verify through NAFDAC's own channels, and buy medicines from "
        "licensed pharmacies.",
    ]
    if verdict in ("HIGH", "VERY HIGH"):
        return [
            "Do not take this medicine. Show the pack to a pharmacist "
            "and ask them to check it.",
            "Keep the receipt and the pack if you report it.",
        ] + base
    if verdict == "MEDIUM":
        return [
            "Something needs a second look. Ask a pharmacist to check "
            "the pack before you use it.",
        ] + base
    return [
        "These checks found no red flags, but they are limited — the "
        "registry data is fictional demo data.",
    ] + base
