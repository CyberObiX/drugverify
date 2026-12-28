# DrugVerify

A small tool that checks a medicine's packaging for the warning signs
of a fake or substandard drug — before you take it.

## The problem

Fake and substandard medicines are a serious danger in Nigeria and
across West Africa. A counterfeit pack can look almost identical to
the real one, but the tablets inside may contain the wrong dose, the
wrong ingredient, or nothing at all. People usually discover the
problem only after the medicine fails to work — or makes them worse.

The first line of defence is the pack itself: is the NAFDAC number
shaped like a real one? Does the barcode's check digit add up? Is the
batch on a recall list? Is the seal intact, the spelling correct, the
expiry date present? This tool runs those checks and explains each
one it finds.

## What it checks

| Check | Why it matters |
| --- | --- |
| NAFDAC number format | Must match the documented pattern (letter, digit, hyphen, four digits, e.g. `A4-1234`) |
| Barcode / GTIN check digit | Recomputes the GS1 check digit for GTIN-8/12/13/14 |
| DEMO registry lookup | Looks the number up in a small built-in list of fictional medicines |
| DEMO recall list | Flags batches on the built-in fictional recall list |
| Packaging checklist | Spelling errors, no NAFDAC number, broken seal, expired, no expiry date, suspiciously low price, blurry printing, and more |

Scores run 0–100: **LOW** (0–19), **MEDIUM** (20–39), **HIGH** (40–59),
**VERY HIGH** (60+). A high score means "do not take this — show the
pack to a pharmacist and verify it through NAFDAC's own channels".
It is not proof the drug is fake, and a low score is not a guarantee
the drug is genuine.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/drugverify.git
cd drugverify
```

## Run

**Command line — the built-in DEMO example:**

```bash
python cli.py --example
```

**Command line — your own product:**

```bash
python cli.py --nafdac A4-1234 --barcode 8901234567890 --batch RP-2026-01
```

**Command line — with packaging red flags:**

```bash
python cli.py --barcode 8901234567890 --flag broken_seal --flag expired
```

**Command line — interactive (prompts for everything, including the checklist):**

```bash
python cli.py
```

**Command line — JSON output:**

```bash
python cli.py --example --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8003
```

## Example

```bash
$ python cli.py --example

Suspicion score: 0/100 — LOW risk
====================================================
DEMO registry match (fictional data):
  ReliefPlus — Paracetamol, 500 mg tablets
  Manufacturer: Demo Pharma Ltd (DEMO)
  NAFDAC: A4-1234 | GTIN: 8901234567890
  Known batches: RP-2026-01, RP-2026-02
[ 0 pts] nafdac_format
         'A4-1234' matches the documented NAFDAC format (letter, digit,
         hyphen, four digits, e.g. A4-1234). Format alone does not prove
         NAFDAC issued it.
[ 0 pts] gtin_check_digit
         GTIN-13 '8901234567890' has a valid check digit. That only
         proves the barcode was printed correctly.
[ 0 pts] registry_hit
         Found in the DEMO registry: ReliefPlus (Paracetamol, 500 mg
         tablets), manufacturer Demo Pharma Ltd (DEMO data). This is a
         fictional demo entry, not a real NAFDAC record.
[ 0 pts] recall_clear
         Batch RP-2026-01 is not on the DEMO recall list (fictional list
         only).

What to do:
  - These checks found no red flags, but they are limited — the
    registry data is fictional demo data.
  - A pass here is NOT proof the drug is genuine — this tool does not
    query any real NAFDAC registry.
  - Verify through NAFDAC's own channels, and buy medicines from
    licensed pharmacies.
```

A recalled batch looks very different:

```bash
$ python cli.py --nafdac A2-9876 --batch DC-2026-03

Suspicion score: 60/100 — VERY HIGH risk
====================================================
DEMO registry match (fictional data):
  Dermaclear — Chlorhexidine antiseptic cream, 0.5% w/w, 30 g tube
  Manufacturer: Demo Derma Ltd (DEMO)
  NAFDAC: A2-9876 | GTIN: 4006381333931
  Known batches: DC-2026-03
DEMO RECALL: batch DC-2026-03 — Failed dissolution test in a DEMO
quality-control scenario.
[ 0 pts] nafdac_format
         'A2-9876' matches the documented NAFDAC format ...
[60 pts] recalled_batch
         Batch DC-2026-03 (Dermaclear (DEMO)) is on the DEMO recall
         list: Failed dissolution test in a DEMO quality-control
         scenario. Do not use this batch.

What to do:
  - DO NOT USE this batch. Return it to the pharmacy or seller.
  - Report it to NAFDAC through the agency's official channels.
```

All brand names, manufacturers, batches and recalls in the examples
are fictional DEMO data. No real company or product is named.

## Project structure

```
drugverify/
├── verifier.py            # checks engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8003)
├── tests/
│   └── test_verifier.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **It does not query any real NAFDAC registry.** There is no public
  NAFDAC API for verifying registration numbers, so this tool cannot
  confirm that NAFDAC actually issued a number. It only checks that
  the number is *shaped* like one.
- **The registry and recall data are fictional demo data.** The five
  medicines, their manufacturers, batches and recalls were invented
  for this project so the lookup logic can be demonstrated and tested.
  A product not being in this list proves nothing — the list holds
  only five fictional entries.
- **A "pass" here is not proof a drug is genuine.** A valid format
  and a valid barcode check digit only prove the pack was printed
  correctly. Counterfeiters copy real NAFDAC numbers and real
  barcodes onto fake packs.
- **It cannot test what is inside the pack.** Only laboratory
  analysis can do that.
- Real verification needs NAFDAC's own channels, and medicines
  should be bought from licensed pharmacies. If a medicine looks
  suspicious, do not take it — show the pack to a pharmacist.

## Notes and limits

- The NAFDAC format validated here is the commonly printed
  letter-digit pattern (one letter, one digit, a hyphen, four digits,
  e.g. `A4-1234`). NAFDAC's formats have varied over the years, so a
  number that fails this pattern is "unrecognised format — check it
  with NAFDAC", not "definitely fake".
- A valid GTIN check digit proves the barcode was printed correctly,
  nothing more.
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).
