"""Web UI for DrugVerify (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8003
    python app.py --port 8080

Everything runs locally; nothing you enter is sent anywhere. The
registry and recall data are fictional DEMO entries — this tool does
not query any real NAFDAC registry.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from verifier import PACKAGING_FLAGS, verify

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>DrugVerify — fake medicine checker</title>
<style>
body {{ font-family: sans-serif; max-width: 720px; margin: 2em auto; padding: 0 1em; }}
label {{ display: block; margin-top: 1em; font-weight: bold; }}
input[type=text] {{ width: 100%; padding: 0.5em; margin-top: 0.25em; }}
button {{ margin-top: 1em; padding: 0.6em 1.2em; font-size: 1em; }}
.score {{ font-size: 1.4em; font-weight: bold; }}
li {{ margin-bottom: 0.5em; }}
.demo {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
.check label {{ font-weight: normal; }}
</style></head>
<body>
<h1>DrugVerify</h1>
<p>Check a medicine's NAFDAC number and barcode, and work through a
packaging red-flag checklist. Everything runs on this computer —
nothing you enter leaves it.</p>
<p class="demo"><b>DEMO DATA:</b> the registry and recall list below are
fictional entries for demonstration only. This tool does <b>not</b>
query any real NAFDAC registry, and a pass here is <b>not</b> proof a
drug is genuine. Verify through NAFDAC's own channels.</p>
<form method="post" action="/">
  <label>NAFDAC registration number (e.g. A4-1234)
    <input type="text" name="nafdac" value="{nafdac}"></label>
  <label>Barcode / GTIN (digits only)
    <input type="text" name="barcode" value="{barcode}"></label>
  <label>Batch number
    <input type="text" name="batch" value="{batch}"></label>
  <fieldset class="check"><legend><b>Packaging checklist</b> — tick
  anything you can see on the pack</legend>
  {flags}
  </fieldset>
  <button type="submit">Check this medicine</button>
</form>
{result}
</body></html>
"""

RESULT_HTML = """<hr>
<p class="score">Suspicion score: {score}/100 — {verdict} risk</p>
{entry}
<ul>{findings}</ul>
<h2>What to do</h2>
<ul>{advice}</ul>
"""

ENTRY_HTML = """<p><b>DEMO registry match (fictional data):</b> {brand} —
{generic}, {strength}. Manufacturer: {manufacturer} (DEMO).
NAFDAC {nafdac} | GTIN {gtin}. Known batches: {batches}.</p>
"""


def _render_result(report) -> str:
    entry = ""
    if report.registry_entry is not None:
        e = report.registry_entry
        entry = ENTRY_HTML.format(
            brand=html.escape(e.brand),
            generic=html.escape(e.generic),
            strength=html.escape(e.strength),
            manufacturer=html.escape(e.manufacturer),
            nafdac=html.escape(e.nafdac),
            gtin=html.escape(e.gtin),
            batches=html.escape(", ".join(e.batches)),
        )
    findings = "".join(
        f"<li><b>[{f.points} pts] {html.escape(f.check)}</b> — "
        f"{html.escape(f.detail)}</li>"
        for f in report.findings
    )
    advice = "".join(f"<li>{html.escape(a)}</li>" for a in report.advice)
    return RESULT_HTML.format(
        score=report.score,
        verdict=html.escape(report.verdict),
        entry=entry,
        findings=findings,
        advice=advice,
    )


def _flag_checkboxes(selected: set[str]) -> str:
    rows = []
    for key, _points, label, _detail in PACKAGING_FLAGS:
        checked = "checked" if key in selected else ""
        rows.append(
            f'<label><input type="checkbox" name="flag" value="{key}" '
            f"{checked}> {html.escape(label)}</label>"
        )
    return "\n".join(rows)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, nafdac="", barcode="", batch="", selected=None,
              result="") -> str:
        return FORM_HTML.format(
            nafdac=html.escape(nafdac),
            barcode=html.escape(barcode),
            batch=html.escape(batch),
            flags=_flag_checkboxes(selected or set()),
            result=result,
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._send(self._page())

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        fields = urllib.parse.parse_qs(
            self.rfile.read(length).decode("utf-8", "replace"))

        def get(name: str) -> str:
            return fields.get(name, [""])[0].strip()

        flags = fields.get("flag", [])
        report = verify(nafdac=get("nafdac") or None,
                        barcode=get("barcode") or None,
                        batch=get("batch") or None,
                        packaging_flags=flags)
        self._send(self._page(
            nafdac=get("nafdac"),
            barcode=get("barcode"),
            batch=get("batch"),
            selected=set(flags),
            result=_render_result(report),
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description="DrugVerify web UI")
    parser.add_argument("--port", type=int, default=8003)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
